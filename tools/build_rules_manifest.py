"""规则索引 → 人读清单：docs/generated/rules.md 由本工具生成，禁止手改。

存在的理由：`.qoder/rules/index.md` 是给机器读的表，评审人要读按域分组、带校验器
说明的清单。两者一旦漂移，评审就会基于过期规则做判断（R-DOC-003）。
本仓索引为 7 列：ID | 规则文件 | 适用范围 | 强制 | 校验器 | Owner | 最后复核。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

INDEX = ".qoder/rules/index.md"
OUT = "docs/generated/rules.md"
HEAD = ("<!-- 本文件由 `python -m tools.build_rules_manifest` 生成，禁止手工编辑。 -->\n"
        "\n# 规则清单（按域分组）\n\n"
        "> 数据源：`.qoder/rules/index.md`。改规则请改索引再重新生成本文件，直接改本文件会被 CI 打回。\n\n")
FORCED_MARK = {"是": "🔒 强制", "部分": "◐ 部分", "否": "○ 建议"}
ROW = re.compile(r"^\|\s*(R-[A-Z]+-\d{3})\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|")
DOMAIN_NAMES = {"ENG": "通用工程", "DOC": "通用工程", "CASE": "用例质量", "KB": "知识库",
                "HL": "硬约束", "ORD": "订单履约域"}


def registered(index: Path) -> Dict[str, dict]:
    """解析索引表 → {rule_id: {ref/scope/force/checker/owner/reviewed}}。"""
    rows: Dict[str, dict] = {}
    if not index.is_file():
        return rows
    for line in index.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line.strip())
        if m:
            rows[m.group(1)] = {
                "ref": m.group(2).strip(), "scope": m.group(3).strip(),
                "force": m.group(4).strip(), "checker": m.group(5).strip(),
                "owner": m.group(6).strip(), "reviewed": m.group(7).strip(),
            }
    return rows


def group_by_domain(rows: Dict[str, dict]) -> Dict[str, List[dict]]:
    groups: Dict[str, List[dict]] = {}
    for rid, row in rows.items():
        domain = rid.split("-")[1]
        key = DOMAIN_NAMES.get(domain, domain)
        groups.setdefault(key, []).append({"id": rid, **row})
    return {k: sorted(v, key=lambda x: x["id"]) for k, v in sorted(groups.items())}


def render(rows: Dict[str, dict]) -> str:
    groups = group_by_domain(rows)
    forced = sum(1 for r in rows.values() if r["force"] == "是")
    lines = [HEAD]
    lines.append(f"共 {len(rows)} 条规则，其中 {forced} 条由脚本强制阻断。\n")
    lines.append("| 域 | 条数 | 强制 |")
    lines.append("|---|---|---|")
    for name, items in groups.items():
        lines.append(f"| {name} | {len(items)} | {sum(1 for i in items if i['force'] == '是')} |")
    lines.append("")
    for name, items in groups.items():
        lines.append(f"## {name}\n")
        for i in items:
            lines.append(f"### {i['id']}　{i['ref']}\n")
            lines.append(f"- 适用范围：`{i['scope']}`")
            lines.append(f"- 强度：{FORCED_MARK.get(i['force'], i['force'])}")
            lines.append(f"- 校验器：{i['checker'] or '-'}")
            lines.append(f"- Owner：{i['owner']}　最后复核：{i['reviewed']}\n")
    return "\n".join(lines)


def check(repo_root: Path) -> Tuple[List[str], str]:
    index = repo_root / INDEX
    if not index.is_file():
        return [f"缺规则索引: {index}"], ""
    rows = registered(index)
    if not rows:
        return [f"规则索引无规则表: {index}"], ""
    return [], render(rows)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="规则清单生成/校验")
    ap.add_argument("--root", default=".")
    ap.add_argument("--check", action="store_true", help="CI：清单是否与索引一致")
    ap.add_argument("--stdout", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.root).resolve()
    problems, text = check(repo)
    if problems:
        print("\n".join(f"  ✗ {p}" for p in problems), file=sys.stderr)
        return 2
    if args.stdout:
        print(text)
        return 0
    out = repo / OUT
    if args.check:
        if not out.is_file():
            print(f"[rules-manifest] 缺少 {OUT}，请运行 make rules-manifest", file=sys.stderr)
            return 1
        if out.read_text(encoding="utf-8") != text:
            print(f"[rules-manifest] {OUT} 与 .qoder/rules/index.md 不一致，请重新生成", file=sys.stderr)
            return 1
        print(f"[rules-manifest] {OUT} 与索引一致")
        return 0
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(json.dumps({"written": OUT, "rules": len(registered(repo / INDEX))}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())