"""secret_scan 凭据扫描单测。"""

import pytest

from qa_hooks.secret_scan import run

from payloads import write_payload


class Test命中:
    @pytest.mark.parametrize("content", [
        "-----BEGIN RSA PRIVATE KEY-----\nMIIE\n-----END RSA PRIVATE KEY-----",
        'KEY = "AKIAIOSFODNN7EXAMPLE1"',  # 注意：含 EXAMPLE 会被占位符豁免，见下
        'TOKEN = "ghp_' + "a" * 36 + '"',
        'password = "Sup3rSecretValue!"',
    ])
    def test_疑似凭据deny或豁免(self, content):
        res = run(write_payload("config/creds.py", content=content))
        # AKIA...EXAMPLE1 含 example 占位符特征 → 豁免；其余必须 deny
        if "EXAMPLE1" in content:
            assert res.decision == "allow"
        else:
            assert res.decision == "deny"
            assert res.rule_id == "R-ENG-010"
            assert res.hint

    def test_JWT字面量deny(self):
        jwt = "eyJ" + "a" * 25 + "." + "b" * 25 + "." + "c" * 15
        assert run(write_payload("config/j.py", content=f'T = "{jwt}"')).decision == "deny"


class Test放行:
    def test_占位符放行(self):
        assert run(write_payload("config/c.py",
                                 content='password = "your-password-here"')).decision == "allow"

    def test_env_example豁免(self):
        assert run(write_payload(".env.example",
                                 content='API_TOKEN=real_looking_value_123')).decision == "allow"

    def test_测试文件豁免(self):
        assert run(write_payload("tests/test_a.py",
                                 content='password = "Sup3rSecretValue!"')).decision == "allow"

    def test_文档豁免(self):
        assert run(write_payload("docs/a.md",
                                 content='password = "Sup3rSecretValue!"')).decision == "allow"

    def test_空内容放行(self):
        assert run(write_payload("config/c.py")).decision == "allow"

    def test_非写事件放行(self):
        p = write_payload("config/c.py", content='password = "Sup3rSecretValue!"')
        p["event"] = "post_tool_use"
        assert run(p).decision == "allow"