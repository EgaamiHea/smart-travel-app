"""check_rules_sync 自测：真实仓库一致性 + 构造漂移场景。"""

from pathlib import Path

import pytest

from tools import check_rules_sync as sync

REPO_ROOT = Path(__file__).resolve().parents[2]

INDEX_TMPL = """# 规则索引

| 编号 | 规则文件 | 校验器 |
|---|---|---|
| {rid} | {ref} | qa_hooks.{hook} |
"""


@pytest.fixture
def mini_repo(tmp_path):
    """最小仓库骨架：rules/index.md + 一个钩子文件，内容由测试自行填充。"""
    rules = tmp_path / ".qoder" / "rules"
    rules.mkdir(parents=True)
    hooks = tmp_path / ".qoder" / "hooks" / "src" / "qa_hooks"
    hooks.mkdir(parents=True)
    return tmp_path


def write_index(root, rid="R-CASE-001", ref="common/case-quality.md", hook="case_meta"):
    (root / ".qoder" / "rules" / "index.md").write_text(
        INDEX_TMPL.format(rid=rid, ref=ref, hook=hook), encoding="utf-8")


def write_rule_file(root, rel="common/case-quality.md"):
    p = root / ".qoder" / "rules" / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("# 规则正文\n", encoding="utf-8")


def write_hook(root, content):
    (root / ".qoder" / "hooks" / "src" / "qa_hooks" / "h.py").write_text(
        content, encoding="utf-8")


def test_real_repo_in_sync():
    """本仓 index ↔ 钩子 ↔ 规则文件必须一致（doctor 同源判定）。"""
    problems = sync.check(REPO_ROOT)
    assert problems == [], problems


def test_mini_repo_pass(mini_repo):
    write_index(mini_repo)
    write_rule_file(mini_repo)
    write_hook(mini_repo, 'RULE = "R-CASE-001"\n')
    assert sync.check(mini_repo) == []


def test_missing_index_blocked(mini_repo):
    problems = sync.check(mini_repo)
    assert problems and "index.md" in problems[0], problems


def test_unregistered_hook_rule_blocked(mini_repo):
    write_index(mini_repo)
    write_rule_file(mini_repo)
    write_hook(mini_repo, 'RULE = "R-HL-999"\n')
    problems = sync.check(mini_repo)
    assert any("R-HL-999" in p and "登记" in p for p in problems), problems


def test_unreachable_rule_file_blocked(mini_repo):
    write_index(mini_repo, ref="common/ghost.md")
    write_hook(mini_repo, 'RULE = "R-CASE-001"\n')
    problems = sync.check(mini_repo)
    assert any("不可达" in p and "ghost.md" in p for p in problems), problems


def test_ref_with_anchor_and_note_resolved(mini_repo):
    write_index(mini_repo, ref="common/case-quality.md#断言（示意）")
    write_rule_file(mini_repo)
    write_hook(mini_repo, 'RULE = "R-CASE-001"\n')
    assert sync.check(mini_repo) == []


def test_main_exit_codes(mini_repo, capsys):
    assert sync.main(["--root", str(mini_repo)]) == 1
    assert "DRIFT" in capsys.readouterr().err
    write_index(mini_repo)
    write_rule_file(mini_repo)
    write_hook(mini_repo, 'RULE = "R-CASE-001"\n')
    assert sync.main(["--root", str(mini_repo)]) == 0
    assert "OK" in capsys.readouterr().out