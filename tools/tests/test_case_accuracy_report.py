# -*- coding: utf-8 -*-
"""case_accuracy_report 自测：真假绿命中 / 干净用例不误报 / 描述性反例排除 /
零断言跳过 / 金额中英同义 / PO 断言计入而动作不计入 / 退出码。配套用例准确性评审。"""

from pathlib import Path

from tools import case_accuracy_report as car

# TC-1502 式：承诺验状态+退款，实际只断言列表数量 → 真假的假绿
SAMPLE_MISMATCH = '''\
import pytest

@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-9001")
def test_chain(page):
    """TC-9001 全链路 (P0)。

    前置：略。
    断言：下单成功 → 支付成功 ISSUED → 退票成功（退款 544）。
    """
    p = FlightPage(page)
    p.order()
    p.pay()
    p.refund()
    actual = p.count_text()
    assert actual == "航班列表（2）"
'''

# TC-1501 式：承诺文案被断言覆盖 → 干净，不得标
SAMPLE_COVERED = '''\
import pytest

@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-9002")
def test_list(page):
    """TC-9002 列表 (P0)。

    断言：列表标题「航班列表（2）」，且 MU5101 卡片可见。
    """
    p = FlightPage(page)
    actual = p.count_text()
    assert actual == "航班列表（2）"
    p.expect_mu5101_card()
'''

# TC-1014 式：docstring 用「」引"缺陷动机/反例"，非承诺行 → 整条不进报告
SAMPLE_DESCRIPTIVE = '''\
import pytest

@pytest.mark.trace(req="TC-9003")
def test_pay(page):
    """TC-9003 支付 (P0)。

    缺陷动机：只断言「支付返回 200」抓不到「支付不扣钱」类缺陷，
    故用双证据链替代单一返回值断言。
    """
    assert balance == INIT - FARE
'''

# TC-1532 式：函数体零断言（断言封装在 PO 动作方法内）→ 跳过，不误伤
SAMPLE_ZERO_ASSERT = '''\
import pytest

@pytest.mark.trace(req="TC-9004")
def test_empty(page):
    """TC-9004 空查询拦截 (P1)。

    断言：提示「query 必填」，无卡片生成。
    """
    p = AiPage(page)
    p.open()
    p.plan_with_empty_query()
'''

# 金额中英同义：承诺"退款金额"，断言用 refund_amount → 应算已覆盖
SAMPLE_MONEY_SYNONYM = '''\
import pytest

@pytest.mark.trace(req="TC-9005")
def test_refund(page):
    """TC-9005 退款 (P0)。

    断言：退款金额正确。
    """
    refund_amount = api.refund()
    assert refund_amount == int(FARE * REFUND_RATE)
'''

# PO 断言计入、动作调用不计入
SAMPLE_PO = '''\
import pytest

@pytest.mark.trace(req="TC-9006")
def test_err(page):
    """TC-9006 拦截 (P1)。

    断言：下单失败，提示「证件号格式错误」。
    """
    p = FlightPage(page)
    p.fill_id_card("123")
    p.click_order()
    p.expect_error("证件号格式错误")
'''


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _make_dir(tmp_path, files):
    d = tmp_path / "tests"
    d.mkdir()
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    return d


def _one(tmp_path, text):
    """写单个样本文件，返回其唯一的 CaseEvidence（若被跳过则返回 None）。"""
    path = _write(tmp_path, "test_sample.py", text)
    evs = car.analyze_file(path)
    return evs[0] if evs else None


# --- 真假的假绿：命中 ---

def test_flags_promised_status_and_money_not_asserted(tmp_path):
    ev = _one(tmp_path, SAMPLE_MISMATCH)
    assert ev is not None and ev.suspicious, "承诺 ISSUED/退款 未断言，应标假绿"
    joined = "、".join(ev.uncovered)
    assert "状态 ISSUED" in joined, ev.uncovered
    assert "金额 退款" in joined, ev.uncovered


# --- 干净用例：不误报 ---

def test_no_flag_when_promise_covered(tmp_path):
    ev = _one(tmp_path, SAMPLE_COVERED)
    assert ev is not None and not ev.suspicious, ev.uncovered if ev else "应被收集"


def test_descriptive_counterexample_line_not_a_promise(tmp_path):
    """docstring 用「」引反例（缺陷动机），非『断言：』承诺行 → 不进报告。"""
    assert _one(tmp_path, SAMPLE_DESCRIPTIVE) is None


def test_zero_assertion_case_skipped(tmp_path):
    """函数体零断言（PO 动作方法内封装）→ 跳过，不误伤正确分层用例。"""
    assert _one(tmp_path, SAMPLE_ZERO_ASSERT) is None


def test_money_synonym_refund_covers_chinese_keyword(tmp_path):
    """承诺"退款金额"、断言 refund_amount → 中英同义算已覆盖，不标。"""
    ev = _one(tmp_path, SAMPLE_MONEY_SYNONYM)
    assert ev is not None and not ev.suspicious, ev.uncovered if ev else "应被收集"


# --- PO 断言计入、动作不计入 ---

def test_po_expect_counted_action_not(tmp_path):
    ev = _one(tmp_path, SAMPLE_PO)
    assert ev is not None and not ev.suspicious, ev.uncovered if ev else "应被收集"
    assert len(ev.assertions) == 1, ev.assertions
    assert "expect_error" in ev.assertions[0]
    assert "fill_id_card" not in " ".join(ev.assertions)
    assert "click_order" not in " ".join(ev.assertions)


# --- 纯函数级：承诺行/token/覆盖判定 ---

def test_promise_lines_only_marker_prefixed():
    doc = "缺陷动机：只断言「支付返回 200」抓不到。\n断言：退款金额正确。"
    assert car._promise_lines(doc) == ["断言：退款金额正确。"]


def test_promise_tokens_extracts_status_money_text():
    lines = ["断言：支付 ISSUED，退款 544，提示「退票成功」。"]
    statuses, texts, money = car._promise_tokens(lines)
    assert "ISSUED" in statuses
    assert "退款" in money
    assert "退票成功" in texts


def test_status_covered_when_asserted():
    blob = 'assert body["status"] == "ISSUED"'
    assert car._uncovered({"ISSUED"}, [], set(), blob, car._norm(blob)) == []


def test_money_uncovered_when_absent():
    blob = 'assert x == "航班列表（2）"'
    miss = car._uncovered(set(), [], {"退款"}, blob, car._norm(blob))
    assert "金额 退款" in miss


# --- 退出码 ---

def test_main_default_exit0_even_with_suspicious(tmp_path):
    d = _make_dir(tmp_path, {"test_a.py": SAMPLE_MISMATCH})
    assert car.main(["--tests-dir", str(d)]) == 0


def test_main_strict_exit1_when_suspicious(tmp_path):
    d = _make_dir(tmp_path, {"test_a.py": SAMPLE_MISMATCH})
    assert car.main(["--tests-dir", str(d), "--strict"]) == 1


def test_main_strict_exit0_when_clean(tmp_path):
    d = _make_dir(tmp_path, {"test_a.py": SAMPLE_COVERED})
    assert car.main(["--tests-dir", str(d), "--strict"]) == 0


def test_main_missing_dir_exit2(tmp_path):
    assert car.main(["--tests-dir", str(Path(tmp_path) / "nope")]) == 2
