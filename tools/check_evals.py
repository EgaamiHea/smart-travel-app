"""校验 .qoder/evals/：Agent 回归集必须「跑得动、判据是真的」。规则：R-ENG-014

eval 是这套体系里最容易烂掉的部分：提示词一改，判据就失效，但没人会发现，
因为 CI 只会报告"通过"。所以这里硬性要求：
  · 每条 eval 的判据指向真实存在的规则号/技能/文件；
  · 每个 .qoder/agents/ 下的 agent 至少有一条 eval（本仓适配：无 CI matrix，
    以 agent 目录为准双向核对）；
  · 写了 eval 却没有对应 agent 文件，等于给不存在的角色出题。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
HOOKS_SRC = Path(__file__).resolve().parents[1] / ".qoder" / "hooks" / "src"
if str(HOOKS_SRC) not in sys.path:
    sys.path.insert(0, str(HOOKS_SRC))

from mdfront import as_list, load  # noqa: E402
from qa_hooks.rules_manifest import known_rule_ids  # noqa: E402

EVAL_DIR = ".qoder/evals"
REQUIRED = ("id", "agent", "title", "prompt", "verify", "expect", "owner")
VERIFIERS = {"hooks", "covered", "pytest", "kb-sync"}
PLACEHOLDER = ("待补充", "暂无", "TBD", "todo", "<占位>")
PROMPT_MIN = 40


def eval_files(root: Path) -> List[Path]:
    base = root / EVAL_DIR
    return sorted(p for p in base.rglob("*.md") if p.name != "README.md") if base.is_dir() else []


def agent_names(root: Path) -> Set[str]:
    base = root / ".qoder" / "agents"
    return {p.stem for p in base.glob("*.md")} if base.is_dir() else set()


def _expect_of(meta: dict) -> dict:
    exp = meta.get("expect")
    return exp if isinstance(exp, dict) else {}


def lint(doc: Path, repo_root: Path, ids: Dict[str, str], skills: Set[str], rules: Set[str]) -> List[str]:
    rel = doc.relative_to(repo_root).as_posix()
    if not doc.is_file():
        return [f"{rel}: 文件不存在"]
    meta = load(doc).meta
    if not meta:
        return [f"{rel}: 缺 frontmatter，eval 不是散文，必须是可执行判据（R-ENG-014）"]
    problems = [f"{rel}: 缺 eval 字段 {k}" for k in REQUIRED if not meta.get(k)]
    if problems:
        return problems

    eid = str(meta["id"])
    if eid in ids:
        problems.append(f"{rel}: eval id {eid} 与 {ids[eid]} 重复")
    else:
        ids[eid] = rel
    if eid != doc.stem:
        problems.append(f"{rel}: id={eid} 与文件名 {doc.stem} 不一致，检索与报错都会对不上")

    agent = str(meta["agent"])
    if not (repo_root / ".qoder" / "agents" / f"{agent}.md").is_file():
        problems.append(f"{eid}: agent {agent} 无定义文件 .qoder/agents/{agent}.md")

    verify = str(meta["verify"])
    if verify not in VERIFIERS:
        problems.append(f"{eid}: verify={verify} 非法，可选 {sorted(VERIFIERS)}")

    prompt = str(meta["prompt"]).strip()
    if len(prompt) < PROMPT_MIN:
        problems.append(f"{eid}: prompt 仅 {len(prompt)} 字符 < {PROMPT_MIN}，"
                        f"太短的提示词无法复现真实任务")
    if any(p in prompt for p in PLACEHOLDER):
        problems.append(f"{eid}: prompt 含占位词，冻结的提示词必须是当时真实使用的那一句")

    exp = _expect_of(meta)
    if not exp:
        problems.append(f"{eid}: expect 为空 —— 没有判据的 eval 只会恒过")
    for key in ("rules", "skills", "exists"):
        for token in as_list(exp.get(key)):
            token = str(token)
            if key == "rules" and token not in rules:
                problems.append(f"{eid}: expect.rules 引用未登记规则 {token}")
            elif key == "skills" and token not in skills:
                problems.append(f"{eid}: expect.skills 引用不存在的技能 {token}"
                                f"（技能被删后 eval 仍在'通过'）")
            elif key == "exists" and not (repo_root / token).exists():
                problems.append(f"{eid}: expect.exists 路径不存在 {token}")
    if verify == "pytest" and not as_list(exp.get("target")):
        problems.append(f"{eid}: verify=pytest 必须给出 target（跑哪个目录/文件）")
    for target in as_list(exp.get("target")):
        if not (repo_root / str(target)).exists():
            problems.append(f"{eid}: expect.target 不存在 {target}，pytest 会空跑并报告成功")
    return problems


def check(repo_root: Path) -> Tuple[List[dict], List[str]]:
    base = repo_root / EVAL_DIR
    if not base.is_dir():
        return [], [f"缺 eval 目录: {base}"]
    rules = set(known_rule_ids(repo_root / ".qoder" / "rules" / "index.md"))
    skill_index = repo_root / ".qoder" / "skills" / "index.json"
    if skill_index.is_file():
        skills = {s["name"] for s in json.loads(skill_index.read_text(encoding="utf-8"))["skills"]}
    else:
        skills = set()
    ids: Dict[str, str] = {}
    files = eval_files(repo_root)
    rows = []
    problems = []
    for f in files:
        meta = load(f).meta
        rows.append({"id": str(meta.get("id", "")), "agent": str(meta.get("agent", "")),
                     "verify": str(meta.get("verify", "")),
                     "file": f.relative_to(repo_root).as_posix()})
        problems += lint(f, repo_root, ids, skills, rules)

    covered_agents = {r["agent"] for r in rows if r["agent"]}
    for a in sorted(agent_names(repo_root) - covered_agents):
        problems.append(f"agent {a} 没有任何 eval → 该角色回归集为空，改坏了没人知道")
    return rows, problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="evals 判据可执行性校验")
    ap.add_argument("--root", default=".")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(args.root).resolve()
    rows, problems = check(repo)
    if args.json:
        print(json.dumps({"evals": len(rows), "problems": problems}, ensure_ascii=False, indent=2))
    else:
        print(f"[evals] 冻结用例 {len(rows)} 条，问题 {len(problems)} 项")
        for x in problems:
            print(f"  ✗ {x}")
        if not problems:
            print("  ✓ 每条 eval 的判据都能在仓库里指着实物")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())