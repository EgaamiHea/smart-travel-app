# -*- coding: utf-8 -*-
"""机票页 Page Object：搜索航班 → 比价列表 → 下单支付 → 退票。

定位器全部基于 Flutter 语义树 aria-label（见 base_page 说明），
测试用例层禁止直接接触 locator。
"""
from playwright.sync_api import Page, expect
import re

from tests.ui.pages.base_page import BasePage

# Mock 造数固定航线（上海→北京）：MU5101 经济舱有票，CA1832 余票为 0
_FLIGHT_LIST_TITLE = "航班列表"
_CABIN_BTN_MU5101 = "订 ECONOMY ¥680"
_CABIN_BTN_CA1832 = "订 ECONOMY ¥590"  # CA1832 经济舱余票 0（store seed），售罄应有 gate 禁用


class FlightPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self._dep_box = page.get_by_role("textbox", name="出发城市")
        self._arr_box = page.get_by_role("textbox", name="到达城市")
        self._date_box = page.get_by_role("textbox", name="出发日期")
        self._id_card_box = page.get_by_role("textbox", name="乘机人证件号")
        self._search_btn = page.get_by_role("button", name="搜索航班")
        self._pay_btn = page.get_by_role("button", name="支付")
        self._refund_btn = page.get_by_role("button", name="退票")

    def open(self):
        """进入机票页（应用默认 Tab 即机票）。"""
        self.goto()

    def search(self):
        """点击搜索并等待航班列表出现。"""
        self._search_btn.click()
        expect(self._sem(_FLIGHT_LIST_TITLE).first).to_be_visible(
            timeout=15_000)

    def search_with(self, dep_city, arr_city, date):
        """按指定城市对与日期搜索。"""
        self._set_field(self._dep_box, dep_city)
        self._set_field(self._arr_box, arr_city)
        self._set_field(self._date_box, date)
        self.search()

    def search_no_result_route(self, dep_city, arr_city, date):
        """搜索无航班的城市对（不等待列表标题，空状态由调用方断言）。"""
        self._set_field(self._dep_box, dep_city)
        self._set_field(self._arr_box, arr_city)
        self._set_field(self._date_box, date)
        self._search_btn.click()

    def fill_id_card(self, id_card):
        """修改乘机人证件号（键盘方案，fill 对 Flutter 语义输入框会偶发丢值）。"""
        self._set_field(self._id_card_box, id_card)

    def click_order_mu5101(self):
        """仅点击 MU5101 经济舱订舱按钮（不等待结果，供异常用例断言拦截提示）。"""
        self.page.get_by_role("button", name=_CABIN_BTN_MU5101).click()

    def order_mu5101(self):
        """下单 MU5101 经济舱（唯一有票舱位按钮）并等待下单成功。"""
        self.click_order_mu5101()
        self.expect_message("下单成功")

    def expect_mu5101_card(self):
        """断言 MU5101 航班卡片可见。"""
        expect(self._sem("MU5101").first).to_be_visible(
            timeout=15_000)

    def expect_ca1832_order_disabled(self):
        """断言售罄航班 CA1832（余票 0）的下单按钮处于禁用态（应有行为：不可下单）。

        Flutter flight_page.dart:149 对每个舱位无条件 `onPressed: () => _order(...)`，
        无 seats_left gate，故售罄航班按钮仍可点——未修前本断言 RED。
        定位器留 PO（hard-limits 1），断言封装在 expect_ 方法（PO 规范）。
        """
        btn = self.page.get_by_role("button", name=_CABIN_BTN_CA1832)
        expect(btn).to_be_visible(timeout=15_000)  # 先确保渲染出来（区分"未找到" vs "仍可点"）
        expect(btn).to_be_disabled(timeout=5_000)

    def get_mu5101_card(self):
        """返回 MU5101 卡片区域 Locator，供视觉断言截图使用。"""
        return self.page.get_by_role("group", name=re.compile("MU5101"))

    def pay(self):
        self._pay_btn.click()
        self.expect_message("支付成功")

    def expect_pay_status(self, status: str):
        """断言支付结果提示含指定订单状态（dart 渲染「支付成功，状态：{status}」）。"""
        self.expect_message("支付成功，状态：{}".format(status))

    def refund(self):
        self._refund_btn.click()
        self.expect_message("退票成功")

    def expect_refund_amount(self, amount: int):
        """断言退票结果提示含指定退款金额（dart 渲染「退票成功，退款：{amount} 元」）。"""
        self.expect_message("退票成功，退款：{} 元".format(amount))

    def flight_count_text(self) -> str:
        """返回航班列表标题文本，如「航班列表（2）」，供用例断言实际值。"""
        return self.label_text(_FLIGHT_LIST_TITLE)
