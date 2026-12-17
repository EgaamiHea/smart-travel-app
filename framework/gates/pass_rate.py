"""测试执行度量门禁：通过率 + 达标线判定 + 标准化度量出口。规则：R-CASE-005

把"执行多少、通过多少、通过率、达标线"变成每次可见的数字与可门禁的阈值，
对齐团队级测试看板口径（总数/已执行/通过/失败/跳过/通过率/达标线/耗时）。
判定逻辑只在此实现一次：运行时摘要插件 framework/metrics_plugin.py 与 CI
均复用本模块的 compute_metrics / format_summary / evaluate，避免口径两处漂移。

口径（经确认，2026-12-17）：
- 已执行 executed = passed + failed + errors（skipped 不计入分母）
- 通过率 pass_rate = passed / executed；executed == 0 视为"无有效执行"
- 达标线 min_pass_rate 默认 0.98；低于线 → 阻断（CI 先 canary 观察一周转硬阻断）

用法：
    python -m framework.gates.pass_rate --junit artifacts/junit.xml \
        --min-pass-rate 0.98 --json-out artifacts/metrics.json

退出码：0 达标 / 1 未达标或无有效执行 / 2 参数或文件错误
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

#: 达标线默认值（团队看板口径 98%）；CLI --min-pass-rate 与运行时插件共用此常量
DEFAULT_MIN_PASS_RATE = 0.98


@dataclass
class Metrics:
    """一次执行的度量快照。executed/total/pass_rate 为派生量。"""

    passed: int
    failed: int
    errors: int
    skipped: int
    duration: float = 0.0

    @property
    def executed(self) -> int:
        """已执行 = 通过 + 失败 + 错误（跳过不计入，符合确认口径）。"""
        return self.passed + self.failed + self.errors

    @property
    def total(self) -> int:
        """收集到的用例总数 = 已执行 + 跳过。"""
        return self.executed + self.skipped

    @property
    def pass_rate(self) -> float:
        """通过率 = 通过 / 已执行；无有效执行时为 0.0。"""
        return self.passed / self.executed if self.executed else 0.0


def compute_metrics(passed: int, failed: int, errors: int, skipped: int,
                    duration: float = 0.0) -> Metrics:
    """从计数构造 Metrics（运行时插件从 terminalreporter.stats 喂数）。"""
    return Metrics(passed=passed, failed=failed, errors=errors,
                   skipped=skipped, duration=duration)


def parse_junit(path: Path) -> Metrics:
    """从 junitxml 汇总度量：passed = tests - failures - errors - skipped。

    兼容单 testsuite 根与 testsuites 包裹两种结构（与 quality.py 一致）。
    """
    root = ET.parse(str(path)).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = failures = errors = skipped = 0
    duration = 0.0
    for suite in suites:
        tests += int(suite.get("tests", 0) or 0)
        failures += int(suite.get("failures", 0) or 0)
        errors += int(suite.get("errors", 0) or 0)
        skipped += int(suite.get("skipped", 0) or 0)
        duration += float(suite.get("time", 0) or 0)
    passed = max(tests - failures - errors - skipped, 0)
    return compute_metrics(passed, failures, errors, skipped, duration)


def is_compliant(m: Metrics, min_rate: float) -> bool:
    """达标判据：有有效执行且通过率不低于达标线。"""
    return m.executed > 0 and m.pass_rate >= min_rate


def format_summary(m: Metrics, min_rate: float) -> str:
    """标准化度量块（运行时插件与 CLI 共用，纯 ASCII 边框保证 CI 日志可渲染）。"""
    if m.executed == 0:
        verdict = "— 无有效执行（全部跳过或未收集到用例）"
        rate = "N/A"
    else:
        verdict = "✓ 达标" if is_compliant(m, min_rate) else "✗ 未达标"
        rate = f"{m.pass_rate:.1%}"
    return "\n".join([
        "======== 测试执行度量 (R-CASE-005) ========",
        f"总用例 {m.total} | 已执行 {m.executed} | 跳过 {m.skipped}",
        f"通过 {m.passed} | 失败 {m.failed} | 错误 {m.errors}",
        f"通过率 {rate} ({m.passed}/{m.executed}) | 达标线 {min_rate:.1%} -> {verdict}",
        f"耗时 {m.duration:.2f}s",
        "==========================================",
    ])


def evaluate(m: Metrics, min_rate: float) -> Tuple[bool, List[str]]:
    """返回 (是否通过, 阻断原因列表)。"""
    if m.executed == 0:
        return False, [
            f"无有效执行用例（skipped={m.skipped}），无法计算通过率；"
            f"确认 .env/BASE_URL 已配置、用例未被整体跳过（R-CASE-005）",
        ]
    if m.pass_rate < min_rate:
        return False, [
            f"通过率 {m.pass_rate:.2%} < 达标线 {min_rate:.2%}"
            f"（{m.passed}/{m.executed}，failed={m.failed}, errors={m.errors}），"
            f"违反 R-CASE-005",
        ]
    return True, []


def write_json(m: Metrics, min_rate: float, path: Path) -> None:
    """度量落盘，供看板/CI 消费（artifacts/ 已 gitignore，不入库）。"""
    payload = {
        "rule": "R-CASE-005",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "min_pass_rate": min_rate,
        "compliant": is_compliant(m, min_rate),
        "pass_rate": round(m.pass_rate, 4),
        "executed": m.executed,
        "total": m.total,
    }
    for key, value in asdict(m).items():
        payload[key] = round(value, 3) if isinstance(value, float) else value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="pass-rate-gate",
                                 description="通过率度量门禁 (R-CASE-005)")
    ap.add_argument("--junit", required=True, help="pytest --junitxml 产物路径")
    ap.add_argument("--min-pass-rate", type=float, default=DEFAULT_MIN_PASS_RATE,
                    help=f"达标线（默认 {DEFAULT_MIN_PASS_RATE:.0%}）")
    ap.add_argument("--json-out", default="",
                    help="度量 JSON 落盘路径（如 artifacts/metrics.json）")
    args = ap.parse_args(argv)

    junit = Path(args.junit)
    if not junit.is_file():
        print(f"[pass-rate-gate] ERROR：junitxml 不存在 {junit}", file=sys.stderr)
        return 2

    m = parse_junit(junit)
    print(format_summary(m, args.min_pass_rate))
    if args.json_out:
        write_json(m, args.min_pass_rate, Path(args.json_out))

    ok, problems = evaluate(m, args.min_pass_rate)
    if ok:
        print("[pass-rate-gate] PASS")
        return 0
    for p in problems:
        print(f"[pass-rate-gate] BLOCK: {p}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
