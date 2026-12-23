"""deps_guard 依赖与分层护栏单测。"""

import pytest

from qa_hooks.deps_guard import run

from payloads import write_payload


class Test命中:
    @pytest.mark.parametrize("imp", ["import requests", "import httpx",
                                     "from urllib.request import urlopen", "import aiohttp"])
    def test_用例层裸HTTP依赖deny(self, imp):
        res = run(write_payload("tests/test_a.py", content=imp + "\ndef test_x():\n    assert True\n"))
        assert res.decision == "deny"
        assert res.rule_id == "R-ENG-001"

    def test_requirements变更ask(self):
        res = run(write_payload("requirements.txt", content="pytest==8.3.4\nnewpkg==1.0\n"))
        assert res.decision == "ask"
        assert res.hint


class Test放行:
    def test_走clients封装层放行(self):
        content = 'from tests.api.clients.order_api import OrderApi\ndef test_x(api):\n    assert api\n'
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"

    def test_playwright_import放行(self):
        content = 'from playwright.sync_api import expect\ndef test_x():\n    assert True\n'
        assert run(write_payload("tests/test_a.py", content=content)).decision == "allow"

    def test_clients层自身可用requests放行(self):
        # 分层约束只限用例层；tests/api/clients/ 封装层未来如需 HTTP 库不受此钩子拦截
        assert run(write_payload("tests/api/clients/x.py", content="import requests\n")).decision == "allow"

    def test_语法错误交给case_meta(self):
        assert run(write_payload("tests/test_a.py", content="import (")).decision == "allow"

    def test_空内容放行(self):
        assert run(write_payload("tests/test_a.py")).decision == "allow"

    def test_post事件放行(self):
        p = write_payload("tests/test_a.py", content="import requests")
        p["event"] = "post_tool_use"
        assert run(p).decision == "allow"