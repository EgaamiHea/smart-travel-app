"""build_skill_index 自测：生成/新鲜度校验/路由表渲染。"""

import json
from pathlib import Path

from tools import build_skill_index as bsi
from tools.tests.test_lint_skills import make_skill

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_real_repo_index_fresh():
    assert bsi.main(["--root", str(REPO_ROOT), "--check"]) == 0


def test_build_structure(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry", extra="sub_skills: [helper]\n")
    make_skill(skills_repo, "helper")
    index = bsi.build(skills_repo)
    assert index["schema"] == "skills-index/v1"
    assert index["entry"] == "entry-x"
    assert index["routing"] == {"entry-x": ["helper"]}
    assert {s["name"] for s in index["skills"]} == {"entry-x", "helper"}


def test_generate_then_check_pass(skills_repo):
    make_skill(skills_repo, "entry-x", layer="entry")
    assert bsi.main(["--root", str(skills_repo)]) == 0
    assert bsi.main(["--root", str(skills_repo), "--check"]) == 0
    payload = json.loads((skills_repo / bsi.OUT).read_text(encoding="utf-8"))
    assert payload["entry"] == "entry-x"


def test_check_missing_index_blocked(skills_repo, capsys):
    make_skill(skills_repo, "entry-x", layer="entry")
    assert bsi.main(["--root", str(skills_repo), "--check"]) == 1
    assert "缺少" in capsys.readouterr().err


def test_check_stale_index_blocked(skills_repo, capsys):
    make_skill(skills_repo, "entry-x", layer="entry")
    bsi.main(["--root", str(skills_repo)])
    make_skill(skills_repo, "newcomer", layer="entry")
    assert bsi.main(["--root", str(skills_repo), "--check"]) == 1
    assert "过期" in capsys.readouterr().err


def test_print_table(skills_repo, capsys):
    make_skill(skills_repo, "entry-x", layer="entry")
    assert bsi.main(["--root", str(skills_repo), "--print-table"]) == 0
    out = capsys.readouterr().out
    assert "| 技能 | 层 |" in out and "entry-x" in out