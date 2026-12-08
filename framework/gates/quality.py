"""质量门禁：通过率 + 断言密度。规则：R-CASE-002

判定逻辑只在此实现一次，Makefile / GitHub CI / Jenkins 均调用本模块：
    python -m framework.gates.quality --junit artifacts/junit.xml \
        --tests-dir tests --min-density 1.5

- 通过率：junitxml 中 failures+errors > 0 → 阻断（skipped 不计失败）
- 断言密度：AST 统计 tests/ 用例的 assert 语句 + expect(...) 调用，
  除以用例数（含参数化展开前的函数数）；低于 --min-density → 阻断
"""

from __future__ import annotations

import argparse
import ast
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple


def parse_junit(path: Path) -> Dict[str, int]:
    """汇总 junitxml 的 tests/failures/errors/skipped。"""
    root = ET.parse(str(path)).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for suite in suites:
        for key in totals:
            totals[key] += int(suite.get(key, 0))
    return totals


def count_asserts(tree: ast.AST) -> int:
    """assert 语句 + expect(...) 调用都算显式断言（Playwright 语义）。"""
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            count += 1
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id == "expect"):
            count += 1
    return count


def case_density(tests_dir: Path) -> Tuple[int, int, List[str]]:
    """返回 (断言总数, 用例函数数, 明细)。只统计 test_*.py 的 test_* 函数/方法。"""
    total_asserts = 0
    total_cases = 0
    detail: List[str] = []
    for file in sorted(tests_dir.rglob("test_*.py")):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                n = count_asserts(node)
                total_asserts += n
                total_cases += 1
                detail.append(f"{file.name}::{node.name}={n}")
    return total_asserts, total_cases, detail


def evaluate(junit: Path, tests_dir: Path, min_density: float) -> Tuple[bool, List[str]]:
    """返回 (是否通过, 阻断原因列表)。"""
    problems: List[str] = []
    totals = parse_junit(junit)
    bad = totals["failures"] + totals["errors"]
    if bad > 0:
        problems.append(f"存在 {bad} 条失败/错误用例（failures={totals['failures']}, "
                        f"errors={totals['errors']}），通过率门禁不达标")
    asserts, cases, _ = case_density(tests_dir)
    if cases == 0:
        problems.append("未识别到任何用例，无法计算断言密度")
    else:
        density = asserts / cases
        if density < min_density:
            problems.append(f"断言密度 {density:.2f} < 阈值 {min_density:.2f}"
                            f"（{asserts} 断言 / {cases} 用例），违反 R-CASE-002")
    return (not problems), problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="quality-gate", description="通过率 + 断言密度门禁")
    parser.add_argument("--junit", required=True, help="pytest --junitxml 产物路径")
    parser.add_argument("--tests-dir", default="tests")
    parser.add_argument("--min-density", type=float, default=1.5,
                        help="断言密度阈值（存量基线 1.5，新用例目标 3.0，见 R-CASE-002）")
    args = parser.parse_args(argv)

    ok, problems = evaluate(Path(args.junit), Path(args.tests_dir), args.min_density)
    if ok:
        print("[quality-gate] PASS")
        return 0
    for p in problems:
        print(f"[quality-gate] BLOCK: {p}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())