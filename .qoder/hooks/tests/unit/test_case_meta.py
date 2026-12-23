"""case_meta 用例元数据单测。"""

import pytest

from qa_hooks.case_meta import is_case_file, run

from payloads import write_payload

GOOD = '''import pytest

@pytest.mark.domain("travel")
@pytest.mark.tier("core")
@pytest.mark.trace(contract="flight-v0.1", req="TC-0002")
def test_search_flights_success(api):
    assert api is not None
'''


class Test路径判定:
    @pytest.mark.parametrize("path,expected", [
        ("tests/api/test_flight.py", True),
        ("tests/ui/test_login.py", True),
        ("tests/conftest.py", False),
        ("pages/flight_page.py", False),
        ("suites/pay-core/tests/test_a.py", False),
    ])
    def test_用例文件识别(self, path, expected):
        assert is_case_file(path) is expected


class Test命中:
    def test_缺全部标记deny(self):
        res = run(write_payload("tests/test_a.py", content="def test_x():\n    assert True\n"))
        assert res.decision == "deny"
        assert res.rule_id == "R-CASE-001"
        assert "trace" in res.reason

    def test_trace无来源deny(self):
        content = GOOD.replace('contract="flight-v0.1", req="TC-0002"', 'note="x"')
        res = run(write_payload("tests/test_a.py", content=content))
        assert res.decision == "deny"
        assert "来源" in res.reason

    def test_tier非法deny(self):
        content = GOOD.replace('"core"', '"golden"')
        assert run(write_payload("tests/test_a.py", content=content)).decision == "deny"

    def test_语法错误deny(self):
        res = run(write_payload("tests/test_a.py", content="def test_x(:\n"))
        assert res.decision == "deny"
        assert res.rule_id == "R-ENG-003"

    def test_无用例文件ask(self):
        res = run(write_payload("tests/test_a.py", content="X = 1\n"))
        assert res.decision == "ask"
        assert res.rule_id == "R-CASE-003"


class Test放行:
    def test_完整标记放行(self):
        assert run(write_payload("tests/test_a.py", content=GOOD)).decision == "allow"

    def test_模块级pytestmark放行(self):
        content = ('import pytest\n'
                   'pytestmark = [pytest.mark.domain("travel"),\n'
                   '              pytest.mark.tier("smoke"),\n'
                   '              pytest.mark.trace(incident="INCIDENT-2026-0001")]\n'
                   'def test_x():\n    assert True\n')
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"

    def test_类继承标记放行(self):
        content = ('import pytest\n'
                   '@pytest.mark.domain("travel")\n'
                   '@pytest.mark.tier("core")\n'
                   '@pytest.mark.trace(req="TC-1001")\n'
                   'class TestFlight:\n'
                   '    def test_a(self):\n        assert True\n')
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"

    def test_非用例路径放行(self):
        assert run(write_payload("pages/flight_page.py", content="def test_x(): pass")).decision == "allow"

    def test_空内容放行(self):
        assert run(write_payload("tests/test_a.py")).decision == "allow"

    def test_post事件放行(self):
        p = write_payload("tests/test_a.py", content="def test_x(): pass")
        p["event"] = "post_tool_use"
        assert run(p).decision == "allow"