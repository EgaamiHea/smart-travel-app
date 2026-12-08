"""check_kb_sync 自测：反哺项必须真实存在 + 规则↔故障双向追溯 + 超期判定。规则：R-KB-002"""

from pathlib import Path

from tools import check_kb_sync as kbs

REPO_ROOT = Path(__file__).resolve().parents[2]
TODAY = "2026-12-01"


def make_repo(tmp_path, kb_entry, **over):
    """最小闭环仓库：知识条目声称的规则/用例/门禁全部实物落地。"""
    kb_entry(tmp_path / "knowledge", **over)
    rules = tmp_path / ".qoder" / "rules"
    (rules / "common").mkdir(parents=True)
    (rules / "index.md").write_text(
        "# 规则索引\n\n| 编号 | 规则文件 |\n|---|---|\n| R-CASE-004 | common/case-quality.md |\n",
        encoding="utf-8")
    (rules / "common" / "case-quality.md").write_text(
        "# 稳定断言\n\nR-CASE-004：禁 h1~h6 结构选择器。\n来源故障：ORDER-2026-0001。\n",
        encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_smoke.py").write_text("# 反哺用例\n", encoding="utf-8")
    (tmp_path / "gate.py").write_text("# 反哺门禁\n", encoding="utf-8")
    return tmp_path


def test_real_repo_seed_closed_loop():
    # 真实仓库的种子故障必须全链路闭环（复盘→规则→用例→门禁）
    assert kbs.check(REPO_ROOT, TODAY) == []


def test_closed_loop_ok(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry)
    assert kbs.check(repo, TODAY) == []


def test_unregistered_rule_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry, feedback={"rules": ["R-CASE-999"]})
    problems = kbs.check(repo, TODAY)
    assert any("R-CASE-999" in p and "未在" in p for p in problems)


def test_rule_without_backref_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry)
    # 规则已登记，但正文不回指故障号 → 历史不可追溯
    (repo / ".qoder" / "rules" / "common" / "case-quality.md").write_text(
        "# 稳定断言\n\nR-CASE-004：禁 h1~h6 结构选择器。\n", encoding="utf-8")
    problems = kbs.check(repo, TODAY)
    assert any("未回指本故障" in p for p in problems)


def test_backref_outside_window_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry)
    # 故障号与规则号相隔超过 WINDOW 行 → 等于没建立关联
    far = "# 稳定断言\n\nR-CASE-004：禁结构选择器。\n" + "\n" * 30 + "ORDER-2026-0001\n"
    (repo / ".qoder" / "rules" / "common" / "case-quality.md").write_text(far, encoding="utf-8")
    problems = kbs.check(repo, TODAY)
    assert any("未回指本故障" in p for p in problems)


def test_missing_case_file_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry)
    (repo / "tests" / "test_smoke.py").unlink()
    problems = kbs.check(repo, TODAY)
    assert any("反哺用例不存在" in p for p in problems)


def test_missing_gate_file_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry)
    (repo / "gate.py").unlink()
    problems = kbs.check(repo, TODAY)
    assert any("反哺门禁不存在" in p for p in problems)


def test_grace_overdue_without_feedback(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry, status="action", occurred="2026-11-01",
                     feedback={"rules": [], "cases": [], "gates": []})
    problems = kbs.check(repo, TODAY)
    assert any("仍无任何反哺项落地" in p for p in problems)


def test_occurred_in_future_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry, status="action", occurred="2026-12-10",
                     feedback={"rules": [], "cases": [], "gates": []})
    problems = kbs.check(repo, TODAY)
    assert any("晚于今天" in p for p in problems)


def test_open_overdue_must_transition(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry, status="open", occurred="2026-11-01", due="2026-11-08")
    problems = kbs.check(repo, TODAY)
    assert any("status=open 已超期" in p for p in problems)


def test_closed_zero_feedback_rejected(tmp_path, kb_entry):
    repo = make_repo(tmp_path, kb_entry, feedback={"rules": [], "cases": [], "gates": []})
    problems = kbs.check(repo, TODAY)
    assert any("不得凭空关闭" in p for p in problems)


def test_missing_knowledge_dir(tmp_path):
    problems = kbs.check(tmp_path, TODAY)
    assert any("不存在" in p for p in problems)