"""故障反哺闭环核对：知识条目声称的规则/用例/门禁必须真实存在。

规则：R-KB-002（7 天内至少落地一条反哺项，规则 ← 故障双向可查）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
HOOKS_SRC = Path(__file__).resolve().parents[1] / ".qoder" / "hooks" / "src"
if str(HOOKS_SRC) not in sys.path:
    sys.path.insert(0, str(HOOKS_SRC))

from build_kb_index import build as build_kb  # noqa: E402
from qa_hooks.rules_manifest import known_rule_ids  # noqa: E402

_RULE_IN_TEXT = re.compile(r"R-[A-Z]+-\d{3}")
GRACE_DAYS = 7          # occurred → 反哺落地窗口
WINDOW = 12             # 规则号与故障号必须落在同一个小节内，否则等于没建立关联


def _days_between(a: str, b: str) -> Optional[int]:
    try:
        d0 = date.fromisoformat(str(a).strip())
        d1 = date.fromisoformat(str(b).strip())
    except ValueError:
        return None
    return (d1 - d0).days


def _rules_referencing(entry_id: str, repo_root: Path) -> Set[str]:
    """规则正文里是否**就近**提到该故障号——保证「规则 ← 故障」双向可查。

    只要求同文件同小节（±WINDOW 行），文件级匹配会被无关条目蒙混过关。
    """
    found: Set[str] = set()
    for md in (repo_root / ".qoder" / "rules").rglob("*.md"):
        lines = md.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if entry_id not in line:
                continue
            around = "\n".join(lines[max(0, i - WINDOW):i + WINDOW + 1])
            found |= set(_RULE_IN_TEXT.findall(around))
    return found


def check(repo_root: Path, today: str) -> List[str]:
    kb_root = repo_root / "knowledge"
    if not kb_root.is_dir():
        return [f"knowledge/ 不存在: {kb_root}"]
    entries, problems = build_kb(kb_root)
    if problems:                        # 索引自身不合法时不继续核对，避免连带误报
        return problems

    rules = set(known_rule_ids(repo_root / ".qoder" / "rules" / "index.md"))
    for e in entries:
        eid, fb = e["id"], e["feedback"]
        landed = sum(len(v) for v in fb.values())
        for r in fb["rules"]:
            if r not in rules:
                problems.append(f"{eid}: 反哺规则 {r} 未在 .qoder/rules/index.md 登记（R-KB-002）")
            elif r not in _rules_referencing(eid, repo_root):
                problems.append(f"{eid}: 规则 {r} 已登记但未回指本故障，历史不可追溯")
        for case in fb["cases"]:
            if not (repo_root / case).is_file():
                problems.append(f"{eid}: 反哺用例不存在 {case}（声称已补但仓库里没有，R-KB-002）")
        for gate in fb["gates"]:
            if not (repo_root / gate).is_file():
                problems.append(f"{eid}: 反哺门禁不存在 {gate}")

        if not landed and e["status"] != "closed":
            spent = _days_between(e["occurred"], today)
            if spent is None:
                problems.append(f"{eid}: occurred/due 日期非法 {e['occurred']}")
            elif spent > GRACE_DAYS:
                problems.append(f"{eid}: 故障后 {spent} 天仍无任何反哺项落地（阈值 {GRACE_DAYS} 天，"
                                f"R-KB-002）")
            elif spent < 0:
                problems.append(f"{eid}: occurred {e['occurred']} 晚于今天，日期不可能")

        if e["status"] == "closed" and landed == 0:
            problems.append(f"{eid}: closed 却零反哺项，等于没闭环")

        stale = _days_between(e.get("due") or e["occurred"], today)
        if e["status"] == "open" and stale and stale > GRACE_DAYS:
            problems.append(f"{eid}: status=open 已超期 {stale} 天，必须转为 action 或说明阻塞")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="知识库反哺闭环核对")
    ap.add_argument("--root", default=".")
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    problems = check(Path(args.root).resolve(), args.today)
    if args.json:
        print(json.dumps({"problems": problems}, ensure_ascii=False))
    else:
        print(f"[kb-sync] 核对完成，问题 {len(problems)} 项")
        for x in problems:
            print(f"  ✗ {x}")
        if not problems:
            print("  ✓ 每条故障知识都能落到规则或用例上")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())