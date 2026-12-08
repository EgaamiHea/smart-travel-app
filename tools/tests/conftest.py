"""tools 自测共用夹具。"""

import pytest

#: 合规的 detection_gap 样本（≥40 字符、非空话），kb 自测共用
KB_GAP = "断言绑定易变结构标签，外部页面改版即整批误报，缺少稳定属性优先的设计约束与门禁拦截。"


@pytest.fixture
def skills_repo(tmp_path):
    (tmp_path / ".qoder" / "skills").mkdir(parents=True)
    (tmp_path / "tests").mkdir()
    return tmp_path


@pytest.fixture
def kb_entry():
    """构造知识条目 md（frontmatter 格式与 mdfront 解析口径一致），返回写入函数。"""

    def _write(kb_root, eid="ORDER-2026-0001", subdir="incidents/2026", **over):
        meta = dict(id=eid, type="incident", title="冒烟断言失效", domain="order-fulfilment",
                    severity="P2", occurred="2026-11-20", detected_by="pytest",
                    owner="order-qa", status="closed", due="2026-11-27",
                    root_cause_class="case-defect", detection_gap=KB_GAP,
                    feedback={"rules": ["R-CASE-004"], "cases": ["tests/test_smoke.py"],
                              "gates": ["gate.py"]})
        meta.update(over)
        lines = ["---"]
        for key, val in meta.items():
            if key == "feedback":
                lines.append("feedback:")
                for fk in ("rules", "cases", "gates"):
                    if fk in val:
                        lines.append(f"  {fk}: [{', '.join(val[fk])}]")
            else:
                lines.append(f"{key}: {val}")
        lines += ["---", "", "# 正文", "", "为什么测试没拦住：见 detection_gap。", ""]
        path = kb_root / subdir / f"{eid}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    return _write