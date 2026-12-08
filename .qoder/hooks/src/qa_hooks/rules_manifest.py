"""规则索引读取器：让钩子能自证"我引用的规则真实存在"。规则：R-ENG-005"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import FrozenSet, Optional

REPO_ROOT = Path(__file__).resolve().parents[4]
INDEX = REPO_ROOT / ".qoder" / "rules" / "index.md"

_ROW = re.compile(r"^\|\s*(R-[A-Z]+-\d{3})\s*\|")


@lru_cache(maxsize=1)
def known_rule_ids(index_path: Optional[Path] = None) -> FrozenSet[str]:
    """解析 rules/index.md 表格第一列，返回规则号集合。"""
    path = index_path or INDEX
    if not path.is_file():
        return frozenset()
    found = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        m = _ROW.match(line.strip())
        if m:
            found.add(m.group(1))
    return frozenset(found)