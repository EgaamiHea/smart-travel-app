"""宿主接线入口。

    python -m qa_hooks.runner pre          # 从 stdin 读宿主事件，输出 decision JSON
    python -m qa_hooks.runner post         # 同上，post 事件
    python -m qa_hooks.runner pre-commit f1 f2 ...   # git / pre-commit 模式

退出码约定：0 放行 / 1 阻断 / 2 需人工确认。
本地 pre-commit、CI、Agent PreToolUse 必须复用本入口 —— 三处判定只有一份实现。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .base import HookResult, aggregate, normalize_event
from .registry import POST_WRITE_HOOKS, PRE_WRITE_HOOKS, run_all

EXIT_CODE: Dict[str, int] = {"allow": 0, "rewrite": 0, "ask": 2, "deny": 1}


def evaluate_pre(raw: Dict[str, Any]) -> HookResult:
    payload = normalize_event(raw)
    return aggregate(run_all(PRE_WRITE_HOOKS, payload))


def evaluate_post(raw: Dict[str, Any]) -> HookResult:
    payload = normalize_event(raw)
    results = run_all(POST_WRITE_HOOKS, payload)
    return aggregate([r for r in results if r.decision != "allow"]) if results else HookResult()


def _file_payload(path: str) -> Dict[str, Any]:
    p = Path(path)
    try:
        content = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
    except OSError:
        content = ""
    return {
        "event": "pre_tool_use",
        "tool_name": "Write",
        "tool_input": {"file_path": path, "content": content},
    }


def _emit(result: HookResult, *, json_out: bool, stream=None) -> int:
    stream = stream or sys.stderr
    decision = result.decision if result.decision in EXIT_CODE else "deny"
    if json_out:
        print(json.dumps(result.to_payload(), ensure_ascii=False))
    elif decision != "allow":
        print(f"[qa-hooks] {decision.upper()} {result.rule_id}: {result.reason}", file=stream)
        if result.hint:
            print(f"  ↳ {result.hint}", file=stream)
    return EXIT_CODE[decision]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="qa-hooks", description="smart-travel-app 硬门禁钩子入口")
    parser.add_argument("mode", choices=["pre", "post", "pre-commit"])
    parser.add_argument("files", nargs="*", help="pre-commit 模式下的待检查文件")
    parser.add_argument("--json", action="store_true", help="输出宿主可读 JSON")
    args = parser.parse_args(argv)

    if args.mode in {"pre", "post"}:
        try:
            raw = json.loads(sys.stdin.read() or "{}")
            if not isinstance(raw, dict):
                raise TypeError(f"事件应为对象，收到 {type(raw).__name__}")
        except (json.JSONDecodeError, TypeError) as exc:
            # 宿主送错格式也必须可见失败，静默 allow 等于门禁消失
            return _emit(HookResult(decision="deny", rule_id="R-ENG-005",
                                    reason=f"宿主事件不是合法 JSON: {exc}",
                                    hint="检查 .qoder/settings.json 里 hook 的 stdin 接线"),
                         json_out=args.json)
        if args.mode == "post":
            result = evaluate_post(raw)
            return 0 if not args.json else _emit(result, json_out=True)
        return _emit(evaluate_pre(raw), json_out=args.json)

    # pre-commit：任一文件 deny → 1；否则有 ask → 2；全 allow → 0
    results = [evaluate_pre(_file_payload(file)) for file in args.files]
    return _emit(aggregate(results), json_out=args.json)


if __name__ == "__main__":
    raise SystemExit(main())