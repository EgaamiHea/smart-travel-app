"""Ralph 执行器自测：状态机 / 续跑 / 止损 / 原子写 / 假 agent 超时 / kill→resume。

全部离线确定性运行：agent 用 fake_agent / demo_agent 替身，不接 LLM。
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tools.ralph import loop, stop, verify
from tools.ralph.state import RalphState, append_ledger, atomic_save

HERE = Path(__file__).resolve().parent
FAKE = HERE / "fake_agent.py"
DEMO = HERE.parent / "demo_agent.py"
CLI = HERE.parent / "cli.py"


def make_cfg(tmp_path, **kw):
    defaults = dict(
        run_dir=tmp_path / "run", repo_root=tmp_path,
        objective="离线验证 Ralph 闭环",
        agent_cmd=[sys.executable, str(FAKE)],
        max_iterations=8, wall_clock_min=40, round_timeout_s=20,
        verifier=verify.sandbox_verifier(min_points=2),
    )
    defaults.update(kw)
    return loop.RalphConfig(**defaults)


def read_state(run_dir):
    return json.loads((run_dir / "state.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 状态机：落盘 / 原子写 / 只追加 / 恢复
# ---------------------------------------------------------------------------

def test_init_persists_and_reload_resumes(tmp_path):
    st = RalphState.load_or_init(tmp_path, acceptance=["A1"])
    assert st.state_file.is_file() and st.status == "pending"
    again = RalphState.load_or_init(tmp_path)
    assert again.status == "running"          # pending/running 恢复为 running
    assert again.objective["acceptance"] == ["A1"]


def test_schema_mismatch_rejected(tmp_path):
    (tmp_path / "state.json").write_text('{"schema": "other/v9"}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        RalphState.load_or_init(tmp_path)


def test_atomic_save_keeps_old_on_crash(tmp_path, monkeypatch):
    st = RalphState.load_or_init(tmp_path)
    st.save()

    def boom(*_a, **_k):
        raise OSError("模拟 kill -9 落在 replace 之前")

    monkeypatch.setattr(loop.os, "replace", boom)
    st.iteration = 99
    with pytest.raises(OSError):
        st.save()
    assert read_state(tmp_path)["iteration"] == 0   # 旧状态完好，没有半个 JSON


def test_history_append_only(tmp_path):
    st = RalphState.load_or_init(tmp_path)
    st.record_round(1, action="agent", result="ok", new_cover=["P1"])
    first = dict(st.history[0])
    st.record_round(2, action="agent", result="invalid")
    assert len(st.history) == 2 and st.history[0] == first


def test_ledger_append_only(tmp_path):
    st = RalphState.load_or_init(tmp_path)
    st.record_round(1, action="agent", result="ok", new_cover=["P1"])
    append_ledger(tmp_path, st)
    line1 = (tmp_path / "ledger.jsonl").read_text(encoding="utf-8")
    st.record_round(2, action="agent", result="ok", new_cover=["P2"])
    append_ledger(tmp_path, st)
    content = (tmp_path / "ledger.jsonl").read_text(encoding="utf-8")
    assert content.startswith(line1) and len(content.splitlines()) == 2


def test_resume_restores_progress(tmp_path):
    st = RalphState.load_or_init(tmp_path)
    st.record_round(1, action="agent", result="ok", new_cover=["P1"])
    st.save()
    again = RalphState.load_or_init(tmp_path)
    assert again.iteration == 1 and again.progress["covered_points"] == ["P1"]


# ---------------------------------------------------------------------------
# 停止谓词
# ---------------------------------------------------------------------------

def test_stop_acceptance_succeed(tmp_path):
    cfg = make_cfg(tmp_path)
    st = RalphState.load_or_init(cfg.run_dir, acceptance=["A1"])
    st.mark_acceptance("A1")
    assert stop.decide_stop(st, cfg)[0] == "succeed"


def test_stop_budget_exhausted(tmp_path):
    cfg = make_cfg(tmp_path, max_iterations=2)
    st = RalphState.load_or_init(cfg.run_dir, acceptance=["A1"])
    st.iteration = 2
    assert stop.decide_stop(st, cfg)[0] == "fail"


def test_stop_stale_cover(tmp_path):
    cfg = make_cfg(tmp_path)
    st = RalphState.load_or_init(cfg.run_dir, acceptance=["A1"])
    st.progress["no_new_cover"] = 3
    verdict, why = stop.decide_stop(st, cfg)
    assert verdict == "block" and "无新增覆盖" in why


def test_stop_same_blocker(tmp_path):
    cfg = make_cfg(tmp_path)
    st = RalphState.load_or_init(cfg.run_dir, acceptance=["A1"])
    st.add_blocker("verify", "同一个问题")
    st.add_blocker("verify", "同一个问题")
    assert stop.decide_stop(st, cfg)[0] == "block"


def test_stop_consecutive_timeouts(tmp_path):
    cfg = make_cfg(tmp_path)
    st = RalphState.load_or_init(cfg.run_dir, acceptance=["A1"])
    st.record_timeout(1)
    st.record_timeout(2)
    verdict, why = stop.decide_stop(st, cfg)
    assert verdict == "block" and "超时" in why


# ---------------------------------------------------------------------------
# 沙箱校验器
# ---------------------------------------------------------------------------

def test_sandbox_verifier_rejects_bad_probe(tmp_path):
    st = RalphState.load_or_init(tmp_path)
    inbox = tmp_path / "artifacts" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "test_bad.py").write_text(
        "import time\n\n\ndef test_bad():\n    time.sleep(1)\n    assert True\n", encoding="utf-8")
    res = verify.sandbox_verifier()(tmp_path, st)
    assert not res.ok
    assert any("R-HL-002" in p or "R-CASE-001" in p for p in res.problems)


def test_sandbox_verifier_accepts_good_probe(tmp_path):
    st = RalphState.load_or_init(tmp_path)
    inbox = tmp_path / "artifacts" / "inbox"
    inbox.mkdir(parents=True)
    (inbox / "test_good.py").write_text(
        '"""好探针。"""\n\nimport pytest\n\n'
        'pytestmark = [pytest.mark.domain("order-fulfilment"), pytest.mark.tier("core")]\n\n\n'
        '@pytest.mark.trace(req="REQ-X")\ndef test_good():\n    assert True\n', encoding="utf-8")
    (tmp_path / "artifacts" / "covered.txt").write_text("P1\nP2\nP3\n", encoding="utf-8")
    res = verify.sandbox_verifier(min_points=3)(tmp_path, st)
    assert res.ok and res.acceptance == {"A1": True} and res.new_cover == ["P1", "P2", "P3"]


# ---------------------------------------------------------------------------
# 主循环（fake agent 替身）
# ---------------------------------------------------------------------------

def test_loop_succeeds_with_fake_agent(tmp_path):
    cfg = make_cfg(tmp_path)
    assert loop.run(cfg) == 0
    data = read_state(cfg.run_dir)
    assert data["status"] == "succeeded"
    assert len(data["progress"]["covered_points"]) >= 2
    assert (cfg.run_dir / "artifacts" / "inbox" / "test_fake_probe.py").is_file()
    assert len((cfg.run_dir / "ledger.jsonl").read_text(encoding="utf-8").splitlines()) >= 2


def test_loop_bad_artifact_quarantined_and_needs_human(tmp_path, monkeypatch):
    monkeypatch.setenv("RALPH_FAKE_BAD", "1")
    cfg = make_cfg(tmp_path, stale_block_rounds=99)   # 隔离 heal 路径，不被同 blocker 止损抢先
    assert loop.run(cfg) == 2
    data = read_state(cfg.run_dir)
    assert data["status"] == "blocked" and "needs-human" in data["note"]
    assert data["progress"]["heal"] == 3              # ≤2 次自愈，第 3 次标 needs-human
    rejected = cfg.run_dir / "artifacts" / "rejected" / "iter-003"
    assert (rejected / "test_fake_probe.py").is_file()
    assert (rejected / "problems.txt").read_text(encoding="utf-8")
    assert not list((cfg.run_dir / "artifacts" / "inbox").glob("*.py"))  # 沙箱已清空


def test_loop_dupe_stops_on_stale_cover(tmp_path, monkeypatch):
    monkeypatch.setenv("RALPH_FAKE_DUPE", "1")
    cfg = make_cfg(tmp_path)
    assert loop.run(cfg) == 2
    data = read_state(cfg.run_dir)
    assert data["status"] == "blocked" and "无新增覆盖" in data["note"]


def test_loop_timeout_recorded_and_stopped(tmp_path, monkeypatch):
    monkeypatch.setenv("RALPH_FAKE_HANG", "1")
    cfg = make_cfg(tmp_path, round_timeout_s=1, stale_timeout_rounds=1)
    assert loop.run(cfg) == 2
    data = read_state(cfg.run_dir)
    assert data["progress"]["timeouts"] >= 1
    assert data["status"] == "blocked" and "超时" in data["note"]


def test_loop_agent_cli_missing_blocks(tmp_path):
    cfg = make_cfg(tmp_path, agent_cmd=[str(tmp_path / "no-such-cli")])
    assert loop.run(cfg) == 2
    assert read_state(cfg.run_dir)["status"] == "blocked"


def test_demo_agent_full_loop(tmp_path):
    cfg = make_cfg(tmp_path, agent_cmd=[sys.executable, str(DEMO)],
                   verifier=verify.sandbox_verifier(min_points=3))
    assert loop.run(cfg) == 0
    data = read_state(cfg.run_dir)
    assert data["status"] == "succeeded"
    assert data["progress"]["covered_points"] == ["ORDER-AUTH-401", "ORDER-QTY-BOUND", "ORDER-STOCK-HINT"]


# ---------------------------------------------------------------------------
# CLI：kill → resume（真实子进程）
# ---------------------------------------------------------------------------

def test_kill_then_resume_succeeds(tmp_path):
    run_dir = tmp_path / "run"
    base = [sys.executable, str(CLI), "--plan", str(run_dir),
            "--agent-cmd", f"{sys.executable} {FAKE}",
            "--acceptance", "A1", "--min-points", "2", "--max-iterations", "8"]
    env = dict(os.environ, RALPH_FAKE_ROUND_DELAY_S="1.5")
    proc = subprocess.Popen([sys.executable, str(CLI), "start", *base[2:]],
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    covered = run_dir / "artifacts" / "covered.txt"
    deadline = time.time() + 20
    while time.time() < deadline:
        if covered.is_file() and covered.read_text(encoding="utf-8").strip():
            break
        time.sleep(0.1)   # 测试编排轮询（非 UI 用例等待）
    proc.kill()
    proc.wait(timeout=10)
    assert (run_dir / "state.json").is_file()         # kill 后状态凭据仍在

    resume_env = {k: v for k, v in os.environ.items() if k != "RALPH_FAKE_ROUND_DELAY_S"}
    proc2 = subprocess.run([sys.executable, str(CLI), "resume", *base[2:]],
                           env=resume_env, capture_output=True, text=True, timeout=60)
    assert proc2.returncode == 0, proc2.stderr
    data = read_state(run_dir)
    assert data["status"] == "succeeded"
    assert len(data["progress"]["covered_points"]) >= 2


def test_cli_status_is_readonly(tmp_path):
    cfg = make_cfg(tmp_path)
    loop.run(cfg)
    before = (cfg.run_dir / "state.json").read_bytes()
    proc = subprocess.run([sys.executable, str(CLI), "status", "--plan", str(cfg.run_dir)],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 0
    assert "succeeded" in proc.stdout
    assert (cfg.run_dir / "state.json").read_bytes() == before


def test_cli_next_reports_succeed(tmp_path):
    cfg = make_cfg(tmp_path)
    loop.run(cfg)
    proc = subprocess.run([sys.executable, str(CLI), "next", "--plan", str(cfg.run_dir)],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 1 and "succeed" in proc.stdout


def test_cli_resume_without_state_fails(tmp_path):
    proc = subprocess.run([sys.executable, str(CLI), "resume", "--plan", str(tmp_path / "run")],
                          capture_output=True, text=True, timeout=30)
    assert proc.returncode == 1 and "先 start" in proc.stdout