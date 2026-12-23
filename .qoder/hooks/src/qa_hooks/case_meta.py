"""用例元数据完整性。规则：R-CASE-001 / R-CASE-003 / R-ENG-003

每个用例必须自证来源与分级：
- @pytest.mark.trace(req=... | incident=... | contract=...)  ← 无来源不许合入
- @pytest.mark.tier("smoke|core|full|perf")
- @pytest.mark.domain("travel")

本仓适配：用例路径锚定 tests/（骨架为 suites/<域>/tests/）。
"""

from __future__ import annotations

import ast
import re
from typing import FrozenSet, Tuple

from .base import HookResult, get_content, get_path, is_pre_write
from ._ast import collect_test_items

CASE_FILE = re.compile(r"^tests/(.*/)?test_[\w\-.]+\.py$")
REQUIRED_MARKS: Tuple[str, ...] = ("trace", "tier", "domain")
TRACE_SOURCE_KEYS: Tuple[str, ...] = ("req", "incident", "contract")
VALID_TIERS: FrozenSet[str] = frozenset({"smoke", "core", "full", "perf"})


def is_case_file(path: str) -> bool:
    return bool(CASE_FILE.match(path))


def run(payload: dict) -> HookResult:
    if not is_pre_write(payload):
        return HookResult()
    path = get_path(payload)
    if not path or not is_case_file(path):
        return HookResult()
    content = get_content(payload)
    if not content.strip():
        return HookResult()

    try:
        tree = ast.parse(content)
    except SyntaxError as exc:
        return HookResult(
            decision="deny",
            rule_id="R-ENG-003",
            reason=f"{path} 无法解析（第 {exc.lineno} 行语法错误）",
            hint="先本地 `python -m py_compile <file>` 通过再提交。",
        )

    items = list(collect_test_items(tree))
    if not items:
        return HookResult(
            decision="ask",
            rule_id="R-CASE-003",
            reason=f"{path} 未识别到任何用例（无 test_* 函数/方法）",
            hint="确认命名符合 test_*，或该文件不该放在 tests/ 下。",
        )

    problems = []
    for item in items:
        missing = [m for m in REQUIRED_MARKS if m not in item.marks]
        if missing:
            problems.append(f"{item.name}(L{item.lineno}) 缺 {','.join(missing)}")
            continue
        if item.mark_kwargs.get("trace"):
            keys = set(item.mark_kwargs["trace"]) - {"*args"}
            if not (keys & set(TRACE_SOURCE_KEYS)):
                problems.append(f"{item.name}(L{item.lineno}) trace 未声明来源"
                                f"（req/incident/contract 至少一项）")
        tier = (item.mark_kwargs.get("tier", {}) or {}).get("*args", "").strip()
        if tier and tier not in VALID_TIERS:
            problems.append(f"{item.name}(L{item.lineno}) tier={tier} 非法，应为 {sorted(VALID_TIERS)}")

    if problems:
        shown = "; ".join(problems[:3]) + (f" …共 {len(problems)} 处" if len(problems) > 3 else "")
        return HookResult(
            decision="deny",
            rule_id="R-CASE-001",
            reason=f"{path}: {shown}",
            hint="为每个用例补 @pytest.mark.domain/tier/trace，示例见 "
                 "tests/api/test_flight.py（trace 回链契约版本与 TC 编号）",
            metadata={"problem_count": len(problems), "case_count": len(items)},
        )
    return HookResult()