"""凭据泄露扫描。规则：R-ENG-010

只拦"看起来是真凭据"的字面量；占位符（example/xxx/your-*/<...>）放行，
避免 .env.example 与文档示例被误伤。
"""

from __future__ import annotations

import re
from typing import Tuple

from .base import HookResult, get_content, get_path, is_pre_write

#: (正则, 说明) —— 命中即视为疑似真实凭据
SECRET_PATTERNS: Tuple[Tuple[str, str], ...] = (
    (r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----", "私钥内容"),
    (r"\bAKIA[0-9A-Z]{16}\b", "AWS Access Key ID"),
    (r"\bghp_[A-Za-z0-9]{36}\b", "GitHub Personal Access Token"),
    (r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b", "Slack Token"),
    (r"\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}\b", "JWT 字面量"),
    (r"(?i)\b(password|passwd|secret|api_?key|access_?token)\s*[:=]\s*[\"'][^\"']{8,}[\"']",
     "硬编码凭据字面量"),
)

#: 占位符特征：命中则不视为真实凭据
_PLACEHOLDER = re.compile(
    r"(?i)(example|your[-_]|xxx+|<[^>]+>|\$\{|changeme|placeholder|test_token)"
)

#: 模板/示例文件整体豁免（仍受 guard_paths 的 ask 保护）
_EXEMPT_PATH = re.compile(r"(\.env\.example$|\.md$|/tests?/|(^|/)tests?/|_test\.py$|test_[\w]+\.py$)")


def run(payload: dict) -> HookResult:
    if not is_pre_write(payload):
        return HookResult()
    path = get_path(payload)
    if path and _EXEMPT_PATH.search(path):
        return HookResult()
    content = get_content(payload)
    if not content:
        return HookResult()
    for pattern, why in SECRET_PATTERNS:
        for m in re.finditer(pattern, content):
            snippet = m.group(0)
            if _PLACEHOLDER.search(snippet):
                continue
            return HookResult(
                decision="deny", rule_id="R-ENG-010",
                reason=f"{path or '<content>'} 疑似泄露{why}",
                hint="凭据一律走环境变量/.env（gitignore）；代码里只留 settings 引用，"
                     "示例文件用 .env.example + 占位符。",
                metadata={"pattern": pattern},
            )
    return HookResult()