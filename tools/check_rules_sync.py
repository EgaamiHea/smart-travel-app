"""规则一致性校验：rules/index.md ↔ 钩子 rule_id ↔ 规则文件可达。

用法：python tools/check_rules_sync.py [--root .]
退出码：0 一致 / 1 漂移。进 make doctor 与 ci-core。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Set

ROW = re.compile(r"^\|\s*(R-[A-Z]+-\d{3})\s*\|([^|]*)\|")
RULE_ID = re.compile(r"R-[A-Z]+-\d{3}")


def index_rows(root: Path) -> List[tuple]:
    index = root / ".qoder" / "rules" / "index.md"
    if not index.is_file():
        return []
    rows = []
    for line in index.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line.strip())
        if m:
            rows.append((m.group(1), m.group(2).strip()))
    return rows


def hook_rule_ids(root: Path) -> Set[str]:
    found: Set[str] = set()
    for py in (root / ".qoder" / "hooks" / "src" / "qa_hooks").glob("*.py"):
        found.update(RULE_ID.findall(py.read_text(encoding="utf-8")))
    return found


def check(root: Path) -> List[str]:
    problems: List[str] = []
    rows = index_rows(root)
    if not rows:
        return ["rules/index.md 不存在或无规则表"]
    known = {rid for rid, _ in rows}

    # 1) 钩子引用的规则号必须登记
    for rid in sorted(hook_rule_ids(root)):
        if rid not in known:
            problems.append(f"钩子引用 {rid} 未在 rules/index.md 登记")

    # 2) 索引引用的规则文件必须可达（取文件路径部分，去掉 #锚点 与括号说明）
    rules_dir = root / ".qoder" / "rules"
    for rid, ref in rows:
        path_part = ref.split("#")[0].split("（")[0].strip()
        if not path_part.endswith(".md"):
            continue
        if not (rules_dir / path_part).is_file():
            problems.append(f"{rid} 引用的规则文件不可达: {path_part}")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="规则索引一致性校验")
    parser.add_argument("--root", default=".")
    args = parser.parse_args(argv)
    problems = check(Path(args.root))
    if problems:
        for p in problems:
            print(f"[rules-sync] DRIFT: {p}", file=sys.stderr)
        return 1
    print("[rules-sync] OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())