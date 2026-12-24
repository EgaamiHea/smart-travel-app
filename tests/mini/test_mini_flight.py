# -*- coding: utf-8 -*-
"""小程序机票主链路 E2E（minium）——缺陷带练用例。

13 列元数据：ID | 模块 | 优先级 | 用例名称 | 接口/页面 | 前置条件 |
路由 | 触发 | 观测点 | 数据 | 断言 | 预期结果 | 实际结果

设计口径（与面试讲述一致）：
- 断言写"应有行为"（契约/方案为准），不写"当前实现"，故缺陷未修时用例应 RED；
  反向验证＝改被测前端源码令其转绿，再还原令其复红，证明用例真能捕获该缺陷。
- 定位器只在 pages_mp/，用例层零 selector（hard-limits 1）；等待走 minium 内置
  get_element/wait_for，无裸 sleep（hard-limits 2）；地址/端口走 .env（hard-limits 3）；
  每条前置 reset 造数保幂等（hard-limits 4，见 conftest._reset_mini）。
"""
import pytest

from tests.mini.pages.flight_mini_page import FlightMiniPage, SOLD_OUT_FLIGHT, AVAILABLE_FLIGHT
from tests.mini.pages.order_create_mini_page import OrderCreateMiniPage
from tests.mini.pages.order_detail_mini_page import (
    OrderDetailMiniPage, LABEL_PENDING, LABEL_ISSUED,
)

# 合成数据，非真实 PII
NAME = "张三"
MOBILE = "13800001111"
ID_CARD_15 = "310101900101123"   # 15 位老证件号：契约仅收 18 位，端上应拦截

pytestmark = [
    pytest.mark.mini,
    pytest.mark.domain("travel-booking"),
]


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1606")
def test_mini_flight_soldout_cannot_order(mini_app):
    """TC-1606(D-01) P0：余票 0 的 CA1832 在机票页应呈售罄态、下单按钮不可用。

    根因见 miniapp/pages/flight/flight.js:81 `soldOut: c.seats_left < 0`（应 <=0）：
    seats_left==0 时被算成非售罄，按钮仍是「订 …」可点。未修前本用例应 RED。
    """
    page = FlightMiniPage(mini_app)
    page.open()
    page.search()
    page.expect_sold_out(SOLD_OUT_FLIGHT)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1607")
def test_mini_order_rejects_15_digit_id_without_request(mini_app):
    """TC-1607(D-02) P1：15 位证件号应被端上校验拦截，不得发出下单请求。

    断言打在"请求次数"而非提示文案（方案要求）：根因见 utils/validate.js 的
    ID_CARD_RE 放行 15 位，导致"端上放行、后端拒绝"的体验断层。未修前应 RED。
    """
    flight = FlightMiniPage(mini_app)
    flight.open()
    flight.search()
    flight.goto_order_create(AVAILABLE_FLIGHT)

    order = OrderCreateMiniPage(mini_app)
    order.clear_req_log()
    order.fill_passenger(NAME, ID_CARD_15, MOBILE)
    order.submit()
    # 无 sleep 门控：等提交落到可见反馈（此时若发过请求，reqLog 必已写入）
    assert order.wait_submit_settled(), "提交后应出现校验/下单反馈，实际 #oc-message 始终为空"
    count = order.orders_request_count()
    assert count == 0, (
        "15 位证件号应被端上拦截、发出 0 次下单请求，实际 {} 次"
        "（前端校验形同虚设，请求已打到后端）".format(count)
    )


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1608")
def test_mini_pay_failure_must_not_show_issued(mini_app, flight_api, admin_api):
    """TC-1608(D-04/#7) P1：余额不足导致支付失败后，订单详情页不得显示「已出票」。

    断言写应有行为：契约成功路径「支付→ISSUED」反推失败必保持「待支付」并回滚。
    根因 order-detail.js:77 pay() 发请求前就把界面乐观置 ISSUED，payByBalance()
    失败分支只写提示、不回滚也不 load()。缺陷未修前应 RED。
    """
    TICKET_TOTAL = 680  # MU5101 ECONOMY 基线价（造数事实，见 flight PO）
    admin_api.set_balance(TICKET_TOTAL - 1)  # 679 < 680 → 支付必被后端拒（code 3001）
    status, body = flight_api.create_order(
        "MU5101", "ECONOMY",
        [{"name": "张三", "id_card": "310101199001011234"}], "13800000000")
    assert status == 200 and body["code"] == 0, "造待支付订单失败: {}".format(body)
    order_no = body["data"]["order_no"]

    page = OrderDetailMiniPage(mini_app)
    page.open(order_no)
    assert page.wait_status(LABEL_PENDING), (
        "支付前订单详情应显示「待支付」，实际 {}".format(page.status_label()))

    page.run_balance_pay()
    assert page.wait_pay_settled(), "支付后应出现结果提示，实际 #od-message 始终为空"

    shown = page.status_label()
    _, detail = flight_api.detail(order_no)
    backend = detail["data"]["status"]
    assert shown != LABEL_ISSUED, (
        "支付失败后界面不得显示「已出票」：界面 statusLabel={}、后端 status={}；"
        "根因 order-detail.js:77 pay() 乐观置 ISSUED 且失败分支未回滚".format(shown, backend)
    )
