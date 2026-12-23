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
        assert run(write_payload("tests/ui/pages/flight_page.py",
                                 content='class FlightPage:\n    BTN = "#btn"\n')).decision == "allow"

    def test_语义方法不误伤(self):
        # flight_page.search_flights 不是定位器调用
        assert run(write_payload("tests/test_a.py",
                                 content='def test_x(op):\n    op.search_flights(1, 2)\n')).decision == "allow"


class TestR_HL_001小程序端:
    """tests/mini/pages/（minium PO 层）与 tests/mini/（小程序用例层）纳入 R-HL-001。

    口径见 docs/小程序自动化测试方案.md 第 7 节：用例文件内出现
    get_element( / wait_for_element( 判红，selector 只能集中在 tests/mini/pages/。
    """

    def test_小程序PO层get_element放行(self):
        content = ('class FlightMiniPage:\n'
                   '    BTN_SEARCH = "#btn-search"\n'
                   '    def search(self):\n'
                   '        return self.page.wait_for_element(self.BTN_SEARCH)\n')
        assert run(write_payload("tests/mini/pages/flight_mini_page.py", content=content)).decision == "allow"

    def test_小程序用例层get_element_deny(self):
        res = run(write_payload("tests/mini/test_ui_mini_flight.py",
                                content='def test_x(mini):\n    mini.page.get_element("#btn-search").tap()\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-HL-001"

    def test_小程序用例层wait_for_element_deny(self):
        res = run(write_payload("tests/mini/test_ui_mini_flight.py",
                                content='def test_x(page):\n    page.wait_for_element(".toast", timeout=5000)\n'))
        assert res.decision == "deny"

    def test_小程序用例层调语义方法放行(self):
        content = ('def test_x(flight_page):\n'
                   '    flight_page.search("上海", "北京")\n'
                   '    assert flight_page.result_count() == 2\n')
        assert run(write_payload("tests/mini/test_ui_mini_flight.py", content=content)).decision == "allow"

    def test_小程序PO层sleep仍deny(self):
        res = run(write_payload("tests/mini/pages/base_mini_page.py",
                                content='import time\ndef wait(self):\n    time.sleep(1)\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-HL-002"


class TestR_HL_范围边界:
    """退化回归：扩大扫描范围不得波及被测产品代码与非测试目录。"""

    def test_被测小程序产品代码不判定(self):
        # miniapp/ 是 WXML/JS 产品代码，硬约束由前端 owner 规范管，本钩子不得介入
        content = 'const BASE_URL = "http://127.0.0.1:8000";\nwx.navigateTo({url: "/pages/x"});\n'
        assert run(write_payload("apps/miniapp/config/env.js", content=content)).decision == "allow"

    def test_产品代码目录下的python也不判定(self):
        assert run(write_payload("apps/backend/flight.py",
                                 content='import time\ntime.sleep(1)\n')).decision == "allow"

    def test_tools目录sleep仍放行(self):
        assert run(write_payload("tools/x.py", content='import time\ntime.sleep(1)\n')).decision == "allow"


class TestR_HL_002硬等待:
    def test_time_sleep_deny(self):
        res = run(write_payload("tests/test_a.py",
                                content='import time\ndef test_x():\n    time.sleep(3)\n'))
        assert res.decision == "deny"
        assert res.rule_id == "R-HL-002"

    def test_页面层sleep也deny(self):
        res = run(write_payload("tests/ui/pages/flight_page.py",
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
        res = run(write_payload("tests/ui/pages/x_page.py", content='TITLE = "h1.title"\n'))
        assert res.decision == "deny"

    def test_data_testid放行(self):
        assert run(write_payload("tests/ui/pages/x_page.py",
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