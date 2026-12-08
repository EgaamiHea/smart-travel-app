"""质量门禁自测：junit 解析 / 断言密度 / 阻断判定 / CLI 退出码。"""

import ast

import pytest

from framework.gates import quality

JUNIT_TMPL = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<testsuites><testsuite name="pytest" tests="{tests}" failures="{failures}" '
    'errors="{errors}" skipped="{skipped}"></testsuite></testsuites>'
)

CASES_SRC = '''
import pytest

def test_two_asserts():
    assert 1 == 1
    assert 2 == 2

def test_expect_call():
    expect(locator).to_be_visible()
    assert True

def test_no_assert():
    print("no assert here")

def helper_not_a_case():
    assert True
'''


@pytest.fixture
def junit_factory(tmp_path):
    def make(name="junit.xml", tests=3, failures=0, errors=0, skipped=0):
        p = tmp_path / name
        p.write_text(JUNIT_TMPL.format(tests=tests, failures=failures,
                                       errors=errors, skipped=skipped),
                     encoding="utf-8")
        return p
    return make


@pytest.fixture
def tests_dir(tmp_path):
    d = tmp_path / "tests"
    d.mkdir()
    (d / "test_sample.py").write_text(CASES_SRC, encoding="utf-8")
    return d


def test_parse_junit_totals(junit_factory):
    totals = quality.parse_junit(junit_factory(tests=5, failures=1, errors=2, skipped=1))
    assert totals == {"tests": 5, "failures": 1, "errors": 2, "skipped": 1}, totals


def test_parse_junit_single_suite_root(tmp_path):
    p = tmp_path / "single.xml"
    p.write_text('<testsuite tests="2" failures="0" errors="0" skipped="1"/>',
                 encoding="utf-8")
    assert quality.parse_junit(p)["tests"] == 2


def test_count_asserts_includes_expect():
    tree = ast.parse("assert True\nexpect(x).to_be_visible()\nprint(1)")
    assert quality.count_asserts(tree) == 2


def test_case_density_counts_only_test_functions(tests_dir):
    asserts, cases, detail = quality.case_density(tests_dir)
    assert (asserts, cases) == (4, 3), detail  # helper_not_a_case 不计入


def test_evaluate_pass(junit_factory, tests_dir):
    ok, problems = quality.evaluate(junit_factory(), tests_dir, min_density=1.0)
    assert ok, problems


def test_evaluate_blocks_on_failure(junit_factory, tests_dir):
    ok, problems = quality.evaluate(junit_factory(failures=1), tests_dir, min_density=1.0)
    assert not ok
    assert any("通过率" in p for p in problems), problems


def test_evaluate_skipped_not_failure(junit_factory, tests_dir):
    ok, problems = quality.evaluate(junit_factory(skipped=2), tests_dir, min_density=1.0)
    assert ok, problems


def test_evaluate_blocks_low_density(junit_factory, tests_dir):
    ok, problems = quality.evaluate(junit_factory(), tests_dir, min_density=5.0)
    assert not ok
    assert any("R-CASE-002" in p for p in problems), problems


def test_evaluate_blocks_empty_tests_dir(junit_factory, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    ok, problems = quality.evaluate(junit_factory(), empty, min_density=1.0)
    assert not ok
    assert any("未识别到任何用例" in p for p in problems), problems


def test_main_exit_codes(junit_factory, tests_dir, capsys):
    args = ["--junit", str(junit_factory()), "--tests-dir", str(tests_dir),
            "--min-density", "1.0"]
    assert quality.main(args) == 0
    assert "PASS" in capsys.readouterr().out
    bad = ["--junit", str(junit_factory(errors=1)), "--tests-dir", str(tests_dir)]
    assert quality.main(bad) == 1
    assert "BLOCK" in capsys.readouterr().err