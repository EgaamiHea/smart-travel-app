"""mdfront 解析器自测：本项目用到的 YAML 子集必须逐条可解析。"""

from tools.mdfront import as_list, load, parse_frontmatter, split_frontmatter


def test_split_no_frontmatter():
    fm, body = split_frontmatter("# 标题\n正文")
    assert fm == "" and body.startswith("# 标题")


def test_scalar_and_quotes():
    meta = parse_frontmatter('name: demo\nlayer: "sub"\nnum: 3')
    assert meta == {"name": "demo", "layer": "sub", "num": "3"}


def test_inline_list_and_map():
    meta = parse_frontmatter("keywords: [a, b, c]\nbudget: {max_context_tokens: 8000, max_files: 5}")
    assert meta["keywords"] == ["a", "b", "c"]
    assert meta["budget"] == {"max_context_tokens": "8000", "max_files": "5"}


def test_flow_continuation_not_silently_truncated():
    meta = parse_frontmatter("exists: [a.py,\n  b.py,\n  c.py]")
    assert meta["exists"] == ["a.py", "b.py", "c.py"]


def test_block_items_and_nested_map():
    meta = parse_frontmatter("skills:\n  - one\n  - two\nexpect:\n  rules: [R-X-001]\n  target: [tests]")
    assert meta["skills"] == ["one", "two"]
    assert meta["expect"] == {"rules": ["R-X-001"], "target": ["tests"]}


def test_folded_scalar_prompt():
    meta = parse_frontmatter("prompt: |\n  第一行\n  第二行")
    assert meta["prompt"] == "第一行\n第二行"


def test_as_list_normalizes():
    assert as_list(None) == [] and as_list("") == []
    assert as_list("x") == ["x"] and as_list(["x"]) == ["x"]


def test_load_missing_file(tmp_path):
    doc = load(tmp_path / "ghost.md")
    assert not doc.exists and doc.meta == {}


def test_load_roundtrip(tmp_path):
    p = tmp_path / "SKILL.md"
    p.write_text("---\nname: demo\n---\n\n# 正文\n", encoding="utf-8")
    doc = load(p)
    assert doc.meta["name"] == "demo" and doc.body_lines() == ["# 正文"]