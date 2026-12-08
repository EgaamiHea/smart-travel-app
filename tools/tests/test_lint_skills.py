"""lint_skills 自测：真实仓库全绿 + 构造漂移场景逐条可拦。"""

from pathlib import Path

from tools import lint_skills

REPO_ROOT = Path(__file__).resolve().parents[2]

BODY = "\n".join(f"- 执行要点 {i}：按规范产出并自检。" for i in range(14))

FM_TMPL = """---
name: {name}
layer: {layer}
description: 测试技能。用于自测场景。
keywords: [自测]
budget: {{max_context_tokens: 4000, max_files: 3}}
{extra}---

# 正文

{body}
"""


def make_skill(root, name, layer="cross-cutting", extra="", body=BODY):
    d = root / ".qoder" / "skills" / name
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text(
        FM_TMPL.format(name=name, layer=layer, extra=extra, body=body), encoding="utf-8")
    return d


def problems(root):
    _, probs = lint_skills.build(root / ".qoder" / "skills", root)
    return probs


def test_real_repo_skills_clean():
    assert problems(REPO_ROOT) == []


def test_minimal_cross_cutting_registered_pass(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry", extra="sub_skills: [helper]\n")
    make_skill(skills_repo, "helper")
    assert problems(skills_repo) == []


def test_missing_frontmatter_blocked(skills_repo):
    d = skills_repo / ".qoder" / "skills" / "bare"
    d.mkdir()
    (d / "SKILL.md").write_text("# 无 frontmatter\n", encoding="utf-8")
    assert any("缺 frontmatter" in p for p in problems(skills_repo))


def test_name_dir_mismatch_blocked(skills_repo):
    d = make_skill(skills_repo, "dir-name")
    text = (d / "SKILL.md").read_text(encoding="utf-8").replace("name: dir-name", "name: other")
    (d / "SKILL.md").write_text(text, encoding="utf-8")
    assert any("与目录名" in p for p in problems(skills_repo))


def test_domain_entry_requires_suite(skills_repo):
    make_skill(skills_repo, "dom", layer="domain-entry", extra="domain: d\n")
    assert any("绑定 suite" in p for p in problems(skills_repo))


def test_domain_entry_suite_resolves(skills_repo):
    make_skill(skills_repo, "dom", layer="domain-entry", extra="domain: d\nsuite: tests\n")
    assert problems(skills_repo) == []


def test_sub_requires_inherits(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry", extra="sub_skills: [leaf]\n")
    make_skill(skills_repo, "leaf", layer="sub")
    assert any("inherits" in p for p in problems(skills_repo))


def test_dangling_sub_skill_blocked(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry", extra="sub_skills: [ghost]\n")
    assert any("指向不存在的技能 ghost" in p for p in problems(skills_repo))


def test_orphan_cross_cutting_blocked(skills_repo):
    make_skill(skills_repo, "lonely")
    assert any("孤儿技能" in p for p in problems(skills_repo))


def test_budget_required_and_capped(skills_repo):
    d = make_skill(skills_repo, "entry-x", layer="entry")
    text = (d / "SKILL.md").read_text(encoding="utf-8")
    (d / "SKILL.md").write_text(
        text.replace("budget: {max_context_tokens: 4000, max_files: 3}",
                     "budget: {max_context_tokens: 99999}"), encoding="utf-8")
    assert any("> 40000" in p for p in problems(skills_repo))


def test_body_too_long_blocked(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry", body="\n".join(f"line {i}" for i in range(160)))
    assert any("> 150" in p for p in problems(skills_repo))


def test_broken_link_blocked(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry", body=BODY + "\n[失效](references/ghost.md)")
    assert any("文内链接失效" in p for p in problems(skills_repo))


def test_main_exit_codes(skills_repo, capsys):
    assert lint_skills.main(["--root", str(skills_repo)]) == 0  # 空技能目录=0 问题
    make_skill(skills_repo, "lonely")
    assert lint_skills.main(["--root", str(skills_repo)]) == 1
    assert "孤儿技能" in capsys.readouterr().out