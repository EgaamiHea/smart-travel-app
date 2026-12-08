"""guard_env 生产护栏单测：写文件 + 命令两类事件。"""

import pytest

from qa_hooks.guard_env import run

from payloads import bash_payload, write_payload


class Test写文件:
    @pytest.mark.parametrize("path", [".env.production", "config/prod.yaml", "svc/prod/secrets/a"])
    def test_生产配置文件deny(self, path):
        res = run(write_payload(path, content="x=1"))
        assert res.decision == "deny"
        assert res.rule_id == "R-ENG-010"

    def test_生产连接串deny(self):
        res = run(write_payload("config/db.py", content='DSN = "postgres://user@prod-db:5432/app"'))
        assert res.decision == "deny"
        assert res.hint

    def test_生产域名deny(self):
        res = run(write_payload("apis/x.py", content='URL = "https://api.prod.corp.com"'))
        assert res.decision == "deny"

    def test_本地mock配置放行(self):
        assert run(write_payload("config/settings.py",
                                 content='BASE_URL = "http://127.0.0.1:8000"')).decision == "allow"

    def test_空内容放行(self):
        assert run(write_payload("config/a.py")).decision == "allow"

    @pytest.mark.parametrize("path", [
        ".qoder/rules/common/safety.md",
        "docs/api_order_contract.md",
        ".qoder/hooks/tests/unit/test_guard_env.py",
    ])
    def test_元内容示例豁免(self, path):
        """规则文档/钩子自测样本含反例模式属元内容，不拦（仍受 guard_paths ask 保护）。"""
        res = run(write_payload(path, content='DSN = "postgres://user@prod-db:5432/app"'))
        assert res.decision == "allow"

    def test_豁免不覆盖真实配置文件路径(self):
        res = run(write_payload(".env.production", content="x=1"))
        assert res.decision == "deny"

    def test_业务测试文件不豁免(self):
        res = run(write_payload("tests/test_x.py", content='DSN = "postgres://user@prod-db/app"'))
        assert res.decision == "deny"


class Test命令:
    @pytest.mark.parametrize("cmd", [
        "deploy --env prod",
        "kubectl get pods -n prod",
        "psql -c 'DROP TABLE orders'",
        "psql -c 'DELETE FROM orders'",
        "git push --force origin main",
    ])
    def test_危险命令deny(self, cmd):
        res = run(bash_payload(cmd))
        assert res.decision == "deny"
        assert res.rule_id == "R-ENG-011"

    def test_带WHERE的DELETE放行(self):
        assert run(bash_payload("psql -c \"DELETE FROM orders WHERE id=1\"")).decision == "allow"

    def test_普通pytest命令放行(self):
        assert run(bash_payload("python -m pytest tests -q")).decision == "allow"


class Test边界:
    def test_post事件不干预(self):
        p = write_payload(".env.production")
        p["event"] = "post_tool_use"
        assert run(p).decision == "allow"

    def test_宿主风格事件归一后仍拦截(self):
        raw = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
               "tool_input": {"command": "deploy --env production"}}
        assert run(raw).decision == "deny"

    def test_未知工具放行(self):
        p = write_payload(".env.production")
        p["tool_name"] = "Read"
        assert run(p).decision == "allow"

    def test_空payload放行(self):
        assert run({}).decision == "allow"