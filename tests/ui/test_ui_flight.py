# -*- coding: utf-8 -*-
"""机票页 UI 用例（被测对象：Flutter Web 语义树；PO 分层见 pages/flight_page.py）。

用例层零 locator：所有定位与可见性断言收敛在 Page Object 内（hard-limits 硬约束）。
"""
import pytest

from pages.flight_page import FlightPage

pytestmark = pytest.mark.domain("travel-booking")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1501")
def test_flight_search_default_route_shows_list(page):
    """TC-1501 机票搜索_默认上海北京_展示航班列表 (P0)。

    前置：Mock 造数含上海→北京 2 条航线（MU5101/CA1832）。
    断言：列表标题「航班列表（2）」，且 MU5101 卡片可见。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    actual = flight_page.flight_count_text()
    assert actual == "航班列表（2）", \
        "航班列表标题应为「航班列表（2）」，实际 {}".format(actual)
    flight_page.expect_mu5101_card()


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1502")
def test_flight_order_pay_refund_full_chain(page):
    """TC-1502 机票下单支付退票_全链路_状态流转正确 (P0)。

    前置：Mock 造数 MU5101 经济舱有票（680 元），账户余额充足。
    断言：下单成功 → 支付成功 ISSUED → 退票成功（退款 544 = 680×0.8）。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    flight_page.order_mu5101()
    flight_page.pay()
    flight_page.refund()
    actual = flight_page.flight_count_text()
    assert actual == "航班列表（2）", \
        "全链路完成后航班列表应仍展示 2 条，实际 {}".format(actual)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1503")
def test_flight_order_invalid_id_card_blocked(page):
    """TC-1503 机票下单_证件号非法_参数校验拦截 (P1)。

    前置：乘机人证件号改为非法值（"123"）。
    断言：下单失败，提示「证件号格式错误」。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    flight_page.fill_id_card("123")
    flight_page.click_order_mu5101()
    flight_page.expect_error("证件号格式错误")
