"""runner / registry 单测：三模式入口、退出码、异常不静默放行。"""

import json

import pytest

from qa_hooks import registry, runner
from qa_hooks.base import HookResult


class TestRegistry:
    def test_钩子清单非空且可加载(self):
        for name in registry.PRE_WRITE_HOOKS + registry.POST_WRITE_HOOKS:
            assert callable(registry.load(name))

    def test_缺run入口报错(self):
        with pytest.raises(AttributeError):
            registry.load("base")

    def test_钩子异常转ask不静默放行(self, monkeypatch):
        def boom(payload):
            raise RuntimeError("broken")
        monkeypatch.setattr(registry, "load", lambda name: boom)
        results = registry.run_all(("guard_env",), {})
        assert results[0].decision == "ask"
        assert results[0].rule_id == "R-ENG-005"


class TestRunnerPre:
    def test_合法事件走完整钩子链(self, monkeypatch, capsys):
        raw = {"hook_event_name": "PreToolUse", "tool_name": "Write",
               "tool_input": {"file_path": "tests/test_a.py",
                              "content": "def test_x():\n    assert True\n"}}
        monkeypatch.setattr("sys.stdin", _Stdin(json.dumps(raw)))
        code = runner.main(["pre", "--json"])
        out = json.loads(capsys.readouterr().out)
        assert code == 1  # 缺 trace/tier/domain → deny
        assert out["decision"] == "deny"

    def test_非法JSON_deny(self, monkeypatch):
        monkeypatch.setattr("sys.stdin", _Stdin("not-json"))
        assert runner.main(["pre"]) == 1

    def test_非对象JSON_deny(self, monkeypatch):
        monkeypatch.setattr("sys.stdin", _Stdin("[1,2]"))
        assert runner.main(["pre"]) == 1

    def test_空输入放行(self, monkeypatch):
        monkeypatch.setattr("sys.stdin", _Stdin(""))
        assert runner.main(["pre"]) == 0


class TestRunnerPost:
    def test_post永不阻断(self, monkeypatch):
        monkeypatch.setattr("sys.stdin", _Stdin(json.dumps(
            {"hook_event_name": "PostToolUse", "tool_name": "Write",
             "tool_input": {"file_path": "tests/a.py"}})))
        assert runner.main(["post"]) == 0


class TestRunnerPreCommit:
    def test_违规文件退出码1(self, tmp_path):
        # 路径需归一为 tests/ 开头才命中 case_meta：用带仓库标记的绝对路径
        marked = tmp_path / "smart-travel-app" / "tests"
        marked.mkdir(parents=True)
        target = marked / "test_bad.py"
        target.write_text("def test_x():\n    assert True\n", encoding="utf-8")
        assert runner.main(["pre-commit", str(target)]) == 1

    def test_合规文件退出码0(self, tmp_path):
        marked = tmp_path / "smart-travel-app" / "tests"
        marked.mkdir(parents=True)
        target = marked / "test_ok.py"
        target.write_text(
            'import pytest\n'
            '@pytest.mark.domain("travel")\n'
            '@pytest.mark.tier("smoke")\n'
            '@pytest.mark.trace(req="TC-0001")\n'
            'def test_x():\n    assert True\n', encoding="utf-8")
        assert runner.main(["pre-commit", str(target)]) == 0

    def test_保护路径退出码2(self, tmp_path):
        marked = tmp_path / "smart-travel-app" / ".qoder" / "rules"
        marked.mkdir(parents=True)
        target = marked / "x.md"
        target.write_text("# rule\n", encoding="utf-8")
        assert runner.main(["pre-commit", str(target)]) == 2

    def test_无文件放行(self):
        assert runner.main(["pre-commit"]) == 0


class TestEmit:
    def test_非法decision按deny出口(self):
        assert runner._emit(HookResult(decision="bogus"), json_out=False) == 1


class _Stdin:
    def __init__(self, text):
        self._text = text

    def read(self):
        return self._text