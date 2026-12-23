# -*- coding: utf-8 -*-
"""AI 助手页 UI 用例（PO 分层见 pages/ai_page.py；用例层零 locator）。

LLM 供应商为 DeepSeek（后端代理）。自动化测试环境约定：backend 以 mock 模式
启动（不注入 DEEPSEEK_API_KEY），断言确定性模板输出；llm 模式仅演示用。
"""
import pytest

from tests.ui.pages.ai_page import AiPage

pytestmark = pytest.mark.domain("travel-booking")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1531")
def test_ai_plan_mock_mode_generates_itinerary(page):
    """TC-1531 AI助手_mock模式_生成行程 (P0)。

    前置：backend 以 mock 模式启动（不注入 DEEPSEEK_API_KEY），默认需求上海 3 天。
    断言：模式徽标「模式：mock」，首尾两日行程卡片可见。
    """
    ai_page = AiPage(page)
    ai_page.open()
    ai_page.plan()
    actual = ai_page.mode_text()
    assert actual == "模式：mock", \
        "未配 DEEPSEEK_API_KEY 时模式应为 mock，实际 {}".format(actual)
    ai_page.expect_day("第三天")


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1532")
def test_ai_plan_empty_query_blocked(page):
    """TC-1532 AI助手_需求为空_参数校验拦截 (P1)。

    前置：清空「旅行需求」输入框。
    断言：提示「query 必填」，无行程卡片生成。
    """
    ai_page = AiPage(page)
    ai_page.open()
    ai_page.plan_with_empty_query()
