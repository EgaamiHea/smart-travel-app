"""轮次硬校验：Agent 说"做完了"不算，跑出来的信号才算。

本仓适配：
- sandbox_verifier：探针产物在 run 目录 artifacts/inbox/，按 tests/ 虚拟路径
  复用 qa_hooks 单一实现过钩子（与 pre-commit 同一份判定，不另写规则）；
- pytest_verifier：真跑 pytest，用退出码 + junitxml 计数判定（零新增依赖）。
"""

from __future__ import annotations

import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS_SRC = REPO_ROOT / ".qoder" / "hooks" / "src"
if str(HOOKS_SRC) not in sys.path:
    sys.path.insert(0, str(HOOKS_SRC))

from qa_hooks.runner import evaluate_pre  # noqa: E402

from .state import RalphState  # noqa: E402


@dataclass
class VerifyResult:
    ok: bool
    metrics: Dict[str, Any] = field(default_factory=dict)
    new_cover: List[str] = field(default_factory=list)
    acceptance: Dict[str, bool] = field(default_factory=dict)
    problems: List[str] = field(default_factory=list)


Verifier = Callable[[Path, RalphState], VerifyResult]


def _collect_cover(run_dir: Path) -> List[str]:
    """约定：Agent 每轮把已覆盖测试点写入 artifacts/covered.txt（一行一个，只追加）。"""
    f = run_dir / "artifacts" / "covered.txt"
    if not f.is_file():
        return []
    return [line.strip() for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]


def sandbox_verifier(min_points: int = 3, acceptance_key: str = "A1") -> Verifier:
    """demo/沙箱校验器：覆盖点数 + 探针文件过钩子，两个客观信号都认。

    探针文件按 tests/<name> 虚拟路径送 qa_hooks —— 历史违规产物
    （缺 trace / time.sleep / locator / 硬编码地址）在这里就会被拦。
    """

    def _verify(repo_root: Path, state: RalphState) -> VerifyResult:
        cover = _collect_cover(state.run_dir)
        inbox = state.run_dir / "artifacts" / "inbox"
        files = sorted(inbox.glob("*.py")) if inbox.is_dir() else []
        problems: List[str] = []
        for f in files:
            payload = {"event": "pre_tool_use", "tool_name": "Write",
                       "tool_input": {"file_path": f"tests/{f.name}",
                                      "content": f.read_text(encoding="utf-8")}}
            res = evaluate_pre(payload)
            if res.decision in {"deny", "ask"}:
                problems.append(f"{f.name}: {res.decision} {res.rule_id} {res.reason}")
        if not files and not cover:
            problems.append("本轮无产物（covered.txt 与 inbox 均空）")
        ok = not problems
        return VerifyResult(ok=ok, metrics={"points": len(cover), "inbox_files": len(files)},
                            new_cover=cover, problems=problems,
                            acceptance={acceptance_key: ok and len(cover) >= min_points})

    return _verify


def pytest_verifier(target_paths: List[str],
                    acceptance_check: Optional[Callable[[Dict[str, Any]], Dict[str, bool]]] = None
                    ) -> Verifier:
    """真实校验器：跑 pytest，只信退出码与 junitxml 计数。"""

    def _verify(repo_root: Path, state: RalphState) -> VerifyResult:
        metrics: Dict[str, Any] = {}
        problems: List[str] = []
        xml_path = state.run_dir / "artifacts" / f"iter-{state.iteration:03d}.xml"
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", *target_paths, f"--junitxml={xml_path}",
             "-p", "no:cacheprovider"],
            cwd=repo_root, capture_output=True, text=True, timeout=900)
        metrics["pytest_rc"] = proc.returncode
        if proc.returncode not in (0, 1):        # 1 = 有失败但仍产出报告
            problems.append(f"pytest 启动失败 rc={proc.returncode}")
        if xml_path.is_file():
            suite = ET.parse(xml_path).getroot().find("testsuite")
            if suite is not None:
                tests = int(suite.get("tests", 0))
                bad = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
                metrics.update({"tests": tests, "failures": bad})
                if bad:
                    problems.append(f"pytest 有 {bad} 条失败/错误")
                if tests == 0:
                    problems.append("pytest 未收集到任何用例")
        else:
            problems.append("未产出 junitxml 报告")
        cover = _collect_cover(state.run_dir)
        acc = acceptance_check(metrics) if acceptance_check else {}
        return VerifyResult(ok=not problems, metrics=metrics, new_cover=cover,
                            acceptance=acc, problems=problems)

    return _verify


def always_accept(*_ignored) -> Verifier:
    """试点/联调用：跳过硬校验（务必在 plan.md 里标注风险）。"""
    def _wrap(repo_root: Path, state: RalphState) -> VerifyResult:
        return VerifyResult(ok=True, new_cover=_collect_cover(state.run_dir))
    return _wrap