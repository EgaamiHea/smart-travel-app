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
