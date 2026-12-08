"""零依赖 frontmatter 解析（只支持本项目用到的 YAML 子集）。

为什么不用 pyyaml：见 R-ENG-001 —— 新增依赖需说明框架内无等价能力；
此处只需 key: value / 内联数组 / 块数组 / 折叠标量，手写实现更可审计。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple, Union

_FM = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.S)
_KEY = re.compile(r"^([A-Za-z_][\w-]*):\s*(.*)$")


@dataclass
class Doc:
    path: Path
    meta: dict = field(default_factory=dict)
    body: str = ""

    @property
    def exists(self) -> bool:
        return self.path.is_file()

    def body_lines(self) -> List[str]:
        return [l for l in self.body.splitlines() if l.strip()]

    def text(self) -> str:
        return self.body


def split_frontmatter(text: str) -> Tuple[str, str]:
    m = _FM.match(text)
    return (m.group(1), text[m.end():]) if m else ("", text)


def parse_frontmatter(fm: str) -> dict:
    """支持：`k: v` / `k: [a, b]` / `k: {a: 1}` / `k:` + `- item` / `k: |` 多行块。"""
    meta: dict = {}
    lines = fm.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or raw.lstrip().startswith("#"):
            i += 1
            continue
        m = _KEY.match(raw)
        if not m or raw.startswith((" ", "\t")):
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in {"|", ">", "|-", ">-"}:                     # 折叠标量
            block, i = _collect_block(lines, i + 1)
            meta[key] = block.strip()
            continue
        if val.startswith(("[", "{")):
            # 内联数组/map，可能被排版换行折断：必须续行，否则后半截静默丢失
            val, last = _flow(lines, i, val)
            meta[key] = _inline_list(val) if val.startswith("[") else _inline_map(val)
            i = last + 1
            continue
        if val == "":                                         # 可能是块数组或一层嵌套 map
            nested, j = _collect_map(lines, i + 1)
            if nested:
                meta[key] = nested
                i = j
                continue
            items, j = _collect_items(lines, i + 1)
            if items:
                meta[key] = items
                i = j
                continue
            meta[key] = ""
            i += 1
            continue
        meta[key] = _scalar(val)
        i += 1
    return meta


def _collect_map(lines: List[str], start: int) -> Tuple[dict, int]:
    """解析一层缩进的 `k: v`（budget/expect 用到）。"""
    out: Dict = {}
    i = start
    while i < len(lines):
        raw = lines[i]
        if not raw.strip() or not raw.startswith((" ", "\t")):
            break
        m = _KEY.match(raw.strip())
        if not m or raw.strip().startswith("- "):
            break
        key, val = m.group(1), m.group(2).strip()
        if val.startswith(("[", "{")):
            val, last = _flow(lines, i, val)
            out[key] = _inline_list(val) if val.startswith("[") else _inline_map(val)
            i = last + 1
        else:
            out[key] = _scalar(val)
            i += 1
    return out, i


def _flow(lines: List[str], i: int, val: str) -> Tuple[str, int]:
    """把换行折断的内联数组/map 续成一行。

    `[a,\\n b]` 只取 a 会让"声称的判据"悄悄少一半，比报错更危险。
    """
    text, last = val, i
    while not _balanced(text) and last + 1 < len(lines):
        nxt = lines[last + 1]
        if not nxt.strip() or not nxt.startswith((" ", "\t")):
            break
        text += " " + nxt.strip()
        last += 1
    return text, last


def _balanced(text: str) -> bool:
    depth, quote = 0, ""
    for ch in text:
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
    return depth <= 0


def _collect_block(lines: List[str], start: int) -> Tuple[str, int]:
    out, i = [], start
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith((" ", "\t"))):
        out.append(lines[i].strip())
        i += 1
    return "\n".join(out), i


def _collect_items(lines: List[str], start: int) -> Tuple[List[str], int]:
    out, i = [], start
    while i < len(lines) and lines[i].strip().startswith("- "):
        out.append(_scalar(lines[i].strip()[2:]))
        i += 1
    return out, i


def _inline_list(val: str) -> list:
    inner = val.strip()[1:-1].strip()
    return [_scalar(x) for x in inner.split(",") if x.strip()] if inner else []


def _inline_map(val: str) -> dict:
    inner = val.strip()[1:-1].strip()
    out = {}
    for part in (x for x in inner.split(",") if x.strip()):
        k, _, v = part.partition(":")
        out[k.strip()] = _scalar(v)
    return out


def _scalar(val: str):
    v = val.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def load(path: Union[Path, str]) -> Doc:
    p = Path(path)
    if not p.is_file():
        return Doc(path=p)
    fm, body = split_frontmatter(p.read_text(encoding="utf-8"))
    return Doc(path=p, meta=parse_frontmatter(fm), body=body)


def as_list(value) -> List[str]:
    if value in (None, ""):
        return []
    return value if isinstance(value, list) else [str(value)]