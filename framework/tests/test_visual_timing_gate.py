"""视觉断言时序门禁自测：裸 screenshot 捕获 / VisualAssert 放行 / CLI 退出码。

覆盖 TESTUI-2026-0001 的退化防护——一旦有人绕过 VisualAssert 裸截图，本门禁必须红。
"""

import pytest

from framework.gates import visual_timing

RAW_SRC = '''
import pytest

def test_bad_raw_page_screenshot(page):
    img = page.screenshot(path="x.png")
    assert img


def test_bad_locator_screenshot(page):
    card = page.get_by_role("group")
    png = card.screenshot()
    assert png


def helper_not_a_case(page):
    page.screenshot()  # 非 test_ 函数，仍会被扫到但归到 helper
'''

CLEAN_SRC = '''
from tests.ui.pages.visual_assert import VisualAssert


def test_good_uses_visual_assert(page, flight_page):
    va = VisualAssert(page)
    va.assert_region(flight_page.get_mu5101_card(), "是否有豆腐块")
'''

NON_TEST_SRC = '''
def capture(page):
    page.screenshot()  # 不在 test_*.py 中，门禁不管
'''


@pytest.fixture
def tests_dir(tmp_path):
    d = tmp_path / "tests"
    d.mkdir()
    (d / "test_sample.py").write_text(RAW_SRC, encoding="utf-8")
    return d


def test_find_raw_screenshots_detects_page_and_locator(tests_dir):
    hits = visual_timing.find_raw_screenshots(tests_dir)
    joined = " ".join(hits)
    assert "test_bad_raw_page_screenshot" in joined, hits
    assert "test_bad_locator_screenshot" in joined, hits
    assert len(hits) == 3, hits  # 含 helper，只扫函数体不受函数名前缀限制


def test_evaluate_passes_when_only_visual_assert(tmp_path):
    d = tmp_path / "tests"
    d.mkdir()
    (d / "test_clean.py").write_text(CLEAN_SRC, encoding="utf-8")
    ok, problems = visual_timing.evaluate(d)
    assert ok, problems


def test_non_test_files_not_scanned(tmp_path):
    d = tmp_path / "tests"
    d.mkdir()
    (d / "helpers.py").write_text(NON_TEST_SRC, encoding="utf-8")
    ok, _ = visual_timing.evaluate(d)
    assert ok


def test_evaluate_blocks_and_links_rule(tests_dir):
    ok, problems = visual_timing.evaluate(tests_dir)
    assert not ok
    assert any("R-HL-005" in p for p in problems), problems
    assert any("TESTUI-2026-0001" in p for p in problems), problems


def test_main_exit_codes(tests_dir, capsys, tmp_path):
    assert visual_timing.main(["--tests-dir", str(tests_dir)]) == 1
    assert "BLOCK" in capsys.readouterr().err
    clean = tmp_path / "clean"
    clean.mkdir()
    (clean / "test_ok.py").write_text(CLEAN_SRC, encoding="utf-8")
    assert visual_timing.main(["--tests-dir", str(clean)]) == 0
    assert "PASS" in capsys.readouterr().out
