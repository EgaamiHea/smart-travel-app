# -*- coding: utf-8 -*-
"""订单详情页 Page Object（minium）。

selector 来自 miniapp/pages/order-detail/order-detail.wxml（经活元素树核实）：
  #od-status   状态文案 {{statusLabel}}（待支付/已出票/已退票…），常驻非 wx:if
  #od-message  底部 toast {{message}}（支付/退票结果文案），常驻
  #btn-pay     「去支付」按钮 bindtap="pay"（在 #od-actions 内，wx:if="{{order}}"）
用例层禁止出现这些定位器（hard-limits 第 1 条），一律经本类方法暴露。
业务事实来源：miniapp/utils/format.js STATUS_LABEL + docs/api_flight_contract.md。
"""
from tests.mini.pages.base_mini_page import BaseMiniPage

ORDER_DETAIL_PAGE = "/pages/order-detail/order-detail"

STATUS = "#od-status"
MESSAGE = "#od-message"
BTN_PAY = "#btn-pay"
ESTIMATE = "#od-estimate"  # 仅 order.status==='ISSUED' 时渲染（wxml L18 wx:if），内容 fmtYuan(total×REFUND_RATE)

# utils/format.js STATUS_LABEL 映射：断言打在「应有的业务文案」上，非实现细节
LABEL_PENDING = "待支付"   # PENDING_PAYMENT
LABEL_ISSUED = "已出票"    # ISSUED


class OrderDetailMiniPage(BaseMiniPage):
    def open(self, order_no):
        """按订单号直达详情页并等状态元素挂载（relaunch 绕冷启动栈限制）。"""
        self.app.relaunch("{}?order_no={}".format(ORDER_DETAIL_PAGE, order_no))
        self.app.wait_for_page("pages/order-detail/order-detail", max_timeout=self.timeout_s)
        self.find(STATUS)  # od-status 常驻，等其渲染出来即可

    def status_label(self):
        """读当前状态文案（#od-status 常驻，短超时取文本，取不到视作空串）。"""
        el = self.page().get_element(STATUS, max_timeout=1)
        return (el.inner_text or "") if el else ""

    def message_text(self):
        el = self.page().get_element(MESSAGE, max_timeout=1)
        return (el.inner_text or "") if el else ""

    def wait_status(self, label):
        """轮询等状态文案变为 label（覆盖 onLoad 异步 load 的时序，无 sleep）。"""
        return self.page().wait_for(
            lambda: self.status_label() == label, max_timeout=self.timeout_s)

    def run_balance_pay(self):
        """忠实复现「点支付 → 选『余额支付』 → 后端拒绝」这条码路径。

        点 #btn-pay 触发 pay()：它在发请求前就把界面乐观置 ISSUED
        （order-detail.js:77），随后弹原生 actionSheet。模拟器里 minium 点不到
        原生弹窗项，而选「余额支付」等价于调用 payByBalance()，故驱动 pay() +
        payByBalance() 两个真实页面方法，复现失败分支不回滚。
        """
        self.call_page_method("pay")
        self.call_page_method("payByBalance")

    def wait_pay_settled(self):
        """等支付落到结果文案（#od-message 非空）；失败分支会写 code=3001 提示。"""
        return self.page().wait_for(
            lambda: bool((self.message_text() or "").strip()), max_timeout=self.timeout_s)

    def wait_estimate(self):
        """等预估行（#od-estimate）渲染出数字（仅 ISSUED 后出现，无 sleep）。"""
        return self.page().wait_for(
            lambda: self.estimate_amount() is not None, max_timeout=self.timeout_s)

    def estimate_amount(self):
        """读退款预估金额（#od-estimate 文本形如 '¥612'，取数字部分）；未渲染返回 None。"""
        el = self.page().get_element(ESTIMATE, max_timeout=1)
        txt = (el.inner_text or "") if el else ""
        digits = "".join(c for c in txt if c.isdigit())
        return int(digits) if digits else None
