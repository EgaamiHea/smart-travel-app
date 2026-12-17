"""check_canary_expiry 自测：豁免识别 / 到期判定 / 退出码 / --rule 回指。配套 canary 治理。"""

from tools import check_canary_expiry as ce

WF_CANARY = """\
jobs:
  static-gates:
    steps:
      - name: Other step
        continue-on-error: true
        run: echo hi
      - name: Visual assertion timing gate
        continue-on-error: true
        run: python -m framework.gates.visual_timing --tests-dir tests
"""

WF_CLEAN = """\
jobs:
  static-gates:
    steps:
      - name: Visual assertion timing gate
        run: python -m framework.gates.visual_timing --tests-dir tests
"""

MARKER = "framework.gates.visual_timing"


def write_wf(tmp_path, text):
    p = tmp_path / "ci.yml"
    p.write_text(text, encoding="utf-8")
    return p


def test_detects_canary_on_marker_step():
    hits = ce.find_canary_lines(WF_CANARY.splitlines(), MARKER)
    assert len(hits) == 1
    assert "framework.gates.visual_timing" in WF_CANARY.splitlines()[hits[0]]


def test_no_false_positive_from_previous_step():
    """上一步骤有 continue-on-error，但目标步骤没有 → 不得误判（跨步骤边界）。"""
    wf = WF_CANARY.replace(
        "      - name: Visual assertion timing gate\n        continue-on-error: true\n",
        "      - name: Visual assertion timing gate\n")
    assert ce.find_canary_lines(wf.splitlines(), MARKER) == []


def test_block_when_expired_and_still_canary(tmp_path):
    blocked, msgs = ce.check(write_wf(tmp_path, WF_CANARY), "2026-12-24", MARKER, "2026-12-25")
    assert blocked
    assert any("BLOCK" in m for m in msgs)
    # 行号必须渲染成列表，不能漏成 <generator object ...>
    assert any("行 [" in m for m in msgs), msgs
    assert not any("generator" in m for m in msgs), msgs


def test_pass_before_deadline(tmp_path):
    blocked, _ = ce.check(write_wf(tmp_path, WF_CANARY), "2026-12-24", MARKER, "2026-12-20")
    assert not blocked


def test_pass_on_deadline_day(tmp_path):
    # due 当日仍可 canary，次日才阻断
    blocked, _ = ce.check(write_wf(tmp_path, WF_CANARY), "2026-12-24", MARKER, "2026-12-24")
    assert not blocked


def test_pass_after_deadline_when_cleaned(tmp_path):
    blocked, msgs = ce.check(write_wf(tmp_path, WF_CLEAN), "2026-12-24", MARKER, "2026-12-30")
    assert not blocked
    assert any("已转硬阻断" in m for m in msgs)


def test_block_message_names_rule_when_provided(tmp_path):
    """传 --rule 时 BLOCK 消息回指该规则号（通用守卫服务多条规则）。"""
    blocked, msgs = ce.check(write_wf(tmp_path, WF_CANARY), "2026-12-24", MARKER,
                             "2026-12-25", rule="R-CASE-005")
    assert blocked
    assert any("R-CASE-005" in m for m in msgs), msgs


def test_block_message_default_has_no_hardcoded_rule(tmp_path):
    """默认（不传 rule）不得再硬编码 R-HL-005，避免守护其他规则时报错规则号。"""
    blocked, msgs = ce.check(write_wf(tmp_path, WF_CANARY), "2026-12-24", MARKER, "2026-12-25")
    assert blocked
    assert not any("R-HL-005" in m for m in msgs), msgs


def test_main_exit_codes(tmp_path, capsys):
    wf = str(write_wf(tmp_path, WF_CANARY))
    base = ["--workflow", wf, "--deadline", "2026-12-24", "--marker", MARKER]
    assert ce.main(base + ["--today", "2026-12-20"]) == 0     # 未到期
    assert ce.main(base + ["--today", "2026-12-25"]) == 1     # 到期仍挂豁免
    assert "BLOCK" in capsys.readouterr().err
    assert ce.main(["--workflow", str(tmp_path / "nope.yml"),
                    "--deadline", "2026-12-24", "--marker", MARKER,
                    "--today", "2026-12-25"]) == 2            # 文件缺失
