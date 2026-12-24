"""依赖与分层护栏。规则：R-ENG-001

- tests/ 禁 import requests/httpx/urllib.request：HTTP 调用必须走 tests/api/clients 封装层
  （本仓复用 Playwright APIRequestContext，不引入额外 HTTP 依赖）。
  注：clients 封装层现位于 tests/api/clients/，属封装层而非用例层，豁免本护栏。
- requirements.txt 变更 → ask：新增依赖需说明用途并登记注释（单一依赖清单约定）。
"""

from __future__ import annotations

import ast
import re
from typing import FrozenSet

from .base import HookResult, get_content, get_path, is_pre_write
from ._ast import imported_modules

CASE_FILE = re.compile(r"^tests/(.*/)?[\w\-.]+\.py$")
#: 封装层（重组后位于 tests/api/clients/）：允许自带 HTTP 能力，不归“用例层”约束
CLIENT_FILE = re.compile(r"^tests/api/clients/[\w\-.]+\.py$")
#: 压测层（tests/perf/）：独立进程经 `locust -f` 运行，不经 pytest；压测前用 requests
#  打 admin/reset 造数属 locust 常规实践（此时无 HttpUser.client 可用），豁免本护栏
PERF_FILE = re.compile(r"^tests/perf/[\w\-.]+\.py$")
FORBIDDEN_IMPORTS: FrozenSet[str] = frozenset({"requests", "httpx", "urllib.request", "aiohttp"})


def run(payload: dict) -> HookResult:
    if not is_pre_write(payload):
        return HookResult()
    path = get_path(payload)
    if not path:
        return HookResult()

    if path == "requirements.txt":
        return HookResult(
            decision="ask", rule_id="R-ENG-001",
            reason="requirements.txt 是全仓唯一依赖清单，变更需登记",
            hint="新增依赖必须 == 精确版本 + 注释用途，并说明为何现有依赖无等价能力。",
        )

    if not (CASE_FILE.match(path) and not CLIENT_FILE.match(path) and not PERF_FILE.match(path)):
        return HookResult()
    content = get_content(payload)
    if not content.strip():
        return HookResult()
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return HookResult()  # 语法错误由 case_meta 的 R-ENG-003 负责

    bad = sorted({m.split(".")[0] if m.split(".")[0] in FORBIDDEN_IMPORTS else m
                  for m in imported_modules(tree)
                  if m in FORBIDDEN_IMPORTS or m.split(".")[0] in FORBIDDEN_IMPORTS})
    if bad:
        return HookResult(
            decision="deny", rule_id="R-ENG-001",
            reason=f"{path} 直接 import {','.join(bad)}",
            hint="HTTP 调用收敛到 tests/api/clients 层（复用 Playwright APIRequestContext），"
                 "用例层只调 OrderApi 等语义化方法。",
            metadata={"imports": bad},
        )
    return HookResult()