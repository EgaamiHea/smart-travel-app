"""扫描 knowledge/**，校验必填字段并生成索引。规则：R-KB-001"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mdfront import as_list, load  # noqa: E402

REQUIRED_COMMON = ("id", "type", "title", "domain", "owner", "status",
                   "occurred", "detected_by", "root_cause_class", "detection_gap", "feedback")
REQUIRED_BY_TYPE = {"incident": ("severity", "due"), "pattern": ("severity",), "playbook": ()}
TYPES = set(REQUIRED_BY_TYPE)
STATUSES = {"open", "action", "closed", "active", "deprecated"}
# 根因五分类对齐 triage agent
ROOT_CAUSES = {"product-defect", "case-defect", "environment", "flaky", "contract-drift"}
# 空话黑名单：detection_gap 必须给出可操作的缺口，不允许"暂无/待补充/不重要"
FILLER = ("暂无", "待补充", "待定", "无", "n/a", "todo", "略")
GAP_MIN_CHARS = 40


def _blank(value) -> bool:
    if isinstance(value, (dict, list)):
        return not value
    return not str(value or "").strip()


INDEX_HEAD = ("<!-- 本文件由 `python -m tools.build_kb_index` 生成，禁止手工编辑。 -->\n"
              "\n# 知识库索引\n\n"
              "| ID | 类型 | 域 | 标题 | 状态 | Owner | 反哺项 | 文件 |\n|---|---|---|---|---|---|---|---|\n")


def iter_entries(kb_root: Path) -> List[Path]:
    return sorted(p for p in kb_root.rglob("*.md") if p.name not in {"README.md", "index.md"})


def feedback_counts(meta: dict) -> dict:
    fb = meta.get("feedback") or {}
    fb = fb if isinstance(fb, dict) else {}
    return {k: as_list(fb.get(k)) for k in ("rules", "cases", "gates")}


def validate(doc, entries: list) -> List[str]:
    """返回违规列表；空列表 = 合规。entries 用于查重 id。"""
    if not doc.exists:
        return [f"{doc.path}: 文件不存在"]
    if not doc.meta:
        return [f"{doc.path}: 缺 frontmatter（R-KB-001）"]
    problems = []
    meta = doc.meta
    for key in REQUIRED_COMMON:
        if _blank(meta.get(key)):
            problems.append(f"{meta.get('id', doc.path)}: 缺必填字段 {key}")
    for key in REQUIRED_BY_TYPE.get(str(meta.get("type", "")), ()):
        if _blank(meta.get(key)):
            problems.append(f"{meta.get('id', doc.path)}: type={meta.get('type')} 必须给出 {key}")
    if meta.get("type") and meta["type"] not in TYPES:
        problems.append(f"{meta['id']}: type 非法 {meta['type']}，可选 {sorted(TYPES)}")
    if meta.get("status") and meta["status"] not in STATUSES:
        problems.append(f"{meta['id']}: status 非法 {meta['status']}")
    if meta.get("root_cause_class") and meta["root_cause_class"] not in ROOT_CAUSES:
        problems.append(f"{meta['id']}: root_cause_class 非法 {meta['root_cause_class']}，"
                        f"可选 {sorted(ROOT_CAUSES)}")
    gap = str(meta.get("detection_gap", "")).strip()
    if gap:
        if len(gap) < GAP_MIN_CHARS:
            problems.append(f"{meta['id']}: detection_gap 过短（{len(gap)}<{GAP_MIN_CHARS}），"
                            f"需说明具体缺口（R-KB-001）")
        low = gap.replace(" ", "").lower()
        if low in {f.replace(" ", "").lower() for f in FILLER}:
            problems.append(f"{meta['id']}: detection_gap 是占位空话（R-KB-001）")
    fb = feedback_counts(meta)
    if meta.get("status") == "closed" and not any(fb.values()):
        problems.append(f"{meta['id']}: status=closed 但无任何反哺项，不得凭空关闭（R-KB-002）")
    dup = [e for e in entries if e is not doc and e.meta.get("id") == meta.get("id")]
    if dup:
        problems.append(f"{meta['id']}: ID 与 {dup[0].path} 重复，ID 必须唯一")
    if meta.get("id") and doc.path.stem != str(meta["id"]):
        problems.append(f"{meta['id']}: id 与文件名 {doc.path.stem} 不一致，检索与报错都会对不上")
    return problems


def build(kb_root: Path) -> Tuple[List[dict], List[str]]:
    docs = [load(p) for p in iter_entries(kb_root)]
    problems = [x for d in docs for x in validate(d, docs)]
    entries = []
    for d in docs:
        fb = feedback_counts(d.meta)
        entries.append({
            "id": d.meta.get("id", ""),
            "type": d.meta.get("type", ""),
            "domain": d.meta.get("domain", ""),
            "title": d.meta.get("title", ""),
            "status": d.meta.get("status", ""),
            "severity": d.meta.get("severity", ""),
            "owner": d.meta.get("owner", ""),
            "root_cause_class": d.meta.get("root_cause_class", ""),
            "occurred": str(d.meta.get("occurred", "")),
            "due": str(d.meta.get("due", "")),
            "file": d.path.relative_to(kb_root.parent).as_posix() if kb_root in d.path.parents else d.path.as_posix(),
            "feedback": fb,
            "feedback_count": sum(len(v) for v in fb.values()),
        })
    return entries, problems


def render_index(entries: List[dict]) -> str:
    rows = []
    for e in entries:
        rows.append(f"| {e['id']} | {e['type']} | {e['domain']} | {e['title']} | {e['status']} "
                    f"| {e['owner']} | {e['feedback_count']} | `{e['file']}` |")
    by_domain: Dict[str, int] = {}
    for e in entries:
        by_domain[e["domain"]] = by_domain.get(e["domain"], 0) + 1
    stats = ("\n## 统计\n\n"
             f"- 条目：{len(entries)}\n"
             + "".join(f"- {d}：{n}\n" for d, n in sorted(by_domain.items()))
             + f"- 零反哺条目：{sum(1 for e in entries if e['feedback_count'] == 0)}\n")
    return INDEX_HEAD + "\n".join(rows) + "\n" + stats


def _stale(kb_root: Path, entries: List[dict]) -> List[str]:
    """--check：已提交的 index.md/index.json 必须与源文件一致，防止只改文档不跑生成器。"""
    problems = []
    idx_md = kb_root / "index.md"
    if idx_md.is_file() and idx_md.read_text(encoding="utf-8") != render_index(entries):
        problems.append("index.md 已过期，请运行 python -m tools.build_kb_index")
    idx_json = kb_root / "index.json"
    if idx_json.is_file():
        try:
            on_disk = json.loads(idx_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"index.json 无法解析: {exc}")
            return problems
        if on_disk.get("entries") != entries:
            problems.append("index.json 已过期，请运行 python -m tools.build_kb_index")
    else:
        problems.append("缺少 index.json，请运行 python -m tools.build_kb_index")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="知识库索引生成/校验")
    ap.add_argument("--root", default="knowledge")
    ap.add_argument("--check", action="store_true", help="只校验不写文件（CI 用）")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    kb_root = Path(args.root).resolve()
    if not kb_root.is_dir():
        print(f"[kb] 目录不存在: {kb_root}", file=sys.stderr)
        return 2
    entries, problems = build(kb_root)
    if args.check:
        problems = problems + _stale(kb_root, entries)
    else:
        (kb_root / "index.md").write_text(render_index(entries), encoding="utf-8")
        (kb_root / "index.json").write_text(
            json.dumps({"schema": "kb-index/v1", "entries": entries}, ensure_ascii=False, indent=2),
            encoding="utf-8")

    if args.json:
        print(json.dumps({"entries": len(entries), "problems": problems}, ensure_ascii=False))
    else:
        print(f"[kb] 条目 {len(entries)} 条，问题 {len(problems)} 项")
        for x in problems:
            print(f"  ✗ {x}")
        if not args.check:
            print(f"  → {kb_root / 'index.md'}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())