"""文档门禁：frontmatter 完整、无占位文档、链接可达、表格/代码块结构合法。

规则：R-DOC-001（frontmatter 必填）/ R-DOC-002（active 不得是占位）/ R-DOC-003（链接可达）。
本仓适配：只管 docs/**（knowledge 条目由 build_kb_index 管，规则文件由 check_rules_sync 管，
同一文件只归一个 owner 管，避免两套必填字段互相打架）；生成物（含"禁止手工编辑"标记）豁免。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import List, Optional, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mdfront import load, split_frontmatter  # noqa: E402

ACTIVE, DRAFT, DEPRECATED = "active", "draft", "deprecated"
STALE_DAYS = 180
DEFAULT_GLOBS = ("docs/**/*.md",)
GENERATED_MARK = "禁止手工编辑"     # 生成物由各自的生成器 --check 负责，文档门禁不重复管

REQUIRED = ("title", "owner", "status", "last_reviewed", "scope")
STATUSES = {ACTIVE, DRAFT, DEPRECATED}
MIN_LINES = 30

LINK = re.compile(r"\]\(([^)\s]+)")
FENCE = re.compile(r"^\s*(```|~~~)")
SEP_CELL = re.compile(r":?-{1,}:?")


def iter_docs(repo_root: Path, globs: Tuple[str, ...]) -> List[Path]:
    seen = set()
    for g in globs:
        for p in repo_root.glob(g):
            if p.is_file() and "node_modules" not in p.parts and p not in seen:
                seen.add(p)
    return sorted(seen)


def check_doc(path: Path, repo_root: Path, today: str = "") -> List[str]:
    text = path.read_text(encoding="utf-8")
    rel = path.relative_to(repo_root).as_posix()
    if GENERATED_MARK in text:
        return []                        # 生成物交给各自的生成器 --check
    fm, body = split_frontmatter(text)
    if not fm.strip():
        return [f"{rel}: 缺 frontmatter（R-DOC-001）"]
    doc = load(path)
    problems = [f"{rel}: 缺 frontmatter 字段 {k}" for k in REQUIRED if not doc.meta.get(k)]

    status = str(doc.meta.get("status", "")).strip()
    if status not in STATUSES:
        problems.append(f"{rel}: status 非法 {status!r}，可选 {sorted(STATUSES)}")

    lines = [l for l in body.splitlines() if l.strip()]
    if status == ACTIVE and len(lines) < MIN_LINES:
        problems.append(f"{rel}: {status} 文档正文仅 {len(lines)} 行 < {MIN_LINES}"
                        f"（占位文档，改 status: draft 或补内容，R-DOC-002）")

    if not any(l.startswith("#") for l in lines):
        problems.append(f"{rel}: 无标题行")

    fences = [l for l in text.splitlines() if FENCE.match(l)]
    if len(fences) % 2:
        problems.append(f"{rel}: 代码块围栏未闭合（{len(fences)} 个）")

    problems += _check_tables(rel, text)
    problems += _check_links(rel, body, repo_root, path.parent)
    if today and status == ACTIVE and doc.meta.get("last_reviewed"):
        problems += _check_stale(rel, str(doc.meta["last_reviewed"]), today)
    return problems


def _check_tables(rel: str, text: str) -> List[str]:
    """表格第二行必须是 |---| 分隔行，否则整张表在 markdown 里只是纯文本。

    先把连续的表格行聚成一块，再看每块的第二行（代码块内的示例表格不参与）。
    """
    problems = []
    lines = text.splitlines()
    in_fence = False
    run: List[int] = []

    def flush(block: List[int]) -> None:
        if len(block) >= 2 and not _is_sep_row(lines[block[1]]):
            problems.append(f"{rel}:{block[0] + 1}: 表格缺分隔行 |---|（markdown 无法渲染）")

    for i, line in enumerate(lines):
        if FENCE.match(line):
            flush(run)
            run, in_fence = [], not in_fence
            continue
        if in_fence:
            continue
        if _is_table_row(line):
            run.append(i)
        else:
            flush(run)
            run = []
    flush(run)
    return problems


def _is_table_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and len(s) > 2


def _is_sep_row(line: str) -> bool:
    if not _is_table_row(line):
        return False
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    return all(SEP_CELL.fullmatch(c) for c in cells)


def _check_links(rel: str, body: str, repo_root: Path, base: Path) -> List[str]:
    problems = []
    for target in LINK.findall(body):
        if target.startswith(("http://", "https://", "mailto:", "#", "ftp://")):
            continue
        clean = target.split("#", 1)[0]
        if not clean:
            continue
        p = (base / clean).resolve() if not clean.startswith("/") else (repo_root / clean.lstrip("/"))
        if not p.exists():
            problems.append(f"{rel}: 链接失效 {target}（R-DOC-003 单一真相源要求链接可跳转）")
    return problems


def _check_stale(rel: str, last_reviewed: str, today: str) -> List[str]:
    try:
        d0 = _date(last_reviewed)
        d1 = _date(today)
    except ValueError as exc:
        return [f"{rel}: 日期格式非法 {exc}"]
    if d1 < d0:
        return [f"{rel}: last_reviewed {last_reviewed} 晚于今天 {today}（时钟或填写错误）"]
    days = (d1 - d0).days
    if days > STALE_DAYS:
        return [f"{rel}: 已 {days} 天未复核（阈值 {STALE_DAYS}），owner 需复审或标 deprecated"]
    return []


def _date(text: str) -> date:
    parts = [int(x) for x in text.strip().split("-")]
    if len(parts) != 3 or any(p <= 0 for p in parts[:2]):
        raise ValueError(f"期望 YYYY-MM-DD，收到 {text!r}")
    return date(*parts)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="docs 文档门禁")
    ap.add_argument("--root", default=".")
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--globs", nargs="*", default=list(DEFAULT_GLOBS))
    ap.add_argument("--today", default="", help="YYYY-MM-DD，传入则做过期复核检查")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    repo = Path(args.root).resolve()
    files = [repo / p for p in args.paths] if args.paths else iter_docs(repo, tuple(args.globs))
    report = {}
    for f in files:
        if not f.is_file():
            report[f.relative_to(repo).as_posix()] = [f"文件不存在: {f}"]
            continue
        problems = check_doc(f, repo, args.today)
        if problems:
            report[f.relative_to(repo).as_posix()] = problems

    if args.json:
        print(json.dumps({"checked": len(files), "blocked": report}, ensure_ascii=False, indent=2))
    else:
        print(f"[docs] 检查 {len(files)} 篇，阻断 {len(report)} 篇")
        for f, probs in report.items():
            for x in probs:
                print(f"  ✗ {x}")
    return 1 if report else 0


if __name__ == "__main__":
    raise SystemExit(main())