# -*- coding: utf-8 -*-
"""AI 助手页 Page Object：自然语言行程规划（DeepSeek 代理 / mock 双模式）。

定位器全部基于 Flutter 语义树 aria-label（见 base_page 说明），
测试用例层禁止直接接触 locator。
"""
from playwright.sync_api import Page, expect

from tests.ui.pages.base_page import BasePage

# mock 模式（未配 key）上海行程模板固定 3 天
_ITINERARY_FIRST_DAY = "第一天"


class AiPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self._query_box = page.get_by_role("textbox", name="旅行需求")
        self._plan_btn = page.get_by_role("button", name="生成行程")
        self._mode_badge = page.get_by_role("checkbox", name="模式：mock")

    def open(self):
        self.goto()
        self.switch_tab("AI 助手")

    def plan(self):
        """默认需求（上海 3 天）生成行程并等待首日行程出现。"""
        self._plan_btn.click()
        expect(self._sem(_ITINERARY_FIRST_DAY).first).to_be_visible(
            timeout=30_000)

    def expect_day(self, day_text):
        """断言指定天数的行程卡片可见（如「第三天」）。"""
        expect(self._sem(day_text).first).to_be_visible(timeout=15_000)

    def plan_with_empty_query(self):
        """清空需求后生成，应被参数校验拦截（异常用例）。

        Flutter 语义输入框 fill("") 清空不生效，用键盘全选删除模拟真实清空
        （全选键随平台：macOS Meta+a / Linux CI Control+a）。
        """
        self._query_box.click()
        self.page.keyboard.press(self._SELECT_ALL)
        self.page.keyboard.press("Backspace")
        self._plan_btn.click()
        self.expect_error("query 必填")

    def mode_text(self) -> str:
        """返回模式徽标文本（mock/llm），供用例断言实际值。"""
        return (self._mode_badge.get_attribute("aria-label")
                or self._mode_badge.inner_text() or "").strip()
