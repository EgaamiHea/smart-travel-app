"""flaky 门禁自测：一致性判定 / skipped 排除 / 报告数不足 / CLI 退出码。"""

import pytest

from framework.gates import flaky

CASE_TMPL = '<testcase classname="{cls}" name="{name}">{inner}</testcase>'


def make_report(path, results):
    """results: [(name, passed|failed|skipped), ...] → junitxml 文件。"""
    cases = []
    for name, result in results:
        inner = {"passed": "", "failed": "<failure/>", "skipped": "<skipped/>"}[result]
        cases.append(CASE_TMPL.format(cls="tests.test_x", name=name, inner=inner))
    path.write_text(f'<testsuite>{"".join(cases)}</testsuite>', encoding="utf-8")
    return path


@pytest.fixture
def report_factory(tmp_path):
    counter = [0]

    def make(results):
        counter[0] += 1
        return make_report(tmp_path / f"run-{counter[0]}.xml", results)
    return make


def test_case_results_classification(report_factory):
    p = report_factory([("a", "passed"), ("b", "failed"), ("c", "skipped")])
    assert flaky.case_results(p) == {
        "tests.test_x::a": "passed",
        "tests.test_x::b": "failed",
        "tests.test_x::c": "skipped",
    }


def test_consistent_runs_no_flaky(report_factory):
    reports = [report_factory([("a", "passed"), ("b", "failed")]) for _ in range(3)]
    got, total = flaky.flaky_cases(reports)
    assert got == set() and total == 2


def test_inconsistent_run_flagged(report_factory):
    reports = [report_factory([("a", "passed")]), report_factory([("a", "failed")])]
    got, total = flaky.flaky_cases(reports)
    assert got == {"tests.test_x::a"} and total == 1


def test_skipped_excluded_from_judgement(report_factory):
    reports = [report_factory([("a", "passed"), ("b", "skipped")]),
               report_factory([("a", "passed"), ("b", "passed")])]
    got, total = flaky.flaky_cases(reports)
    assert got == set() and total == 2


def test_main_blocks_single_report(report_factory, capsys):
    p = report_factory([("a", "passed")])
    assert flaky.main(["--reports", str(p)]) == 1
    assert "至少需要 2 份" in capsys.readouterr().err


def test_main_pass_and_block(report_factory, capsys):
    stable = [report_factory([("a", "passed")]) for _ in range(2)]
    assert flaky.main(["--reports", *[str(p) for p in stable]]) == 0
    assert "PASS" in capsys.readouterr().out

    unstable = [report_factory([("b", "passed")]), report_factory([("b", "failed")])]
    assert flaky.main(["--reports", *[str(p) for p in unstable]]) == 1
    assert "BLOCK" in capsys.readouterr().err


def test_main_glob_pattern(report_factory, tmp_path):
    report_factory([("a", "passed")])
    report_factory([("a", "passed")])
    assert flaky.main(["--reports", str(tmp_path / "run-*.xml")]) == 0