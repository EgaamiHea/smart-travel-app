"""Ralph 主循环：提示词驱动、状态落盘、可续跑。

设计要点：
- 每轮 prompt 相同（objective）+ 不同的状态摘要 → 幂等可续；
- 产物只落 run 目录沙箱 artifacts/inbox/，校验失败移入 artifacts/rejected/，
  不污染真实仓库（本仓适配：不切 git 分支、不动 tests/）；
- heal 连续失败 ≤ heal_limit 次，超过即标 needs-human 停跑；
- 超时轮单独记账（result=timeout），连续超时触发停止谓词。
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from .state import RalphState, append_ledger, atomic_save
from .stop import decide_stop
from .verify import VerifyResult, sandbox_verifier

DEMO_AGENT = Path(__file__).resolve().parent / "demo_agent.py"

PROMPT_TEMPLATE = """你是 qoderProject 的 {agent}。本轮任务只做一个动作：推进下面的目标，不要顺手做别的。

## 目标（固定，不随轮次变化）
{objective}

## 验收标准
{acceptance}

## 当前状态（第 {iteration} 轮开始）
{summary}

## 硬约束
1. 只允许修改 run 目录下的 artifacts/inbox/ 与 artifacts/covered.txt；tests/、pages/、framework/、.qoder/rules/ 属于保护路径。
2. 每个用例必须带 domain/tier/trace 元数据；禁定位器/time.sleep/硬编码地址（hard-limits）。
3. 把本轮已覆盖的测试点逐行追加写入 {covered_file}（一行一个测试点 ID，只追加不改写）。
4. 完成后只输出一行 JSON：{{"done": ["A1"], "blocker": "无则留空"}}
   —— 不要输出"我认为已经全部完成"这类无法验证的话。
"""


@dataclass
class RalphConfig:
    run_dir: Path
    repo_root: Path
    objective: str = ""
    acceptance: List[str] = field(default_factory=lambda: ["A1"])
    agent: str = "case-author"
    agent_cmd: List[str] = field(default_factory=lambda: [sys.executable, str(DEMO_AGENT)])
    max_iterations: int = 12
    wall_clock_min: int = 40
    round_timeout_s: int = 420
    stale_cover_rounds: int = 3
    stale_block_rounds: int = 2
    stale_timeout_rounds: int = 2
    heal_limit: int = 2
    verifier: Optional[Callable] = None


def build_prompt(state: RalphState, cfg: RalphConfig) -> str:
    acc = state.objective.get("acceptance") or []
    done = state.objective.get("done") or {}
    lines = [f"- {k} {'[x]' if done.get(k) else '[ ]'}" for k in acc] or ["- （未声明，请先补 plan.md）"]
    summary = json.dumps({
        "iteration": state.iteration,
        "covered_points": state.progress["covered_points"],
        "no_new_cover": state.progress["no_new_cover"],
        "blockers": state.blockers[-3:],
        "last_rounds": state.history[-3:],
    }, ensure_ascii=False, indent=2)
    return PROMPT_TEMPLATE.format(agent=cfg.agent, objective=cfg.objective or state.note,
                                  covered_file=(state.run_dir / "artifacts" / "covered.txt").as_posix(),
                                  acceptance="\n".join(lines), iteration=state.iteration + 1,
                                  summary=summary)


def run(cfg: RalphConfig) -> int:
    state = RalphState.load_or_init(cfg.run_dir, acceptance=cfg.acceptance,
                                    max_iterations=cfg.max_iterations,
                                    wall_clock_min=cfg.wall_clock_min)
    cfg.objective = cfg.objective or state.note
    verifier = cfg.verifier or sandbox_verifier()

    while True:
        verdict, why = decide_stop(state, cfg)
        if verdict != "continue":
            state.finish({"succeed": "succeeded", "block": "blocked"}.get(verdict, "failed"), why)
            atomic_save(state, cfg.run_dir)
            print(f"[ralph] {verdict}: {why}")
            return 0 if verdict == "succeed" else (2 if verdict == "block" else 1)

        state.iteration += 1
        prompt = build_prompt(state, cfg)
        log = cfg.run_dir / "logs" / f"iter-{state.iteration:03d}.jsonl"
        env = dict(os.environ, RALPH_RUN_DIR=str(cfg.run_dir), DEMO_STATE=str(state.state_file))
        agent_ok = False
        try:
            proc = subprocess.run([*cfg.agent_cmd, prompt], cwd=cfg.repo_root, env=env,
                                  capture_output=True, text=True, timeout=cfg.round_timeout_s)
            agent_ok = proc.returncode == 0
            log.write_text(json.dumps({"stdout": proc.stdout[-20000:],
                                       "stderr": proc.stderr[-4000:], "rc": proc.returncode},
                                      ensure_ascii=False), encoding="utf-8")
        except subprocess.TimeoutExpired:
            # 超时轮单独记账并直接进入下一轮判定，连续超时由停止谓词收口
            state.record_timeout(state.iteration)
            log.write_text('{"error": "timeout"}', encoding="utf-8")
            atomic_save(state, cfg.run_dir)
            append_ledger(cfg.run_dir, state)
            continue
        except (OSError, FileNotFoundError) as exc:
            state.add_blocker("harness", f"agent CLI 不可用: {exc}")
            state.finish("blocked", "agent cli missing")
            atomic_save(state, cfg.run_dir)
            print(f"[ralph] block: agent CLI 不可用 -> {cfg.agent_cmd}")
            return 2

        vres = _safe_verify(verifier, cfg.repo_root, state)
        needs_human = False
        if vres.ok:
            state.progress["heal"] = 0
            for k, v in (vres.acceptance or {}).items():
                state.mark_acceptance(k, v)
        else:
            _quarantine(state, vres)
            state.progress["heal"] = int(state.progress.get("heal", 0)) + 1
            state.add_blocker("verify", "; ".join(vres.problems) or "校验未通过")
            if state.progress["heal"] > cfg.heal_limit:
                needs_human = True
                state.add_blocker("needs-human",
                                  f"连续 {state.progress['heal']} 轮校验失败，自愈超限，需人工介入")

        state.record_round(state.iteration, action=cfg.agent,
                           result="ok" if vres.ok else "invalid",
                           metrics={**vres.metrics, "agent_rc_ok": agent_ok},
                           new_cover=vres.new_cover)
        atomic_save(state, cfg.run_dir)
        append_ledger(cfg.run_dir, state)
        if needs_human:
            state.finish("blocked", "needs-human: heal 超限")
            atomic_save(state, cfg.run_dir)
            print("[ralph] block: needs-human（heal 超限）")
            return 2


def _safe_verify(verifier, repo_root: Path, state: RalphState) -> VerifyResult:
    """校验器自身异常 → 视为本轮无效，绝不因为工具坏了就承认完成。"""
    try:
        return verifier(repo_root, state)
    except Exception as exc:  # noqa: BLE001
        return VerifyResult(ok=False, problems=[f"verifier error: {type(exc).__name__}: {exc}"])


def _quarantine(state: RalphState, vres: VerifyResult) -> None:
    """本轮未过校验的探针产物移入 artifacts/rejected/，保持沙箱干净可续跑。"""
    target = state.run_dir / "artifacts" / "rejected" / f"iter-{state.iteration:03d}"
    target.mkdir(parents=True, exist_ok=True)
    inbox = state.run_dir / "artifacts" / "inbox"
    if inbox.is_dir():
        for src in sorted(inbox.glob("*.py")):
            shutil.move(str(src), str(target / src.name))
    (target / "problems.txt").write_text("\n".join(vres.problems), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(run(RalphConfig(run_dir=Path(sys.argv[1]), repo_root=Path.cwd())))