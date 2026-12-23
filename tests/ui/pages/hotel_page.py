# -*- coding: utf-8 -*-
"""酒店页 Page Object：搜索 → 预订（先查房型）→ 支付 → 入住 → 点评。

定位器全部基于 Flutter 语义树 aria-label（见 base_page 说明），
测试用例层禁止直接接触 locator。
"""
import re

from playwright.sync_api import Page, expect

from tests.ui.pages.base_page import BasePage

# Mock 造数固定酒店（上海）：外滩悦居 5 星/虹桥商务 4 星/浦东家庭 3 星
_HOTEL_LIST_TITLE = "酒店列表"
_HOTEL_GROUP = re.compile("外滩悦居")


class HotelPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self._search_btn = page.get_by_role("button", name="搜索酒店")
        self._pay_btn = page.get_by_role("button", name="支付")
        self._checkout_btn = page.get_by_role("button", name="入住")
        self._review_btn = page.get_by_role("button", name="点评")
        self._order_btn = (
            page.get_by_role("group", name=_HOTEL_GROUP)
            .get_by_role("button", name="预订")
        )

    def open(self):
        self.goto()
        self.switch_tab("酒店")

    def search(self):
        """默认城市上海搜索并等待酒店列表出现。"""
        self._search_btn.click()
        expect(self._sem(_HOTEL_LIST_TITLE).first).to_be_visible(
            timeout=15_000)

    def order_first(self):
        """预订列表第一家（外滩悦居），内部先查房型再下单。"""
        self._order_btn.click()
        self.expect_message("下单成功")

    def pay(self):
        self._pay_btn.click()
        self.expect_message("支付成功")

    def expect_pay_status(self, status: str):
        """断言支付结果提示含指定订单状态（dart 渲染「支付成功，状态：{status}」）。"""
        self.expect_message("支付成功，状态：{}".format(status))

    def checkout(self):
        """入住完成：CONFIRMED -> COMPLETED，随后出现点评按钮。"""
        self._checkout_btn.click()
        self.expect_message("入住完成")
        expect(self._review_btn).to_be_visible(timeout=15_000)

    def expect_checkout_status(self, status: str):
        """断言入住结果提示含指定订单状态（dart 渲染「入住完成，状态：{status}」）。"""
        self.expect_message("入住完成，状态：{}".format(status))

    def checkout_without_pay(self):
        """未支付直接入住，应被状态机拦截（异常用例）。"""
        self._checkout_btn.click()
        self.expect_message("订单状态不允许入住完成")

    def review(self):
        self._review_btn.click()
        self.expect_message("点评成功")

    def hotel_count_text(self) -> str:
        """返回酒店列表标题文本，如「酒店列表（3）」，供用例断言实际值。"""
        return self.label_text(_HOTEL_LIST_TITLE)
