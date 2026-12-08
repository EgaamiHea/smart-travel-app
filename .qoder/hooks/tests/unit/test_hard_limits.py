"""hard_limits 项目硬约束单测（AST 判定，注释/docstring 不误伤）。"""

import pytest

from qa_hooks.hard_limits import run

from payloads import write_payload


class TestR_HL_001定位器:
    def test_用例层locator_deny(self):
        res = run(write_payload("tests/test_a.py",
                                content='def test_x(page):\n    page.locator("#btn").click()\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-HL-001"

    def test_用例层get_by_role_deny(self):
        res = run(write_payload("tests/test_a.py",
                                content='def test_x(page):\n    page.get_by_role("button").click()\n'))
        assert res.decision == "deny"

    def test_页面层locator放行(self):
        assert run(write_payload("pages/flight_page.py",
                                 content='class FlightPage:\n    BTN = "#btn"\n')).decision == "allow"

    def test_语义方法不误伤(self):
        # flight_page.search_flights 不是定位器调用
        assert run(write_payload("tests/test_a.py",
                                 content='def test_x(op):\n    op.search_flights(1, 2)\n')).decision == "allow"


class TestR_HL_002硬等待:
    def test_time_sleep_deny(self):
        res = run(write_payload("tests/test_a.py",
                                content='import time\ndef test_x():\n    time.sleep(3)\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-HL-002"

    def test_页面层sleep也deny(self):
        res = run(write_payload("pages/flight_page.py",
                                content='import time\ndef wait():\n    time.sleep(1)\n'))
        assert res.decision == "deny"

    def test_docstring提及sleep不误伤(self):
        content = '"""禁止 time.sleep，统一 expect。"""\ndef test_x():\n    assert True\n'
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"

    def test_注释提及sleep不误伤(self):
        content = '# 不要 time.sleep(3)\ndef test_x():\n    assert True\n'
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"


class TestR_HL_003硬编码:
    def test_用例层URL_deny(self):
        res = run(write_payload("tests/test_a.py",
                                content='def test_x(p):\n    p.goto("https://example.com")\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-HL-003"

    def test_用例层凭据赋值deny(self):
        res = run(write_payload("tests/test_a.py", content='API_TOKEN = "real_secret_123"\n'))
        assert res.decision == "deny"

    def test_占位token放行(self):
        assert run(write_payload("tests/test_a.py",
                                 content='API_TOKEN = "test_token_abc"\n')).decision == "allow"

    def test_settings引用放行(self):
        content = ('from config.settings import settings\n'
                   'def test_x(p):\n    p.goto(settings.BASE_URL)\n')
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"

    def test_fstring拼接URL不误伤(self):
        content = ('from config.settings import settings\n'
                   'def test_x(p):\n    assert p.url == f"{settings.BASE_URL}/order"\n')
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"


class TestR_CASE_004易变选择器:
    def test_用例层h1选择器deny(self):
        res = run(write_payload("tests/test_a.py", content='SEL = "h1"\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-CASE-004"

    def test_页面层h1定位器deny(self):
        res = run(write_payload("pages/x_page.py", content='TITLE = "h1.title"\n'))
        assert res.decision == "deny"

    def test_data_testid放行(self):
        assert run(write_payload("pages/x_page.py",
                                 content='TITLE = "[data-testid=order-no]"\n')).decision == "allow"


class Test边界:
    def test_非tests_pages路径放行(self):
        assert run(write_payload("tools/x.py", content='import time\ntime.sleep(1)\n')).decision == "allow"

    def test_语法错误交给case_meta(self):
        assert run(write_payload("tests/test_a.py", content="def (:")).decision == "allow"

    def test_空内容放行(self):
        assert run(write_payload("tests/test_a.py")).decision == "allow"

    def test_post事件放行(self):
        p = write_payload("tests/test_a.py", content='import time\ntime.sleep(1)')
        p["event"] = "post_tool_use"
        assert run(p).decision == "allow"