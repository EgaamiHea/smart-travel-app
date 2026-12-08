"""build_rules_manifest 自测：7 列索引解析 / 分组渲染 / 新鲜度。规则：R-DOC-003"""

from pathlib import Path

from tools import build_rules_manifest as brm

REPO_ROOT = Path(__file__).resolve().parents[2]

INDEX = """# 规则索引

| ID | 规则文件 | 适用范围 | 强制 | 校验器 | Owner | 最后复核 |
|---|---|---|---|---|---|---|
| R-ENG-001 | common/engineering.md#依赖 | 全仓 | 是 | `qa_hooks/deps_guard.py` | platform | 2026-12-01 |
| R-HL-002 | hard-limits.md | tests/** | 是 | `qa_hooks/hard_limits.py` | platform | 2026-12-01 |
| R-ORD-001 | order-fulfilment/cases.md | 订单域 | 部分 | 人工评审 | order-qa | 2026-12-01 |
"""


def make_index(root, text=INDEX):
    p = root / ".qoder" / "rules" / "index.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def test_registered_parses_seven_columns(tmp_path):
    rows = brm.registered(make_index(tmp_path))
    assert set(rows) == {"R-ENG-001", "R-HL-002", "R-ORD-001"}
    assert rows["R-ENG-001"]["force"] == "是"
    assert rows["R-ORD-001"]["owner"] == "order-qa"
    assert rows["R-HL-002"]["scope"] == "tests/**"


def test_render_groups_and_counts(tmp_path):
    text = brm.render(brm.registered(make_index(tmp_path)))
    assert "禁止手工编辑" in text
    assert "共 3 条规则，其中 2 条由脚本强制阻断" in text
    assert "## 通用工程" in text and "## 硬约束" in text and "## 订单履约域" in text
    assert "### R-HL-002" in text


def test_main_write_and_check(tmp_path):
    make_index(tmp_path)
    assert brm.main(["--root", str(tmp_path)]) == 0
    out = tmp_path / "docs" / "generated" / "rules.md"
    assert out.is_file()
    assert brm.main(["--root", str(tmp_path), "--check"]) == 0
    out.write_text(out.read_text(encoding="utf-8") + "\n手改一行\n", encoding="utf-8")
    assert brm.main(["--root", str(tmp_path), "--check"]) == 1


def test_missing_index_returns_2(tmp_path):
    assert brm.main(["--root", str(tmp_path)]) == 2


def test_real_repo_manifest_fresh():
    problems, text = brm.check(REPO_ROOT)
    assert problems == []
    on_disk = (REPO_ROOT / "docs" / "generated" / "rules.md").read_text(encoding="utf-8")
    assert on_disk == text