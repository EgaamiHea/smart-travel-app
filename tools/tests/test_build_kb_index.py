"""build_kb_index 自测：必填校验 / 枚举 / 空话拦截 / 索引新鲜度。规则：R-KB-001"""

from tools import build_kb_index as bki


def test_valid_entry_passes(tmp_path, kb_entry):
    kb_entry(tmp_path)
    entries, problems = bki.build(tmp_path)
    assert problems == []
    assert len(entries) == 1
    assert entries[0]["id"] == "ORDER-2026-0001"
    assert entries[0]["feedback_count"] == 3


def test_missing_required_field(tmp_path, kb_entry):
    kb_entry(tmp_path, owner="")
    _, problems = bki.build(tmp_path)
    assert any("缺必填字段 owner" in p for p in problems)


def test_incident_requires_severity_and_due(tmp_path, kb_entry):
    kb_entry(tmp_path, severity="", due="")
    _, problems = bki.build(tmp_path)
    assert any("必须给出 severity" in p for p in problems)
    assert any("必须给出 due" in p for p in problems)


def test_invalid_enums(tmp_path, kb_entry):
    kb_entry(tmp_path, root_cause_class="unknown", status="done", type="bug")
    _, problems = bki.build(tmp_path)
    assert any("root_cause_class 非法" in p for p in problems)
    assert any("status 非法" in p for p in problems)
    assert any("type 非法" in p for p in problems)


def test_detection_gap_too_short(tmp_path, kb_entry):
    kb_entry(tmp_path, detection_gap="太短")
    _, problems = bki.build(tmp_path)
    assert any("detection_gap 过短" in p for p in problems)


def test_detection_gap_filler_rejected(tmp_path, kb_entry):
    kb_entry(tmp_path, detection_gap="暂无")
    _, problems = bki.build(tmp_path)
    assert any("占位空话" in p for p in problems)


def test_closed_without_feedback_rejected(tmp_path, kb_entry):
    kb_entry(tmp_path, feedback={"rules": [], "cases": [], "gates": []})
    _, problems = bki.build(tmp_path)
    assert any("不得凭空关闭" in p for p in problems)


def test_duplicate_id_rejected(tmp_path, kb_entry):
    kb_entry(tmp_path)
    kb_entry(tmp_path, subdir="patterns")
    _, problems = bki.build(tmp_path)
    assert any("重复" in p for p in problems)


def test_id_filename_mismatch(tmp_path, kb_entry):
    path = kb_entry(tmp_path)
    path.rename(path.with_name("ORDER-2026-9999.md"))
    _, problems = bki.build(tmp_path)
    assert any("与文件名" in p and "不一致" in p for p in problems)


def test_readme_and_index_excluded(tmp_path, kb_entry):
    kb_entry(tmp_path)
    (tmp_path / "README.md").write_text("# 说明（不是条目）\n", encoding="utf-8")
    (tmp_path / "index.md").write_text("# 旧索引\n", encoding="utf-8")
    entries, problems = bki.build(tmp_path)
    assert problems == [] and len(entries) == 1


def test_main_check_detects_stale_index(tmp_path, kb_entry, capsys):
    kb_entry(tmp_path)
    root = str(tmp_path)
    # 未生成过索引 → --check 必须报缺 index.json
    assert bki.main(["--root", root, "--check"]) == 1
    # 生成后 → --check 通过
    assert bki.main(["--root", root]) == 0
    assert bki.main(["--root", root, "--check"]) == 0
    # 源文件改了但没重新生成 → --check 报过期
    kb_entry(tmp_path, title="改过的标题")
    assert bki.main(["--root", root, "--check"]) == 1
    out = capsys.readouterr().out
    assert "已过期" in out


def test_main_missing_root_returns_2(tmp_path):
    assert bki.main(["--root", str(tmp_path / "absent")]) == 2