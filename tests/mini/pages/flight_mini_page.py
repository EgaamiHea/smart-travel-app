# -*- coding: utf-8 -*-
"""机票页 PO：selector 只在本类出现，用例层零定位器（hard-limits 第 1 条）。

selector 来源：miniapp/pages/flight/flight.wxml（经 minium 活元素树核实）：
  #btn-search            搜索按钮
  #flight-count          结果条数文案「航班列表（N）」
  #flight-seats-{航班号}  余票文案「余票 N」
  #order-btn-{航班号}     下单按钮（售罄时文案「售罄」、class 含 btn-disabled）
  #flight-message        顶部提示 toast
业务事实来源：docs/api_flight_contract.md v0.2 + backend/store.py 基线造数。
"""
from tests.mini.pages.base_mini_page import BaseMiniPage

# 页面路由
FLIGHT_PAGE = "/pages/flight/flight"

# selector 常量（唯一定义处）
BTN_SEARCH = "#btn-search"
FLIGHT_COUNT = "#flight-count"
FLIGHT_SEATS = "#flight-seats-{}"
ORDER_BTN = "#order-btn-{}"
FLIGHT_MESSAGE = "#flight-message"

# 业务事实（契约/造数，非用例臆造）
SOLD_OUT_FLIGHT = "CA1832"       # 基线经济舱余票 0
AVAILABLE_FLIGHT = "MU5101"      # 基线经济舱余票 50
SOLD_OUT_MARK = "售罄"            # flight.wxml:65 售罄态文案
BTN_DISABLED_CLASS = "btn-disabled"  # flight.wxml:62 售罄态样式


class FlightMiniPage(BaseMiniPage):
    def open(self):
        self.goto(FLIGHT_PAGE)

    def search(self):
        """点搜索并等结果条数文案出现（get_element 内置等待，不 sleep）。"""
        self.tap(BTN_SEARCH)
        self.find(FLIGHT_COUNT)  # 等列表渲染完成

    def count_text(self):
        return self.text_of(FLIGHT_COUNT)

    def seats_text(self, flight_no):
        return self.text_of(FLIGHT_SEATS.format(flight_no))

    def order_btn_text(self, flight_no):
        return self.text_of(ORDER_BTN.format(flight_no))

    def order_btn_classes(self, flight_no):
        return self.classes_of(ORDER_BTN.format(flight_no))

    def tap_order(self, flight_no):
        """点某航班的下单按钮（D-01 场景：售罄航班本不应可点/可跳转）。"""
        self.tap(ORDER_BTN.format(flight_no))

    def goto_order_create(self, flight_no):
        """点可订航班的下单按钮并等路由切到填写订单页（供 D-02 链路编排）。"""
        self.tap_order(flight_no)
        self.app.wait_for_page("pages/order-create/order-create", max_timeout=self.timeout_s)

    # ── 断言方法（expect_ 前缀，封装验证逻辑）──────────────
    def expect_sold_out(self, flight_no):
        """断言该航班呈售罄态：文案「售罄」或 class 含 btn-disabled，二者其一。"""
        text = self.order_btn_text(flight_no)
        classes = self.order_btn_classes(flight_no)
        is_sold = (text == SOLD_OUT_MARK) or (BTN_DISABLED_CLASS in classes)
        assert is_sold, "航班 {} 应呈售罄态（文案「{}」或 class 含「{}」），实际 文案={!r} class={}".format(
            flight_no, SOLD_OUT_MARK, BTN_DISABLED_CLASS, text, classes
        )

    def expect_orderable(self, flight_no):
        """断言该航班可下单：文案以「订」开头且非禁用态。"""
        text = self.order_btn_text(flight_no)
        classes = self.order_btn_classes(flight_no)
        assert text.startswith("订") and BTN_DISABLED_CLASS not in classes, \
            "航班 {} 应可下单，实际 文案={!r} class={}".format(flight_no, text, classes)
