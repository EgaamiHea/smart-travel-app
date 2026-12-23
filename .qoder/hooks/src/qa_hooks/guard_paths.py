"""保护路径写拦截。规则：R-ENG-007 / R-ENG-008 / R-ENG-009 / R-ENG-010 / R-ENG-012

规范、门禁判定逻辑、全局 conftest 属于"影响面大于单次任务"的文件，
不得由生成用例的任务顺带修改。本仓适配：全局夹具链现位于 tests/conftest.py（子目录 conftest 不误伤）。
"""

from __future__ import annotations

import re
from typing import Tuple

from .base import HookResult, get_path, is_pre_write

#: (正则, 规则号, 修复指引) —— 正则一律针对仓库相对路径且锚定
PROTECTED: Tuple[Tuple[str, str, str], ...] = (
    (r"^\.qoder/rules/", "R-ENG-007",
     "规范变更需单独评审（Owner 见 rules/index.md），不得在生成用例的任务里顺带修改。"),
    (r"^framework/gates/", "R-ENG-007",
     "质量门禁是判定逻辑，修改必须走架构评审并补一条退化回归用例。"),
    (r"^\.qoder/skills/domain-router/", "R-ENG-008",
     "域入口路由影响全域分派，变更需 platform 会签后单独提交。"),
    (r"(^|/)\.env(\.|$)", "R-ENG-010",
     "禁止写入环境凭据文件，改用 .env.example 模板 + 本地 .env（已被 gitignore）。"),
    (r"^tests/conftest\.py$", "R-ENG-012",
     "全局 conftest（tests/conftest.py）影响全部用例的夹具链，需测试 Owner 确认后再改。"),
    (r"^ci/", "R-ENG-009",
     "流水线定义变更需 platform 评审，CI 编排不应由用例任务修改。"),
)


def run(payload: dict) -> HookResult:
    if not is_pre_write(payload):
        return HookResult()
    path = get_path(payload)
    if not path:
        return HookResult()
    for pattern, rule_id, why in PROTECTED:
        if re.search(pattern, path):
            return HookResult(
                decision="ask",
                rule_id=rule_id,
                reason=f"{path} 命中保护路径（{pattern}）",
                hint=why,
                metadata={"pattern": pattern},
            )
    return HookResult()