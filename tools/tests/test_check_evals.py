"""check_evals 自测：真实仓库全绿 + 判据漂移场景逐条可拦。"""

import json
from pathlib import Path

import pytest

from tools import check_evals

REPO_ROOT = Path(__file__).resolve().parents[2]

EVAL_TMPL = """---
id: {eid}
agent: {agent}
title: 黄金任务
verify: {verify}
owner: qa
expect:
  rules: [R-CASE-001]
  skills: [demo-skill]
  exists: [tests]
{extra}prompt: |
  这是一条冻结的真实任务提示词，长度必须超过四十个字符才能复现真实场景，
  所以这里写满两行以确保通过最小长度校验。
---

# 判据
"""


@pytest.fixture
def evals_repo(tmp_path):
    (tmp_path / ".qoder" / "evals").mkdir(parents=True)
    (tmp_path / ".qoder" / "agents").mkdir(parents=True)
    (tmp_path / ".qoder" / "rules").mkdir(parents=True)
    (tmp_path / ".qoder" / "skills").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    (tmp_path / ".qoder" / "rules" / "index.md").write_text(
        "| R-CASE-001 | common/case-quality.md |\n", encoding="utf-8")
    (tmp_path / ".qoder" / "skills" / "index.json").write_text(
        json.dumps({"skills": [{"name": "demo-skill"}]}), encoding="utf-8")
    (tmp_path / ".qoder" / "agents" / "demo-agent.md").write_text(
        "---\nname: demo-agent\n---\n角色正文\n", encoding="utf-8")
    return tmp_path


def make_eval(root, eid="EVAL-D-001", agent="demo-agent", verify="hooks", extra=""):
    d = root / ".qoder" / "evals" / agent
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{eid}.md").write_text(
        EVAL_TMPL.format(eid=eid, agent=agent, verify=verify, extra=extra), encoding="utf-8")


def test_real_repo_evals_clean():
    rows, problems = check_evals.check(REPO_ROOT)
    assert problems == [], problems
    assert len(rows) >= 5


def test_minimal_eval_pass(evals_repo):
    make_eval(evals_repo)
    _, problems = check_evals.check(evals_repo)
    assert problems == []


def test_agent_without_eval_blocked(evals_repo):
    _, problems = check_evals.check(evals_repo)
    assert any("没有任何 eval" in p for p in problems), problems


def test_ghost_agent_blocked(evals_repo):
    make_eval(evals_repo, eid="EVAL-G-001", agent="ghost")
    _, problems = check_evals.check(evals_repo)
    assert any("无定义文件" in p for p in problems), problems


def test_id_filename_mismatch_blocked(evals_repo):
    make_eval(evals_repo, eid="EVAL-D-001")
    p = evals_repo / ".qoder" / "evals" / "demo-agent" / "EVAL-D-001.md"
    p.write_text(p.read_text(encoding="utf-8").replace("id: EVAL-D-001", "id: EVAL-D-002"),
                 encoding="utf-8")
    _, problems = check_evals.check(evals_repo)
    assert any("与文件名" in p for p in problems), problems


def test_unregistered_rule_blocked(evals_repo):
    make_eval(evals_repo)
    p = evals_repo / ".qoder" / "evals" / "demo-agent" / "EVAL-D-001.md"
    p.write_text(p.read_text(encoding="utf-8").replace("R-CASE-001", "R-XXX-999"),
                 encoding="utf-8")
    _, problems = check_evals.check(evals_repo)
    assert any("未登记规则" in p for p in problems), problems


def test_pytest_requires_existing_target(evals_repo):
    make_eval(evals_repo, verify="pytest")
    _, problems = check_evals.check(evals_repo)
    assert any("必须给出 target" in p for p in problems), problems
    make_eval(evals_repo, verify="pytest", extra="  target: [ghost/dir]\n")
    _, problems = check_evals.check(evals_repo)
    assert any("target 不存在" in p for p in problems), problems


def test_placeholder_prompt_blocked(evals_repo):
    make_eval(evals_repo)
    p = evals_repo / ".qoder" / "evals" / "demo-agent" / "EVAL-D-001.md"
    p.write_text(p.read_text(encoding="utf-8").replace("冻结的真实任务提示词", "待补充"),
                 encoding="utf-8")
    _, problems = check_evals.check(evals_repo)
    assert any("占位词" in p for p in problems), problems


def test_main_exit_codes(evals_repo, capsys):
    assert check_evals.main(["--root", str(evals_repo)]) == 1
    make_eval(evals_repo)
    assert check_evals.main(["--root", str(evals_repo)]) == 0
    assert "指着实物" in capsys.readouterr().out