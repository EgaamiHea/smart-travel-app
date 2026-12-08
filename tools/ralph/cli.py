"""Ralph CLI：start / resume / status / next。

    .venv/bin/python tools/ralph/cli.py start  --plan .qoder/plans/runs/demo --objective "..." --acceptance A1
    .venv/bin/python tools/ralph/cli.py resume --plan .qoder/plans/runs/demo   # 中断后唯一正确动作
    .venv/bin/python tools/ralph/cli.py status --plan .qoder/plans/runs/demo   # 只读，不改状态
    .venv/bin/python tools/ralph/cli.py next   --plan .qoder/plans/runs/demo   # CI 调度：该不该再跑

默认 agent-cmd 指向离线 demo_agent（不接 LLM）；接真实 agent 只需替换 --agent-cmd。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.ralph.loop import DEMO_AGENT, RalphConfig, run  # noqa: E402
from tools.ralph.state import RalphState, atomic_save  # noqa: E402
from tools.ralph.stop import decide_stop  # noqa: E402
from tools.ralph.verify import (always_accept, pytest_verifier,  # noqa: E402
                                sandbox_verifier)


def _verifier(args: argparse.Namespace):
    """验收信号来源必须显式选择：默认沙箱校验（覆盖点数 + 探针过钩子）。"""
    if args.verifier == "pytest":
        return pytest_verifier([t for t in args.target.split(",") if t])
    if args.verifier == "none":
        return always_accept()
    return sandbox_verifier(args.min_points, args.acceptance_key)


def _cfg(args: argparse.Namespace) -> RalphConfig:
    agent_cmd = args.agent_cmd.split() if args.agent_cmd else [sys.executable, str(DEMO_AGENT)]
    return RalphConfig(
        run_dir=Path(args.plan),
        repo_root=Path(args.repo_root or REPO_ROOT),
        objective=args.objective or "",
        acceptance=[a.strip() for a in args.acceptance.split(",") if a.strip()] or ["A1"],
        agent=args.agent,
        agent_cmd=agent_cmd,
        max_iterations=args.max_iterations,
        wall_clock_min=args.wall_clock_min,
        round_timeout_s=args.round_timeout_s,
        verifier=_verifier(args),
    )


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="ralph")
    parser.add_argument("action", choices=["start", "resume", "status", "next"])
    parser.add_argument("--plan", required=True, help="plan 运行目录，含 state.json")
    parser.add_argument("--objective", default="")
    parser.add_argument("--acceptance", default="", help="逗号分隔的验收项，如 A1,A2,A3")
    parser.add_argument("--agent", default="case-author")
    parser.add_argument("--agent-cmd", default="", help="留空 = 离线 demo_agent")
    parser.add_argument("--repo-root", default="")
    parser.add_argument("--max-iterations", type=int, default=12)
    parser.add_argument("--wall-clock-min", type=int, default=40)
    parser.add_argument("--round-timeout-s", type=int, default=420)
    parser.add_argument("--verifier", default="sandbox", choices=["sandbox", "pytest", "none"],
                        help="验收信号来源：sandbox=覆盖点+探针过钩子，pytest=真跑测试")
    parser.add_argument("--target", default="", help="pytest 校验模式下的用例路径（逗号分隔）")
    parser.add_argument("--min-points", type=int, default=3, help="sandbox 模式达成阈值")
    parser.add_argument("--acceptance-key", default="A1", help="sandbox 模式回写的验收项")
    args = parser.parse_args(argv)

    plan = Path(args.plan)
    if args.action == "status":
        # 只读：直接读 JSON，绝不触发 load_or_init 的状态迁移
        if not (plan / "state.json").is_file():
            print(f"[ralph] 无 state.json: {plan}")
            return 1
        data = json.loads((plan / "state.json").read_text(encoding="utf-8"))
        print(json.dumps({"status": data.get("status"), "iteration": data.get("iteration"),
                          "covered": data.get("progress", {}).get("covered_points", []),
                          "acceptance": data.get("objective"), "blockers": data.get("blockers", [])[-3:],
                          "note": data.get("note")}, ensure_ascii=False, indent=2))
        return 0

    if args.action == "next":      # 只问一句"下一轮该不该跑"，供 CI 调度
        st = RalphState.load_or_init(plan)
        verdict, why = decide_stop(st, _cfg(args))
        print(f"{verdict}: {why}")
        return 0 if verdict == "continue" else 1

    if args.action == "resume" and not (plan / "state.json").is_file():
        print(f"[ralph] resume 需要已存在的 state.json，请先 start：{plan}")
        return 1

    st = RalphState.load_or_init(plan, acceptance=args.acceptance.split(",") if args.acceptance else None)
    if args.acceptance:
        st.objective["acceptance"] = [a.strip() for a in args.acceptance.split(",") if a.strip()]
    st.note = args.objective or st.note
    atomic_save(st, plan)
    return run(_cfg(args))


if __name__ == "__main__":
    raise SystemExit(main())