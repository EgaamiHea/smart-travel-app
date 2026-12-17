"""通过率度量门禁自测：junit 解析 / 口径 / 阈值边界 / JSON / 退出码 / 运行时插件。

配套 R-CASE-005。重点锁死两条易漂移语义：
- 通过率分母排除 skipped（executed = passed+failed+errors）
- 达标判据用 >=（恰好等于达标线算达标）
"""

import json

import pytest

from framework.gates import pass_rate as pr

JUNIT_TMPL = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<testsuites><testsuite name="pytest" tests="{tests}" failures="{failures}" '
    'errors="{errors}" skipped="{skipped}" time="{time}"></testsuite></testsuites>'
)


@pytest.fixture
def junit_factory(tmp_path):
    def make(name="junit.xml", tests=10, failures=0, errors=0, skipped=0, time=1.5):
        p = tmp_path / name
        p.write_text(JUNIT_TMPL.format(tests=tests, failures=failures,
                                       errors=errors, skipped=skipped, time=time),
                     encoding="utf-8")
        return p
    return make


def test_parse_junit_derives_passed(tmp_path):
    # tests=10 failures=1 errors=2 skipped=3 → passed=4
    p = tmp_path / "junit.xml"
    p.write_text(JUNIT_TMPL.format(tests=10, failures=1, errors=2,
                                   skipped=3, time=2.0), encoding="utf-8")
    m = pr.parse_junit(p)
    assert (m.passed, m.failed, m.errors, m.skipped) == (4, 1, 2, 3)
    assert m.executed == 7 and m.total == 10 and m.duration == 2.0


def test_parse_junit_single_suite_root(tmp_path):
    p = tmp_path / "single.xml"
    p.write_text('<testsuite tests="5" failures="1" errors="0" skipped="1" time="0.5"/>',
                 encoding="utf-8")
    m = pr.parse_junit(p)
    assert m.passed == 3 and m.executed == 4 and m.total == 5


def test_pass_rate_excludes_skipped_from_denominator():
    """确认口径：skipped 不进分母。tests=10 skipped=4 failures=1 → 5/6。"""
    m = pr.compute_metrics(passed=5, failed=1, errors=0, skipped=4)
    assert m.executed == 6
    assert m.pass_rate == pytest.approx(5 / 6)


def test_evaluate_pass_above_threshold():
    ok, problems = pr.evaluate(pr.compute_metrics(100, 0, 0, 0), min_rate=0.98)
    assert ok, problems


def test_evaluate_blocks_below_threshold():
    # 94/100 = 94% < 98% → 阻断，且原因回指规则号与"通过率"
    ok, problems = pr.evaluate(pr.compute_metrics(94, 6, 0, 0), min_rate=0.98)
    assert not ok
    assert any("R-CASE-005" in p and "通过率" in p for p in problems), problems


def test_evaluate_boundary_equal_is_compliant():
    """恰好等于达标线算达标（>= 而非 >）。98/100 == 0.98。"""
    ok, problems = pr.evaluate(pr.compute_metrics(98, 2, 0, 0), min_rate=0.98)
    assert ok, problems


def test_evaluate_blocks_when_no_execution():
    """全部跳过 → executed==0 → 无有效执行，阻断。"""
    ok, problems = pr.evaluate(pr.compute_metrics(0, 0, 0, 5), min_rate=0.98)
    assert not ok
    assert any("无有效执行" in p for p in problems), problems


def test_is_compliant_false_when_no_execution():
    assert pr.is_compliant(pr.compute_metrics(0, 0, 0, 3), 0.98) is False


def test_format_summary_shows_metrics_and_verdict():
    text = pr.format_summary(pr.compute_metrics(94, 6, 0, 2, duration=42.3), 0.98)
    assert "R-CASE-005" in text
    assert "总用例 102" in text and "已执行 100" in text and "跳过 2" in text
    assert "94.0%" in text and "98.0%" in text
    assert "未达标" in text


def test_format_summary_no_execution_shows_na():
    text = pr.format_summary(pr.compute_metrics(0, 0, 0, 4), 0.98)
    assert "N/A" in text and "无有效执行" in text


def test_write_json_payload(tmp_path):
    out = tmp_path / "nested" / "metrics.json"
    pr.write_json(pr.compute_metrics(94, 6, 0, 0, duration=1.234), 0.98, out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["rule"] == "R-CASE-005"
    assert data["compliant"] is False
    assert data["pass_rate"] == 0.94
    assert data["executed"] == 100 and data["total"] == 100
    assert data["duration"] == 1.234


def test_main_exit_zero_on_pass(junit_factory, capsys):
    code = pr.main(["--junit", str(junit_factory(tests=10, failures=0)),
                    "--min-pass-rate", "0.98"])
    assert code == 0
    assert "PASS" in capsys.readouterr().out


def test_main_exit_one_on_block(junit_factory, capsys):
    code = pr.main(["--junit", str(junit_factory(tests=10, failures=3)),
                    "--min-pass-rate", "0.98"])
    assert code == 1
    assert "BLOCK" in capsys.readouterr().err


def test_main_exit_two_on_missing_junit(tmp_path, capsys):
    code = pr.main(["--junit", str(tmp_path / "nope.xml")])
    assert code == 2
    assert "不存在" in capsys.readouterr().err


def test_main_writes_json_out(junit_factory, tmp_path):
    out = tmp_path / "m.json"
    pr.main(["--junit", str(junit_factory(tests=5, failures=0)),
             "--json-out", str(out)])
    assert out.is_file()
    assert json.loads(out.read_text(encoding="utf-8"))["pass_rate"] == 1.0


def test_metrics_plugin_prints_summary(pytester):
    """运行时插件：跑完在终端打印度量块（1 passed 1 failed → 通过率 50%）。"""
    pytester.makeini("[pytest]\n")
    pytester.makepyfile(
        test_sample="def test_a():\n    assert True\n\n"
                    "def test_b():\n    assert False\n"
    )
    result = pytester.runpytest_subprocess(
        "-p", "framework.metrics_plugin", "-p", "no:cacheprovider")
    result.assert_outcomes(passed=1, failed=1)
    out = result.stdout.str()
    assert "测试执行度量 (R-CASE-005)" in out
    assert "通过率 50.0%" in out
