"""docs_lint 自测：frontmatter / 占位阻断 / 链接 / 表格 / 生成物豁免。规则：R-DOC-001~003"""

from tools import docs_lint

FM = {"title": "测试文档", "owner": "qa", "status": "active",
      "last_reviewed": "2026-12-01", "scope": "自测"}


def write_doc(root, rel="docs/x.md", fm=None, body=None):
    meta = dict(FM if fm is None else fm)
    if body is None:
        body = "# 测试文档\n\n" + "\n".join(f"正文第 {i} 行，足够长。" for i in range(35)) + "\n"
    lines = ["---"] + [f"{k}: {v}" for k, v in meta.items()] + ["---", "", body]
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def test_valid_active_doc_passes(tmp_path):
    p = write_doc(tmp_path)
    assert docs_lint.check_doc(p, tmp_path) == []


def test_missing_frontmatter_blocked(tmp_path):
    p = tmp_path / "docs" / "x.md"
    p.parent.mkdir(parents=True)
    p.write_text("# 无 frontmatter\n\n正文\n", encoding="utf-8")
    problems = docs_lint.check_doc(p, tmp_path)
    assert any("缺 frontmatter" in x and "R-DOC-001" in x for x in problems)


def test_missing_required_field(tmp_path):
    fm = dict(FM)
    del fm["scope"]
    p = write_doc(tmp_path, fm=fm)
    assert any("缺 frontmatter 字段 scope" in x for x in docs_lint.check_doc(p, tmp_path))


def test_invalid_status(tmp_path):
    p = write_doc(tmp_path, fm=dict(FM, status="published"))
    assert any("status 非法" in x for x in docs_lint.check_doc(p, tmp_path))


def test_active_placeholder_blocked_draft_ok(tmp_path):
    short = "# 占位\n\n只有几行。\n"
    p = write_doc(tmp_path, body=short)
    assert any("R-DOC-002" in x for x in docs_lint.check_doc(p, tmp_path))
    p2 = write_doc(tmp_path, rel="docs/y.md", fm=dict(FM, status="draft"), body=short)
    assert docs_lint.check_doc(p2, tmp_path) == []


def test_broken_relative_link(tmp_path):
    p = write_doc(tmp_path, body="# 文档\n\n见 [失效](./not-exist.md)。\n" + " filler\n" * 35)
    assert any("链接失效" in x and "R-DOC-003" in x for x in docs_lint.check_doc(p, tmp_path))


def test_unclosed_fence(tmp_path):
    p = write_doc(tmp_path, body="# 文档\n\n```python\nprint(1)\n" + " filler\n" * 35)
    assert any("围栏未闭合" in x for x in docs_lint.check_doc(p, tmp_path))


def test_table_without_separator(tmp_path):
    body = "# 文档\n\n| A | B |\n| 1 | 2 |\n" + " filler\n" * 35
    p = write_doc(tmp_path, body=body)
    assert any("表格缺分隔行" in x for x in docs_lint.check_doc(p, tmp_path))


def test_generated_mark_exempt(tmp_path):
    p = write_doc(tmp_path, rel="docs/generated/rules.md", fm={},
                  body="<!-- 禁止手工编辑 -->\n# 生成物\n")
    assert docs_lint.check_doc(p, tmp_path) == []


def test_stale_review_blocked_with_today(tmp_path):
    p = write_doc(tmp_path, fm=dict(FM, last_reviewed="2025-01-01"))
    problems = docs_lint.check_doc(p, tmp_path, today="2026-12-01")
    assert any("未复核" in x for x in problems)
    assert docs_lint.check_doc(p, tmp_path) == []   # 不传 today 不做过期检查


def test_main_exit_codes(tmp_path):
    write_doc(tmp_path)
    assert docs_lint.main(["--root", str(tmp_path)]) == 0
    write_doc(tmp_path, rel="docs/bad.md", fm={})
    assert docs_lint.main(["--root", str(tmp_path)]) == 1