"""契约测试：全钩子共用一套输出协议模板（骨架四层要求之 contract 层）。

每个钩子必须：
- 暴露 run(payload) -> HookResult
- decision 属于合法枚举
- 非 allow 判定必须带 rule_id（回链 rules/index.md）与 hint（可执行修复指引）
- to_payload 输出结构稳定
"""

import importlib

import pytest

from qa_hooks.base import HookResult
from qa_hooks.registry import POST_WRITE_HOOKS, PRE_WRITE_HOOKS
from qa_hooks.rules_manifest import known_rule_ids

from payloads import post_payload, write_payload

VALID_DECISIONS = {"allow", "ask", "deny", "rewrite"}

#: 每个钩子至少一个"必然命中"的样本，验证非 allow 分支的契约
HIT_SAMPLES = {
    "guard_env": write_payload(".env.production", content="x=1"),
    "secret_scan": write_payload("config/c.py", content='password = "Sup3rSecretValue!"'),
    "guard_paths": write_payload(".qoder/rules/index.md"),
    "case_meta": write_payload("tests/test_a.py", content="def test_x():\n    assert True\n"),
    "hard_limits": write_payload("tests/test_a.py", content="import time\ntime.sleep(1)\n"),
    "deps_guard": write_payload("tests/test_a.py", content="import requests\n"),
    "post_format": post_payload("tests/test_a.py"),
}


@pytest.mark.parametrize("name", PRE_WRITE_HOOKS + POST_WRITE_HOOKS)
def test_钩子输出契约(name):
    mod = importlib.import_module(f"qa_hooks.{name}")
    assert callable(getattr(mod, "run", None))
    for payload in (HIT_SAMPLES[name], {}, {"event": "weird"}):
        res = mod.run(payload)
        assert isinstance(res, HookResult)
        assert res.decision in VALID_DECISIONS
        if res.decision != "allow":
            assert res.rule_id.startswith("R-"), f"{name} 判定必须回链规则编号"
            assert len(res.hint) >= 10, f"{name} 必须给出可执行修复指引"
        out = res.to_payload()
        assert out["decision"] == res.decision
        assert set(out) <= {"decision", "ruleId", "reason", "hint", "payload"}


@pytest.mark.parametrize("name", PRE_WRITE_HOOKS)
def test_命中样本确实被拦截(name):
    mod = importlib.import_module(f"qa_hooks.{name}")
    res = mod.run(HIT_SAMPLES[name])
    assert res.decision in {"ask", "deny"}, f"{name} 的命中样本必须触发拦截"


def test_所有钩子规则号在索引中登记():
    known = known_rule_ids()
    assert known, "rules/index.md 必须存在且含规则表"
    for name in PRE_WRITE_HOOKS + POST_WRITE_HOOKS:
        mod = importlib.import_module(f"qa_hooks.{name}")
        res = mod.run(HIT_SAMPLES[name])
        if res.rule_id:
            assert res.rule_id in known, f"{name} 的 {res.rule_id} 未在 rules/index.md 登记"