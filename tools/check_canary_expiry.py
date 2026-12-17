"""canary 到期守卫：豁免到期仍未清理则阻断。配套 R-HL-005「新增规则流程」第 4 步。

给 canary（continue-on-error）设到期日；到期后若 workflow 里该步骤仍挂着豁免，
本校验退出码 1，逼 owner 要么删豁免转硬阻断、要么显式改期留痕——把"记得提醒"
变成绕不过的门禁。纯 stdlib，可在零依赖 static-gates job 里直接跑。

用法：
    python tools/check_canary_expiry.py --workflow .github/workflows/ci.yml \
        --deadline 2026-12-24 --marker framework.gates.visual_timing \
        --rule "R-HL-005 / TESTUI-2026-0001"

退出码：0 未到期或已清理 / 1 已到期仍挂豁免 / 2 参数或文件错误
到期判定：today > deadline（due 当日仍可 canary，次日 0 点起阻断）。
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import List, Tuple

# 从 marker 行往上回看几行找 continue-on-error（须落在同一步骤块内）
_WINDOW = 6


def find_canary_lines(lines: List[str], marker: str) -> List[int]:
    """返回命中 marker 且同一步骤块内含 `continue-on-error: true` 的行号（0-based）。

    回看遇到上一步骤边界（以 `- ` 起始的行）即停，避免跨步骤误判。
    """
    hits: List[int] = []
    for i, line in enumerate(lines):
        if marker not in line:
            continue
        for j in range(i, max(i - _WINDOW, -1), -1):
            s = lines[j].strip()
            if "continue-on-error: true" in s:
                hits.append(i)
                break
            if j != i and s.startswith("- "):
                break  # 触达上一步骤边界，本步骤无豁免
    return hits


def check(workflow: Path, deadline: str, marker: str, today: str,
          rule: str = "") -> Tuple[bool, List[str]]:
    """返回 (是否阻断, 说明行)。rule 用于 BLOCK 消息回指被守护的规则号（可选）。"""
    d0 = date.fromisoformat(deadline)
    d1 = date.fromisoformat(today)
    hits = find_canary_lines(workflow.read_text(encoding="utf-8").splitlines(), marker)
    if not hits:
        return False, [f"[canary-expiry] PASS：marker `{marker}` 已无 continue-on-error 豁免（已转硬阻断）"]
    if d1 <= d0:
        left = (d0 - d1).days
        return False, [f"[canary-expiry] PASS：canary 生效中，距到期（{deadline}）还有 {left} 天"]
    basis = (f"依据：{rule}「新增规则流程」第 4 步（试跑一周 → 转阻断）。" if rule
             else "依据：「新增规则流程」第 4 步（试跑一周 → 转阻断）。")
    return True, [
        f"[canary-expiry] BLOCK：canary 豁免已于 {deadline} 到期（今天 {today}），"
        f"但 workflow 仍挂着 continue-on-error（行 {[h + 1 for h in hits]}）。",
        f"  处理：删该步骤的 `continue-on-error: true` 转硬阻断，或改 `--deadline` 并说明阻塞原因。",
        f"  {basis}",
    ]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="canary-expiry", description="canary 豁免到期守卫")
    ap.add_argument("--workflow", required=True)
    ap.add_argument("--deadline", required=True, help="canary 最后有效日（YYYY-MM-DD）")
    ap.add_argument("--marker", required=True, help="定位目标步骤的唯一串（如门禁模块路径）")
    ap.add_argument("--rule", default="", help="BLOCK 消息回指的规则号（如 R-CASE-005），可选")
    ap.add_argument("--today", default=date.today().isoformat(), help="注入当前日期（便于测试）")
    args = ap.parse_args(argv)

    wf = Path(args.workflow)
    if not wf.is_file():
        print(f"[canary-expiry] ERROR：workflow 不存在 {wf}", file=sys.stderr)
        return 2
    try:
        blocked, msgs = check(wf, args.deadline, args.marker, args.today, args.rule)
    except ValueError as e:
        print(f"[canary-expiry] ERROR：日期非法 {e}", file=sys.stderr)
        return 2
    for m in msgs:
        print(m, file=sys.stderr if blocked else sys.stdout)
    return 1 if blocked else 0


if __name__ == "__main__":
    raise SystemExit(main())
