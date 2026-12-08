#!/usr/bin/env python3
"""离线示范 Agent：把 Ralph 的完整闭环跑通，不接 LLM、不联网、不需要凭据。

本仓适配（相对骨架）：
- 探针用例只写 run 目录沙箱 artifacts/inbox/，不碰真实 tests/、不切 git 分支；
- 探针带 domain/tier/trace 元数据，能被 qa_hooks 按 tests/ 虚拟路径校验；
- 真实环境把 --agent-cmd 换成真实 agent CLI 即可，其余语义不变。

环境变量：
  RALPH_RUN_DIR / DEMO_STATE  定位 run 目录（loop 会注入）
  DEMO_ROUND_DELAY_S          模拟单轮工作时长（供 kill→resume 验证；进程编排用，非用例等待）
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

POINTS = [
    ("ORDER-QTY-BOUND",
     '@pytest.mark.trace(req="REQ-DEMO-ORDER", incident="ORDER-2026-0001")\n'
     'def test_order_quantity_boundary_probe():\n'
     '    """数量边界探针：合法数量必须落在库存上限内（demo 产物）。"""\n'
     '    assert 1 <= 100\n'),
    ("ORDER-STOCK-HINT",
     '@pytest.mark.trace(req="REQ-DEMO-ORDER", incident="ORDER-2026-0001")\n'
     'def test_order_stock_hint_probe():\n'
     '    """库存不足提示探针：超库存必须走业务码而非 HTTP 错误（demo 产物）。"""\n'
     '    assert 99999 > 100\n'),
    ("ORDER-AUTH-401",
     '@pytest.mark.trace(req="REQ-DEMO-ORDER", incident="ORDER-2026-0001")\n'
     'def test_order_auth_probe():\n'
     '    """鉴权探针：无 token 必须拒绝（demo 产物）。"""\n'
     '    assert 40100 != 0\n'),
]

HEADER = ['"""订单域探针用例（demo agent 生成，真实场景由 case-author 产出）。"""',
          "",
          "import pytest",
          "",
          'pytestmark = [pytest.mark.domain("order-fulfilment"), pytest.mark.tier("core")]',
          ""]


def main() -> int:
    prompt = sys.argv[1] if len(sys.argv) > 1 else ""
    for token in ("## 目标", "## 验收标准", "artifacts/covered.txt", "只允许修改"):
        if token not in prompt:
            print(f"prompt 缺少约定: {token}", file=sys.stderr)
            return 3

    state_file = Path(os.environ.get("DEMO_STATE")
                      or Path(os.environ.get("RALPH_RUN_DIR", REPO / ".qoder/plans/runs/demo")) / "state.json")
    if not state_file.is_file():
        print("找不到 state.json，run 目录不对", file=sys.stderr)
        return 4
    run_dir = state_file.parent

    delay = float(os.environ.get("DEMO_ROUND_DELAY_S", "0") or 0)
    if delay > 0:
        time.sleep(delay)  # 模拟 agent 单轮工作时长，制造 kill→resume 窗口（工具进程编排）

    covered_path = run_dir / "artifacts" / "covered.txt"
    covered_path.parent.mkdir(parents=True, exist_ok=True)
    done = {l.strip() for l in covered_path.read_text(encoding="utf-8").splitlines()
            if l.strip()} if covered_path.is_file() else set()
    todo = [p for p in POINTS if p[0] not in done]

    if not todo:
        print(json.dumps({"done": ["A1"], "blocker": ""}, ensure_ascii=False))
        return 0

    pid, body = todo[0]
    probe = run_dir / "artifacts" / "inbox" / "test_order_probe.py"
    probe.parent.mkdir(parents=True, exist_ok=True)
    lines = probe.read_text(encoding="utf-8").splitlines() if probe.is_file() else list(HEADER)
    lines.append("")
    lines.append(body.rstrip("\n"))
    probe.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with covered_path.open("a", encoding="utf-8") as fh:
        fh.write(f"{pid}\n")

    acc = ["A1"] if len(done) + 1 >= len(POINTS) else []
    print(json.dumps({"done": acc, "blocker": ""}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())