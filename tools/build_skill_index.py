"""生成 .qoder/skills/index.json：给 Agent/CI 一份可机读的路由表。规则：R-ENG-015"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from mdfront import as_list, load  # noqa: E402

SCHEMA = "skills-index/v1"
OUT = ".qoder/skills/index.json"


def build(repo_root: Path) -> dict:
    skills_root = repo_root / ".qoder" / "skills"
    docs = [load(p) for p in sorted(skills_root.rglob("SKILL.md"))]
    entries = []
    for d in docs:
        m = d.meta
        entries.append({
            "name": m.get("name", d.path.parent.name),
            "layer": m.get("layer", ""),
            "domain": m.get("domain", ""),
            "suite": m.get("suite", ""),
            "path": d.path.parent.relative_to(repo_root).as_posix(),
            "description": m.get("description", ""),
            "keywords": as_list(m.get("keywords")),
            "sub_skills": as_list(m.get("sub_skills")),
            "planned": as_list(m.get("planned")),
            "rules": as_list(m.get("rules")),
            "mcp_tools": as_list(m.get("mcp_tools")),
            "budget": m.get("budget") or {},
        })
    router = next((e for e in entries if e["layer"] == "entry"), None)
    return {
        "schema": SCHEMA,
        "entry": router["name"] if router else "",
        "domains": sorted({e["domain"] for e in entries if e["domain"]}),
        "routing": {e["name"]: e["sub_skills"] for e in entries if e["sub_skills"]},
        "skills": sorted(entries, key=lambda x: (x["layer"], x["name"])),
    }


def route_table(index: dict) -> str:
    """渲染一段可直接贴进 domain-router 的路由表（人读，不参与 --check 判定）。"""
    lines = ["| 技能 | 层 | 域 | 关键词 | 子技能 |", "|---|---|---|---|---|"]
    for e in index["skills"]:
        lines.append(f"| `{e['name']}` | {e['layer']} | {e['domain'] or '-'} "
                     f"| {'、'.join(e['keywords'][:4]) or '-'} | {'、'.join(e['sub_skills']) or '-'} |")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="skills 索引生成/新鲜度校验")
    ap.add_argument("--root", default=".")
    ap.add_argument("--check", action="store_true", help="CI：索引是否与源文件一致")
    ap.add_argument("--print-table", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.root).resolve()
    index = build(repo)

    if args.print_table:
        print(route_table(index))
        return 0

    out = repo / OUT
    payload = json.dumps(index, ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if not out.is_file():
            print(f"[skills] 缺少 {OUT}，请运行 python -m tools.build_skill_index", file=sys.stderr)
            return 1
        if out.read_text(encoding="utf-8") != payload:
            print(f"[skills] {OUT} 已过期，请重新生成", file=sys.stderr)
            return 1
        print(f"[skills] {OUT} 与源文件一致（{len(index['skills'])} 个技能）")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(payload, encoding="utf-8")
    print(f"[skills] 生成 {OUT}：{len(index['skills'])} 个技能，域 {index['domains']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())