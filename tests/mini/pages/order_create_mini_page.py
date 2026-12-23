# -*- coding: utf-8 -*-
"""填写订单页 Page Object（minium）。

selector 均来自 miniapp/pages/order-create/order-create.wxml，经活元素树核实：
  #p-name / #p-id-card(maxlength=18) / #p-mobile / #btn-submit-order / #oc-message
用例层禁止出现这些定位器（hard-limits 第 1 条），一律经本类方法暴露。
"""
from tests.mini.pages.base_mini_page import BaseMiniPage

ORDER_CREATE_PAGE = "/pages/order-create/order-create"

INPUT_NAME = "#p-name"
INPUT_ID_CARD = "#p-id-card"
INPUT_MOBILE = "#p-mobile"
BTN_SUBMIT = "#btn-submit-order"
MESSAGE = "#oc-message"

# 下单接口路径（端上拦截类断言的观测对象，来自 api/flight.js PATH.ORDERS）
ORDERS_PATH = "/api/flight/orders"


class OrderCreateMiniPage(BaseMiniPage):
    def open(self):
        self.goto(ORDER_CREATE_PAGE)

    def fill_passenger(self, name, id_card, mobile):
        """填乘机人三要素。input 会触发 bindinput，覆盖 onLoad 的默认预填值。"""
        self.set_field(INPUT_NAME, name)
        self.set_field(INPUT_ID_CARD, id_card)
        self.set_field(INPUT_MOBILE, mobile)

    def submit(self):
        self.tap(BTN_SUBMIT)

    def message_text(self):
        return self.text_of(MESSAGE)

    def wait_submit_settled(self):
        """等提交落到可见反馈（#oc-message 非空）——用 minium page.wait_for 轮询。

        两种结局都会把 #oc-message 写非空：端上拦截→同步写校验错；
        端上放行→后端往返后写错（此时 reqLog 已落笔）。故以“提示非空”为门控
        即可无 sleep、无竞态地拿到最终请求数（request.js 的 pushLog 先于回调 setData）。
        """
        return self.page().wait_for(
            lambda: bool((self.page().get_element(MESSAGE, max_timeout=1).inner_text or "").strip()),
            max_timeout=self.timeout_s,
        )

    def orders_request_count(self):
        """本次提交真正发出的下单请求次数（端上应拦截则应为 0）。"""
        return self.req_count(ORDERS_PATH)
