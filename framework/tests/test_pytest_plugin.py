"""--tier 分级执行插件自测（pytester 子运行，真实收集/剔除语义）。"""

import pytest

SAMPLE = '''
import pytest

@pytest.mark.tier("smoke")
def test_smoke_case():
    assert True

@pytest.mark.tier("core")
def test_core_case():
    assert True

@pytest.mark.tier("core")
@pytest.mark.tier("full")
def test_multi_tier_case():
    assert True

def test_untiered_case():
    assert True
'''

PLUGIN_ARGS = ("-p", "framework.pytest_plugin", "-p", "no:cacheprovider")


@pytest.fixture
def sample_suite(pytester):
    pytester.makeini("[pytest]\n")
    pytester.makepyfile(test_sample=SAMPLE)
    return pytester


def test_tier_smoke_selects_only_smoke(sample_suite):
    result = sample_suite.runpytest_subprocess(*PLUGIN_ARGS, "--tier", "smoke", "-q")
    result.assert_outcomes(passed=1, deselected=3)


def test_tier_multi_select_union(sample_suite):
    result = sample_suite.runpytest_subprocess(*PLUGIN_ARGS, "--tier", "smoke,core", "-q")
    result.assert_outcomes(passed=3, deselected=1)


def test_tier_whitespace_tolerated(sample_suite):
    result = sample_suite.runpytest_subprocess(*PLUGIN_ARGS, "--tier", " core , ", "-q")
    result.assert_outcomes(passed=2, deselected=2)


def test_no_tier_option_runs_all(sample_suite):
    result = sample_suite.runpytest_subprocess(*PLUGIN_ARGS, "-q")
    result.assert_outcomes(passed=4)


def test_unknown_tier_deselects_all(sample_suite):
    result = sample_suite.runpytest_subprocess(*PLUGIN_ARGS, "--tier", "perf", "-q")
    result.assert_outcomes(deselected=4)


def test_untiered_never_selected(sample_suite):
    """无 tier 标记的用例在任何过滤下都被剔除（无分级不许进执行集）。"""
    result = sample_suite.runpytest_subprocess(
        *PLUGIN_ARGS, "--tier", "smoke,core,full,perf", "-q")
    result.assert_outcomes(passed=3, deselected=1)