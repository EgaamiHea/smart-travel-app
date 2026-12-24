# -*- coding: utf-8 -*-
"""门票页 Page Object：搜索 → 购买出票 → 支付 → 退款。

定位器全部基于 Flutter 语义树 aria-label（见 base_page 说明），
测试用例层禁止直接接触 locator。
"""
import re

from playwright.sync_api import Page, expect

from tests.ui.pages.base_page import BasePage

# Mock 造数固定门票（上海）：迪士尼 575/夜游一日游 158/马戏城 280
_TICKET_LIST_TITLE = "门票列表"
_TICKET_GROUP = re.compile("上海迪士尼")


class TicketPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self._date_box = page.get_by_role("textbox", name="游玩日期")
        self._search_btn = page.get_by_role("button", name="搜索门票")
        self._pay_btn = page.get_by_role("button", name="支付")
        self._refund_btn = page.get_by_role("button", name="退款")
        self._buy_btn = (
            page.get_by_role("group", name=_TICKET_GROUP)
            .get_by_role("button", name="购买")
        )

    def open(self):
        self.goto()
        self.switch_tab("门票")

    def set_visit_date(self, date: str):
        """填写游玩日期（YYYY-MM-DD）。

        dart 默认日期为写死日历值，用例须显式传动态未来日期，
        否则越过 backend 全额退款阈值后退化为部分退款、断言必挂。
        """
        self._set_field(self._date_box, date)

    def search(self):
        """默认城市上海搜索并等待门票列表出现。"""
        self._search_btn.click()
        expect(self._sem(_TICKET_LIST_TITLE).first).to_be_visible(
            timeout=15_000)

    def buy_first(self):
        """购买列表第一家（迪士尼）。"""
        self._buy_btn.click()
        self.expect_message("下单成功")

    def expect_order_total(self, amount: int):
        """断言下单结果提示含指定总价（dart 渲染「下单成功：…，总价 {amount} 元」）。"""
        self.expect_message("总价 {} 元".format(amount))

    def pay(self):
        self._pay_btn.click()
        self.expect_message("支付成功")

    def expect_pay_status(self, status: str):
        """断言支付结果提示含指定订单状态（dart 渲染「支付成功，状态：{status}」）。"""
        self.expect_message("支付成功，状态：{}".format(status))

    def refund(self):
        self._refund_btn.click()
        self.expect_message("退款成功")

    def expect_refund_amount(self, amount: int):
        """断言退款结果提示含指定退款金额（dart 渲染「退款成功：{amount} 元」）。"""
        self.expect_message("退款成功：{} 元".format(amount))

    def ticket_count_text(self) -> str:
        """返回门票列表标题文本，如「门票列表（3）」，供用例断言实际值。"""
        return self.label_text(_TICKET_LIST_TITLE)
