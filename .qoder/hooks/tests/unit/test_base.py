"""base.py 统一契约单测：聚合、归一化、路径处理。"""

import pytest

from qa_hooks.base import (HookResult, aggregate, get_content, get_path,
                           is_pre_write, normalize_event, rel_path)


class TestHookResult:
    def test_默认放行(self):
        assert HookResult().decision == "allow"

    def test_输出契约稳定(self):
        payload = HookResult(decision="deny", rule_id="R-X-001",
                             reason="r", hint="h").to_payload()
        assert set(payload) == {"decision", "ruleId", "reason", "hint"}

    def test_空字段不输出(self):
        assert set(HookResult().to_payload()) == {"decision", "ruleId"}

    def test_非法decision按最严重处理(self):
        assert HookResult(decision="bogus").severity == 99


class TestAggregate:
    def test_全放行返回allow(self):
        assert aggregate([HookResult(), HookResult()]).decision == "allow"

    def test_deny压过ask(self):
        res = aggregate([HookResult(decision="ask", rule_id="R-A-001", reason="a"),
                         HookResult(decision="deny", rule_id="R-B-001", reason="b")])
        assert res.decision == "deny"
        assert "R-A-001" in res.metadata["hits"]
        assert "R-B-001" in res.metadata["hits"]

    def test_空列表放行(self):
        assert aggregate([]).decision == "allow"

    def test_单命中直接返回(self):
        one = HookResult(decision="ask", rule_id="R-A-001", reason="a")
        assert aggregate([HookResult(), one]) is one


class TestNormalize:
    def test_宿主风格事件归一(self):
        p = normalize_event({"hook_event_name": "PreToolUse", "tool_name": "Write",
                             "tool_input": {"file_path": "a.py"}})
        assert p["event"] == "pre_tool_use"

    def test_post事件归一(self):
        assert normalize_event({"hook_event_name": "PostToolUse"})["event"] == "post_tool_use"

    def test_非法tool_input归一为空dict(self):
        assert normalize_event({"event": "pre_tool_use", "tool_input": "bad"})["tool_input"] == {}

    def test_未知事件保留原值(self):
        assert normalize_event({"event": "weird"})["event"] == "weird"


class TestRelPath:
    @pytest.mark.parametrize("raw,expected", [
        ("/Users/x/smart-travel-app/tests/test_a.py", "tests/test_a.py"),
        ("C:\\workspace\\smart-travel-app\\.qoder\\rules\\index.md", ".qoder/rules/index.md"),
        ("./tests/test_a.py", "tests/test_a.py"),
        ("/workspace/tests/test_a.py", "tests/test_a.py"),
        ("", ""),
    ])
    def test_路径归一(self, raw, expected):
        assert rel_path(raw) == expected

    def test_非仓库路径不被误归一(self):
        # 不含仓库根标记的路径只去 leading slash，不会误判为仓内相对路径
        assert rel_path("/x/otherProject/tests/a.py") == "x/otherProject/tests/a.py"


class TestGetters:
    def test_get_path取file_path(self):
        assert get_path({"tool_input": {"file_path": "tests/a.py"}}) == "tests/a.py"

    def test_get_content优先取正文(self):
        assert get_content({"tool_input": {"content": "x=1"}}) == "x=1"

    def test_get_content回退磁盘(self, tmp_path):
        f = tmp_path / "a.py"
        f.write_text("y=2", encoding="utf-8")
        assert get_content({"tool_input": {"file_path": str(f)}}) == "y=2"

    def test_get_content磁盘不存在返回空(self, tmp_path):
        assert get_content({"tool_input": {"file_path": str(tmp_path / "no.py")}}) == ""

    def test_is_pre_write只认写工具(self):
        assert is_pre_write({"event": "pre_tool_use", "tool_name": "Write"})
        assert not is_pre_write({"event": "pre_tool_use", "tool_name": "Read"})
        assert not is_pre_write({"event": "post_tool_use", "tool_name": "Write"})