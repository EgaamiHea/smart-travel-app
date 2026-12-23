# -*- coding: utf-8 -*-
"""酒店页 UI 用例（PO 分层见 pages/hotel_page.py；用例层零 locator）。"""
import pytest

from tests.ui.pages.hotel_page import HotelPage

pytestmark = pytest.mark.domain("travel-booking")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1511")
def test_hotel_search_default_shanghai_shows_list(page):
    """TC-1511 酒店搜索_默认上海_展示酒店列表 (P0)。

    前置：Mock 造数含上海 3 家酒店（外滩悦居/虹桥商务/浦东家庭）。
    断言：列表标题「酒店列表（3）」。
    """
    hotel_page = HotelPage(page)
    hotel_page.open()
    hotel_page.search()
    actual = hotel_page.hotel_count_text()
    assert actual == "酒店列表（3）", \
        "酒店列表标题应为「酒店列表（3）」，实际 {}".format(actual)


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1512")
def test_hotel_order_pay_checkout_review_full_chain(page):
    """TC-1512 酒店预订支付入住点评_全链路_状态流转正确 (P0)。

    前置：外滩悦居房型有库存，账户余额充足。
    断言：下单成功（先查房型）→ 支付 CONFIRMED → 入住 COMPLETED → 点评成功。
    """
    hotel_page = HotelPage(page)
    hotel_page.open()
    hotel_page.search()
    hotel_page.order_first()
    hotel_page.pay()
    hotel_page.expect_pay_status("CONFIRMED")
    hotel_page.checkout()
    hotel_page.expect_checkout_status("COMPLETED")
    hotel_page.review()
    actual = hotel_page.hotel_count_text()
    assert actual == "酒店列表（3）", \
        "全链路完成后酒店列表应仍展示 3 家，实际 {}".format(actual)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1513")
def test_hotel_checkout_without_pay_blocked(page):
    """TC-1513 酒店入住_未支付订单_状态机拦截 (P1)。

    前置：仅下单（PENDING_PAYMENT），不支付。
    断言：点「入住」被拦截，提示「订单状态不允许入住完成」。
    """
    hotel_page = HotelPage(page)
    hotel_page.open()
    hotel_page.search()
    hotel_page.order_first()
    hotel_page.checkout_without_pay()
