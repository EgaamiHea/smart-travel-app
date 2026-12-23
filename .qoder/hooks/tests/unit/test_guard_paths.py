"""guard_paths 保护路径单测（参照骨架四层要求：命中/放行/边界/配置自身）。"""

import re

import pytest

from qa_hooks.guard_paths import PROTECTED, run

from payloads import write_payload


class TestProtectedPaths:
    @pytest.mark.parametrize("path", [
        ".qoder/rules/common/case-quality.md",
        "/Users/x/smart-travel-app/framework/gates/quality.py",
        "tests/conftest.py",
        "services/.env.production",
        ".env",
        ".qoder/skills/domain-router/SKILL.md",
        "ci/github/ci-core.yml",
    ])
    def test_受保护路径返回ask(self, path):
        res = run(write_payload(path))
        assert res.decision == "ask"
        assert res.rule_id, "受保护判定必须回链规则编号"
        assert res.hint, "必须给出可执行的修复指引"

    @pytest.mark.parametrize("path", [
        "tests/ui/test_login.py",
        "docs/architecture/runner.md",
        "pages/flight_page.py",
    ])
    def test_普通路径放行(self, path):
        assert run(write_payload(path)).decision == "allow"


class Test边界:
    def test_非写事件不干预(self):
        payload = write_payload(".qoder/rules/index.md")
        payload["event"] = "post_tool_use"
        assert run(payload).decision == "allow"

    def test_绝对路径与反斜杠归一(self):
        assert run(write_payload(
            "C:\\workspace\\smart-travel-app\\.qoder\\rules\\index.md")).decision == "ask"

    def test_路径欺骗前缀不被误伤(self):
        # docs/framework/gates-notes.md 不是 framework/gates/
        assert run(write_payload("docs/framework/gates-notes.md")).decision == "allow"

    def test_子目录conftest不受全局保护误伤(self):
        # 全局夹具链 tests/conftest.py 受保护；子目录 conftest 不应被误伤
        assert run(write_payload("tests/ui/conftest.py")).decision == "allow"

    def test_空payload放行(self):
        assert run({}).decision == "allow"

    def test_输出契约稳定(self):
        payload = run(write_payload(".qoder/rules/index.md")).to_payload()
        assert set(payload) == {"decision", "ruleId", "reason", "hint"}
        assert payload["decision"] == "ask"


class Test配置自身:
    def test_每条保护配置都可追溯可指引(self):
        assert PROTECTED, "保护清单不得为空"
        for pattern, rule_id, hint in PROTECTED:
            re.compile(pattern)                 # 正则必须可编译
            assert rule_id.startswith("R-"), rule_id   # 必须回链 rules/index.md
            assert len(hint) >= 10, pattern      # hint 不能是一句"不合法"


def test_未知事件类型不抛异常():
    assert run({"event": "weird"}).decision == "allow"