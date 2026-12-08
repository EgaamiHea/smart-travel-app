"""生产环境护栏：禁止测试工程写/连/操作生产资源。规则：R-ENG-010 / R-ENG-011

同时覆盖两类工具：
- 写文件（Write/Edit）：拦截生产配置与连接串
- 执行命令（Bash）：拦截 --env prod、生产域名、破坏性语句
"""

from __future__ import annotations

import re
from typing import Tuple

from .base import HookResult, get_content, get_path, normalize_event

#: 生产路径特征（仓库相对路径）
PROD_PATH = re.compile(
    r"(^|/)\.env\.prod"              # .env.production / services/.env.prod
    r"|(^|/)prod\.(ya?ml|toml|ini|json)$"
    r"|\.prod\.(ya?ml|toml|ini|json)$"
    r"|(^|/)prod/(config|env|secrets)/",
    re.I,
)

#: 内容特征：生产连接串 / 环境标识
PROD_CONTENT: Tuple[Tuple[str, str], ...] = (
    (r"(mysql|postgres(?:ql)?|redis|mongodb)://[^\s'\"]*prod[^\s'\"]*", "生产库连接串"),
    (r"\bjdbc:[a-z]+://[^\s'\"]*prod[^\s'\"]*", "生产 JDBC 连接串"),
    (r"\bhost[\"']?\s*[:=]\s*[\"'][^\"']*\bprod\b", "配置指向生产主机"),
    (r"\bENV(IRONMENT)?[\"']?\s*[:=]\s*[\"']?prod(uction)?\b", "环境标识为 prod"),
    (r"\bhttps?://[^\s\"']*\bprod\.[^\s\"']*", "请求生产域名"),
)

#: 命令特征
PROD_CMD: Tuple[Tuple[str, str], ...] = (
    (r"--env[ =]prod(uction)?\b", "命令显式指向生产环境"),
    (r"\bkubectl\b.*(-n|--namespace)[ =]prod", "操作生产 namespace"),
    (r"\b(drop\s+table|truncate\s+table)\b", "DDL 破坏性语句"),
    (r"\bdelete\s+from\s+[\w.]+(?![\s\S]*\bwhere\b)", "无 WHERE 的 DELETE"),
    (r"\bgit\s+push\s+.*(--force|-f)\b.*\b(main|master)\b", "强推主干分支"),
)

_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "SearchReplace", "create_file", "write_file"}
_EXEC_TOOLS = {"Bash", "bash", "shell", "execute"}

#: 内容扫描豁免：规则/文档示例与钩子自测样本必然包含反例模式（元内容非真实配置）；
#: 仍受 guard_paths 的 ask 保护，真实配置文件（PROD_PATH）不豁免。与 secret_scan 同口径。
_CONTENT_EXEMPT = re.compile(r"(\.md$|^\.qoder/hooks/tests/)")


def run(payload: dict) -> HookResult:
    payload = normalize_event(payload) if "hook_event_name" in payload else payload
    if payload.get("event") != "pre_tool_use":
        return HookResult()
    tool = payload.get("tool_name", "")
    ti = payload.get("tool_input") or {}

    if tool in _WRITE_TOOLS:
        path = get_path(payload)
        if path and PROD_PATH.search(path):
            return HookResult(
                decision="deny", rule_id="R-ENG-010",
                reason=f"{path} 是生产环境配置文件",
                hint="测试工程只允许 mock/staging 配置；生产配置走密钥托管，不进本仓。",
            )
        content = get_content(payload)
        if path and _CONTENT_EXEMPT.search(path):
            return HookResult()
        for pattern, why in PROD_CONTENT:
            if re.search(pattern, content, re.I):
                return HookResult(
                    decision="deny", rule_id="R-ENG-010",
                    reason=f"{path or '<content>'} 含{why}",
                    hint="环境地址一律走 config/settings.py + .env；禁止把生产连接串写进代码。",
                    metadata={"pattern": pattern},
                )
        return HookResult()

    if tool in _EXEC_TOOLS:
        cmd = str(ti.get("command") or "")
        for pattern, why in PROD_CMD:
            if re.search(pattern, cmd, re.I):
                return HookResult(
                    decision="deny", rule_id="R-ENG-011",
                    reason=f"命令命中生产护栏：{why}",
                    hint="测试工程禁止操作生产资源与破坏性语句；如确需执行请人工在受控环境操作。",
                    metadata={"pattern": pattern},
                )
    return HookResult()