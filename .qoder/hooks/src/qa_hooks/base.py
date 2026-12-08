"""钩子统一契约。规则：R-ENG-005

约定：
- decision: allow 放行 / ask 需人工确认 / deny 阻断 / rewrite 纠正参数后放行
- rule_id : 必须回链 .qoder/rules/index.md 中的编号，否则 contract 测试失败
- hint    : 给出可执行的修复指引，不允许只写"不合法"

本仓适配：路径归一以 smart-travel-app/ 为仓库根标记（骨架为 qa-forge/）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Literal

Decision = Literal["allow", "ask", "deny", "rewrite"]

#: 聚合优先级，deny 永远压过 ask
_SEVERITY: Dict[str, int] = {"allow": 0, "rewrite": 1, "ask": 2, "deny": 3}

#: 仓库根标记，用于把任意形态路径归一成仓库相对路径
_REPO_MARKERS = ("smart-travel-app/",)

#: 归一化后仍要视为仓库根前缀的宿主目录
_HOST_ROOTS = ("/workspace/", "/mnt/", "/data/")


@dataclass
class HookResult:
    decision: Decision = "allow"
    reason: str = ""
    rule_id: str = ""
    hint: str = ""
    #: 传给宿主的额外字段（如 rewrite 的新参数、埋点指标）
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_payload(self) -> Dict[str, Any]:
        """输出给宿主（CLI / pre-commit / CI）的稳定结构。"""
        out: Dict[str, Any] = {"decision": self.decision, "ruleId": self.rule_id}
        if self.reason:
            out["reason"] = self.reason
        if self.hint:
            out["hint"] = self.hint
        if self.payload:
            out["payload"] = self.payload
        return out

    @property
    def severity(self) -> int:
        try:
            return _SEVERITY[self.decision]
        except KeyError:  # 非法 decision 一律当最严重处理
            return 99


def aggregate(results: Iterable[HookResult]) -> HookResult:
    """取最严格的一个结果；同级别时保留全部命中，便于一次性告知所有问题。"""
    items = [r for r in results if r.decision != "allow"]
    if not items:
        return HookResult()
    items.sort(key=lambda r: r.severity, reverse=True)
    top = items[0]
    if len(items) == 1:
        return top
    hits: List[str] = []
    for i in items:  # 展平嵌套命中，保证多文件/多钩子时规则号一个不少
        hits.extend(i.metadata.get("hits") or ([i.rule_id] if i.rule_id else []))
    return HookResult(
        decision=top.decision,
        rule_id=top.rule_id,
        reason="; ".join(i.reason for i in items if i.reason),
        hint="; ".join(dict.fromkeys(i.hint for i in items if i.hint)),
        payload=dict(top.payload),
        metadata={"hits": list(dict.fromkeys(hits)), **top.metadata},
    )


def normalize_event(raw: Dict[str, Any]) -> Dict[str, Any]:
    """把宿主事件（Qoder 风格 + 自定义 pre-commit 风格）归一成内部 payload。"""
    event = str(raw.get("hook_event_name") or raw.get("event") or "").lower()
    if event in {"pretooluse", "pre_tool_use"}:
        event = "pre_tool_use"
    elif event in {"posttooluse", "post_tool_use"}:
        event = "post_tool_use"
    tool_input = raw.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        tool_input = {}
    return {
        "event": event,
        "tool_name": str(raw.get("tool_name") or ""),
        "tool_input": tool_input,
        "session": raw.get("session_id") or "",
        "raw": raw,
    }


def rel_path(path: str) -> str:
    """归一成仓库相对 POSIX 路径。

    必须同时处理绝对路径、Windows 反斜杠、./ 前缀 —— 否则锚定正则会被绕过。
    """
    if not path:
        return ""
    p = str(path).replace("\\", "/")
    for marker in _REPO_MARKERS:
        if marker in p:
            p = p.split(marker, 1)[1]
            break
    else:
        for root in _HOST_ROOTS:
            if p.startswith(root):
                p = p[len(root):]
                break
    p = re.sub(r"^\./+", "", p)
    return p.lstrip("/")


def get_path(payload: Dict[str, Any]) -> str:
    ti = payload.get("tool_input") or {}
    for key in ("file_path", "path", "notebook_path"):
        if ti.get(key):
            return rel_path(str(ti[key]))
    return ""


def get_content(payload: Dict[str, Any]) -> str:
    """写类工具的正文；读不到时回退到磁盘内容（pre-commit 场景）。"""
    ti = payload.get("tool_input") or {}
    for key in ("content", "new_string", "text", "command"):
        if ti.get(key):
            return str(ti[key])
    path = ti.get("file_path") or ti.get("path")
    if path:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                return fh.read()
        except OSError:
            return ""
    return ""


def is_pre_write(payload: Dict[str, Any]) -> bool:
    """只在"将要写文件"时干预；读、搜索、执行类事件一律放行。"""
    if payload.get("event") != "pre_tool_use":
        return False
    name = payload.get("tool_name", "")
    return name in {"Write", "Edit", "write", "edit", "MultiEdit",
                    "SearchReplace", "create_file", "write_file"}