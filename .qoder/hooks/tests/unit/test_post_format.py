"""post_format 埋点单测：永不阻断。"""

import json

from qa_hooks.post_format import run

from payloads import post_payload, write_payload


def test_post事件永远allow(tmp_path, monkeypatch):
    metrics = tmp_path / "m" / "hooks.jsonl"
    monkeypatch.setenv("QA_HOOKS_METRICS", str(metrics))
    res = run(post_payload("tests/test_a.py"))
    assert res.decision == "allow"
    assert res.rule_id == "R-ENG-006"
    rows = [json.loads(line) for line in metrics.read_text(encoding="utf-8").splitlines()]
    assert rows[0]["path"] == "tests/test_a.py"


def test_未配置埋点路径也allow(monkeypatch):
    monkeypatch.delenv("QA_HOOKS_METRICS", raising=False)
    assert run(post_payload("tests/a.py")).decision == "allow"


def test_pre事件不干预():
    assert run(write_payload("tests/a.py")).decision == "allow"


def test_埋点路径不可写不抛异常(monkeypatch, tmp_path):
    block = tmp_path / "file"
    block.write_text("x", encoding="utf-8")
    monkeypatch.setenv("QA_HOOKS_METRICS", str(block / "sub" / "m.jsonl"))
    assert run(post_payload("tests/a.py")).decision == "allow"


def test_绝对路径归一后埋点(tmp_path, monkeypatch):
    metrics = tmp_path / "hooks.jsonl"
    monkeypatch.setenv("QA_HOOKS_METRICS", str(metrics))
    run(post_payload("/Users/x/smart-travel-app/pages/flight_page.py"))
    row = json.loads(metrics.read_text(encoding="utf-8").strip())
    assert row["path"] == "pages/flight_page.py"


def test_空payload放行():
    assert run({}).decision == "allow"