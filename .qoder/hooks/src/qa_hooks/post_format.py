"""Post 钩子：只做埋点，永不阻断。规则：R-ENG-006

本仓适配：不引入 ruff/black 依赖，格式化留待后续按需接入；
当前仅当 QA_HOOKS_METRICS 指定路径时追加一行 JSONL 指标，供看板与 eval 消费。
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .base import HookResult, rel_path


def run(payload: dict) -> HookResult:
    if payload.get("event") != "post_tool_use":
        return HookResult()
    ti = payload.get("tool_input") or {}
    path = rel_path(str(ti.get("file_path") or ti.get("path") or ""))
    _emit(payload, path)
    return HookResult(
        decision="allow",
        rule_id="R-ENG-006",
        metadata={"path": path},
    )


def _emit(payload: dict, path: str) -> None:
    target = os.environ.get("QA_HOOKS_METRICS")
    if not target:
        return
    row = {
        "ts": int(time.time()),
        "event": payload.get("event"),
        "tool": payload.get("tool_name"),
        "path": path,
        "session": payload.get("session", ""),
    }
    try:
        p = Path(target)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass  # 埋点失败绝不影响主流程