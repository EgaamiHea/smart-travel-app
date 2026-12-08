"""校验 .qoder/skills 可路由、可追溯、预算受控。规则：R-ENG-015

本仓适配：suite 概念由 tests/ 承担（域入口 suite 必须指向 tests）；
正文非空行数 12~150（长内容拆 references/ 懒加载）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mdfront import as_list, load  # noqa: E402

LAYERS = {"entry", "domain-entry", "sub", "cross-cutting"}
DESC_MAX = 200
TOKEN_BUDGET_MAX = 40000
BODY_MIN = 12
BODY_MAX = 150
LINK = re.compile(r"\]\(([^)]+)\)")


def skill_files(skills_root: Path) -> List[Path]:
    return sorted(skills_root.rglob("SKILL.md"))


def resolve(rel: str, repo_root: Path) -> Optional[Path]:
    rel = rel.split("#", 1)[0]
    for base in (repo_root / ".qoder", repo_root):
        p = (base / rel)
        if p.exists():
            return p
    return None


def find_skill(name: str, skills_root: Path) -> Optional[Path]:
    """技能可在域目录下或平铺；同名多处分列本身就是路由隐患。"""
    hits = sorted(p for p in skills_root.rglob(name) if p.is_dir() and (p / "SKILL.md").is_file())
    return hits[0] if len(hits) == 1 else None


def lint_doc(doc, repo_root: Path, skills_root: Path) -> List[str]:
    meta = doc.meta
    sid = meta.get("name") or doc.path.parent.name
    problems: List[str] = []
    if not meta:
        return [f"{doc.path}: 缺 frontmatter（R-ENG-015）"]

    if meta.get("name") != doc.path.parent.name:
        problems.append(f"{sid}: name={meta.get('name')!r} 与目录名 {doc.path.parent.name} 不一致")
    desc = str(meta.get("description", "")).strip()
    if not desc:
        problems.append(f"{sid}: 缺 description（Agent 靠它决定是否加载）")
    elif len(desc) > DESC_MAX:
        problems.append(f"{sid}: description {len(desc)} 字符 > {DESC_MAX}，"
                        f"压缩成「使用场景 + 关键词」两句")

    layer = meta.get("layer", "")
    if layer not in LAYERS:
        problems.append(f"{sid}: layer 非法 {layer!r}，可选 {sorted(LAYERS)}")
    if layer == "domain-entry":
        if not meta.get("domain"):
            problems.append(f"{sid}: 域入口必须声明 domain")
        if not meta.get("suite"):
            problems.append(f"{sid}: 域入口必须绑定 suite（否则产出无处可写）")
        elif not resolve(str(meta["suite"]), repo_root):
            problems.append(f"{sid}: suite 目录不存在 {meta['suite']}")
    if layer in {"sub", "cross-cutting"} and not as_list(meta.get("keywords")):
        problems.append(f"{sid}: 子技能必须有 keywords，否则路由无法命中")
    if layer == "sub":
        inherits = str(meta.get("inherits", ""))
        if not inherits:
            problems.append(f"{sid}: L2 子技能必须声明 inherits（域入口）")
        elif not find_skill(inherits, skills_root):
            problems.append(f"{sid}: inherits 指向不存在的技能 {inherits}")

    budget = meta.get("budget") or {}
    if not isinstance(budget, dict) or not budget:
        problems.append(f"{sid}: 缺 budget（懒加载纪律，禁止全量读入 references/）")
    else:
        tokens = budget.get("max_context_tokens")
        if not str(tokens or "").isdigit():
            problems.append(f"{sid}: budget.max_context_tokens 必须是整数，收到 {tokens!r}")
        elif int(tokens) > TOKEN_BUDGET_MAX:
            problems.append(f"{sid}: 预算 {tokens} > {TOKEN_BUDGET_MAX}，超预算的 skill 会挤掉用例上下文")

    for sub in as_list(meta.get("sub_skills")):
        if not find_skill(str(sub), skills_root):
            problems.append(f"{sid}: sub_skills 指向不存在的技能 {sub}（路由会在运行时断链）")
    for planned in as_list(meta.get("planned")):
        if find_skill(str(planned), skills_root):
            problems.append(f"{sid}: {planned} 已落地但仍挂在 planned，请移入 sub_skills")

    for rule in as_list(meta.get("rules")):
        if not resolve(str(rule), repo_root):
            problems.append(f"{sid}: rules 引用不存在 {rule}")

    for target in LINK.findall(doc.body):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        if not (doc.path.parent / target.split("#", 1)[0]).resolve().exists():
            problems.append(f"{sid}: 文内链接失效 {target}")

    lines = len(doc.body_lines())
    if lines < BODY_MIN:
        problems.append(f"{sid}: 正文过短（{lines} 行），无法指导执行")
    elif lines > BODY_MAX:
        problems.append(f"{sid}: 正文 {lines} 行 > {BODY_MAX}，长内容拆到 references/ 懒加载")
    return problems


def build(skills_root: Path, repo_root: Path) -> Tuple[List[dict], List[str]]:
    docs = [load(p) for p in skill_files(skills_root)]
    problems = [x for d in docs for x in lint_doc(d, repo_root, skills_root)]
    entries = [{"name": d.meta.get("name", d.path.parent.name),
                "layer": d.meta.get("layer", ""),
                "domain": d.meta.get("domain", ""),
                "path": d.path.parent.relative_to(repo_root).as_posix(),
                "description": d.meta.get("description", ""),
                "keywords": as_list(d.meta.get("keywords")),
                "sub_skills": as_list(d.meta.get("sub_skills"))} for d in docs]
    # 孤儿检查：sub / cross-cutting 技能必须被某个上游技能登记
    registered: Set[str] = {str(s) for d in docs for s in as_list(d.meta.get("sub_skills"))}
    orphans = [e["name"] for e in entries if e["layer"] in {"sub", "cross-cutting"}
               and e["name"] not in registered]
    problems += [f"{o}: 孤儿技能，无任何上游路由指向它" for o in orphans]
    return entries, problems


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="skills 路由/追溯/预算校验")
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.root).resolve()
    skills_root = repo / ".qoder" / "skills"
    if not skills_root.is_dir():
        print(f"[skills] 目录不存在: {skills_root}", file=sys.stderr)
        return 2
    entries, problems = build(skills_root, repo)
    if args.json:
        print(json.dumps({"skills": len(entries), "problems": problems}, ensure_ascii=False))
    else:
        print(f"[skills] 技能 {len(entries)} 个，问题 {len(problems)} 项")
        for x in problems:
            print(f"  ✗ {x}")
        if not problems:
            print("  ✓ 路由可达、判据可追溯、预算受控")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())