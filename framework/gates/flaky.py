"""flaky 判定：同一用例多次执行结果不一致即抖动。规则：R-CASE-004 治理配套

用法：
    python -m framework.gates.flaky --reports artifacts/run-*.xml --max-rate 0.02

输入为 N 次重复执行的 junitxml（/test.run 连跑 20 次产物）；
flaky 率 = 结果不一致的用例数 / 总用例数，超过阈值阻断。
"""

from __future__ import annotations

import argparse
import glob
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Set, Tuple


def case_results(junit: Path) -> Dict[str, str]:
    """单份报告：用例全名 → passed|failed|skipped。"""
    out: Dict[str, str] = {}
    for case in ET.parse(str(junit)).getroot().iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '')}"
        if case.find("failure") is not None or case.find("error") is not None:
            out[name] = "failed"
        elif case.find("skipped") is not None:
            out[name] = "skipped"
        else:
            out[name] = "passed"
    return out


def flaky_cases(reports: List[Path]) -> Tuple[Set[str], int]:
    """返回 (抖动用例集合, 出现过的用例总数)。skipped 不参与一致性判定。"""
    history: Dict[str, Set[str]] = {}
    for report in reports:
        for name, result in case_results(report).items():
            if result == "skipped":
                continue
            history.setdefault(name, set()).add(result)
    flaky = {name for name, results in history.items() if len(results) > 1}
    return flaky, len(history)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="flaky 率门禁")
    parser.add_argument("--reports", nargs="+", required=True, help="junitxml 通配或列表")
    parser.add_argument("--max-rate", type=float, default=0.02)
    args = parser.parse_args(argv)

    paths: List[Path] = []
    for pattern in args.reports:
        paths.extend(Path(p) for p in sorted(glob.glob(pattern)))
    if len(paths) < 2:
        print("[flaky-gate] BLOCK: 至少需要 2 份重复执行报告才能判定抖动", file=sys.stderr)
        return 1
    flaky, total = flaky_cases(paths)
    rate = len(flaky) / total if total else 0.0
    if rate > args.max_rate:
        print(f"[flaky-gate] BLOCK: flaky 率 {rate:.2%} > {args.max_rate:.2%}，"
              f"抖动用例: {sorted(flaky)}", file=sys.stderr)
        return 1
    print(f"[flaky-gate] PASS: flaky 率 {rate:.2%}（{len(flaky)}/{total}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())