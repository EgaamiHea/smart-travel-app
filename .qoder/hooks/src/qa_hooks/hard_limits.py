"""项目四条硬约束的进程级落地。规则：R-HL-001 / R-HL-002 / R-HL-003 / R-CASE-004

回链 .qoder/rules/hard-limits.md：
1. 定位器只能出现在 pages/（Web）或 tests/mini/pages/（小程序）的 Page Object 类中（R-HL-001）
2. 禁止 time.sleep 硬等待（R-HL-002）
3. 环境地址/账号/Token 禁止硬编码（R-HL-003）
4. 造数幂等（R-HL-004）无法静态判定，见 rules/index.md 的"人工评审"标注

范围边界：只管**测试工程代码**（Python）。被测产品代码不在本钩子职责内——
miniapp/ 下的 WXML/JS 由前端 owner 规范约束，且本钩子基于 Python AST，对 .js 无法判定。
小程序端的硬约束落在 tests/mini/pages/（PO 层）与 tests/mini/（用例层），两者均为 Python。

另承载知识反哺门禁 R-CASE-004（源自历史故障复盘：example.com 改版致 h1 断言失效）：
UI 定位/断言禁止依赖易变结构标签（h1~h6 开头的 CSS 选择器）。

判定基于 AST 而非 grep：docstring/注释里的说明文字不会造成误判。
"""

from __future__ import annotations

import ast
import re
from typing import List, Tuple

from .base import HookResult, get_content, get_path, is_pre_write

CASE_FILE = re.compile(r"^tests/(.*/)?[\w\-.]+\.py$")
#: PO 层（重组后）：tests/ui/pages 为 Web（Playwright），tests/mini/pages 为小程序（minium）
PAGE_FILE = re.compile(r"^tests/(?:ui|mini)/pages/[\w\-.]+\.py$")
#: 压测层（tests/perf/）：独立进程经 `locust -f` 运行，不经 pytest，不套用功能用例的
#  URL/HTTP 分层约束（--host 由命令行传入、压测前用 requests 造数属 locust 常规实践）
PERF_FILE = re.compile(r"^tests/perf/[\w\-.]+\.py$")

#: 用例层禁止出现的定位器方法名（按 AST 属性名精确判定，避免前缀误报）
LOCATOR_METHODS = frozenset({
    # Playwright 同步 API
    "locator", "get_by_role", "get_by_text", "get_by_label", "get_by_placeholder",
    "get_by_test_id", "get_by_alt_text", "get_by_title",
    "query_selector", "query_selector_all",
    # minium（小程序端）：selector 同样只能进 tests/mini/pages/ 的 PO 类
    "get_element", "get_elements", "wait_for_element",
})
#: 易变结构标签选择器（h1~h6 开头），知识反哺 R-CASE-004
VOLATILE_SELECTOR = re.compile(r"^\s*h[1-6]\b")
#: 硬编码 URL
URL_LITERAL = re.compile(r"https?://")
#: 凭据类变量名
CREDENTIAL_NAME = re.compile(r"(?i)(token|password|passwd|secret|api_?key)")
#: 占位符不算硬编码凭据
PLACEHOLDER = re.compile(r"(?i)(example|your[-_]|xxx+|<[^>]+>|\$\{|changeme|placeholder|test_token)")


def run(payload: dict) -> HookResult:
    if not is_pre_write(payload):
        return HookResult()
    path = get_path(payload)
    if not path:
        return HookResult()
    in_pages = bool(PAGE_FILE.match(path))
    in_perf = bool(PERF_FILE.match(path))
    # PO 目录现位于 tests/ 下，须从"用例层"判定中排除，否则其合法 selector 会被误判 R-HL-001；
    # tests/perf/ 压测层同理豁免（见 PERF_FILE 注释）
    in_tests = bool(CASE_FILE.match(path)) and not in_pages and not in_perf
    if not (in_tests or in_pages):
        return HookResult()
    content = get_content(payload)
    if not content.strip():
        return HookResult()
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return HookResult()  # 语法错误由 case_meta 的 R-ENG-003 负责

    problems: List[Tuple[str, str, str]] = []  # (rule_id, reason, hint)
    docstrings = _docstring_nodes(tree)

    for node in ast.walk(tree):
        # R-HL-002：time.sleep / sleep 硬等待（用例层与页面层都禁）
        if isinstance(node, ast.Call) and _is_sleep_call(node):
            problems.append((
                "R-HL-002", f"{path}(L{node.lineno}) 使用 sleep 硬等待",
                "改用 Playwright expect(...) / wait_for_* 显式等待（hard-limits 第 2 条）。"))
        # R-HL-001：用例层出现定位器调用（按属性名精确匹配，避免前缀误报）
        if (in_tests and isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in LOCATOR_METHODS):
            problems.append((
                "R-HL-001", f"{path}(L{node.lineno}) 用例层出现定位器调用 .{node.func.attr}(...)",
                "定位器只能放 tests/ui/pages（Web）或 tests/mini/pages（小程序）的 Page Object 类中，"
                "用例层只调语义化方法。"))
        # 字符串字面量检查（跳过 docstring，避免说明文字误判）
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node not in docstrings:
            value = node.value
            if in_tests and URL_LITERAL.search(value):
                problems.append((
                    "R-HL-003", f"{path}(L{node.lineno}) 硬编码 URL: {value[:60]}",
                    "环境地址走 config/settings.py + .env（hard-limits 第 3 条）。"))
            if in_tests and VOLATILE_SELECTOR.match(value):
                problems.append((
                    "R-CASE-004", f"{path}(L{node.lineno}) 依赖易变结构标签选择器: {value[:40]}",
                    "UI 断言优先稳定属性（title/data-testid），见 rules/common/case-quality.md R-CASE-004。"))
            if in_pages and VOLATILE_SELECTOR.match(value):
                problems.append((
                    "R-CASE-004", f"{path}(L{node.lineno}) 定位器依赖易变结构标签: {value[:40]}",
                    "定位器优先级 test-id > data-* > 文本 > CSS；h1~h6 结构标签随改版失效。"))

    # R-HL-003：用例层硬编码凭据赋值（TOKEN = "真实值" 这类）
    if in_tests:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                name = target.id if isinstance(target, ast.Name) else (
                    target.attr if isinstance(target, ast.Attribute) else "")
                if (name and CREDENTIAL_NAME.search(name)
                        and isinstance(node.value, ast.Constant)
                        and isinstance(node.value.value, str)
                        and len(node.value.value) >= 6
                        and not PLACEHOLDER.search(node.value.value)):
                    problems.append((
                        "R-HL-003", f"{path}(L{node.lineno}) 硬编码凭据 {name}",
                        "账号/Token 从 settings（.env）读取，禁止写死在用例里。"))

    if problems:
        rule_id, reason, hint = problems[0]
        return HookResult(
            decision="deny", rule_id=rule_id,
            reason="; ".join(p[1] for p in problems[:3]),
            hint="; ".join(dict.fromkeys(p[2] for p in problems)),
            metadata={"problem_count": len(problems),
                      "hits": list(dict.fromkeys(p[0] for p in problems))},
        )
    return HookResult()


def _is_sleep_call(node: ast.Call) -> bool:
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "sleep":
        return True
    return isinstance(func, ast.Name) and func.id == "sleep"


def _docstring_nodes(tree: ast.AST) -> set:
    """收集模块/类/函数的 docstring 节点，字面量检查时豁免。"""
    nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                nodes.add(body[0].value)
    return nodes