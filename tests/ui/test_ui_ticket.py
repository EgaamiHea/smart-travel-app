# -*- coding: utf-8 -*-
"""门票页 UI 用例（PO 分层见 pages/ticket_page.py；用例层零 locator）。"""
import pytest

from tests.ui.pages.ticket_page import TicketPage

pytestmark = pytest.mark.domain("travel-booking")

# 契约常量（docs/api_ticket_contract.md）：期望值用算式引用而非裸数字
TICKET_PRICE = 575   # 上海迪士尼门票单价
TICKET_QTY = 1       # 默认购买数量
TICKET_TOTAL = TICKET_PRICE * TICKET_QTY   # 下单总价 = 单价 × 数量
# 退款全额条件：游玩日 2026-12-21（dart 默认）距当前 ≥2 天 → refund_full（backend/ticket.py），退款=总价


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1521")
def test_ticket_search_default_shanghai_shows_list(page):
    """TC-1521 门票搜索_默认上海_展示门票列表 (P0)。

    前置：Mock 造数含上海 3 个门票商品（迪士尼/夜游一日游/马戏城）。
    断言：列表标题「门票列表（3）」。
    """
    ticket_page = TicketPage(page)
    ticket_page.open()
    ticket_page.search()
    actual = ticket_page.ticket_count_text()
    assert actual == "门票列表（3）", \
        "门票列表标题应为「门票列表（3）」，实际 {}".format(actual)


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1522")
def test_ticket_buy_pay_refund_full_chain(page):
    """TC-1522 门票购买支付退款_全链路_状态流转正确 (P0)。

    前置：迪士尼门票库存 500，账户余额充足。
    断言：下单成功（总价 575）→ 支付 ISSUED → 退款成功（575）。
    """
    ticket_page = TicketPage(page)
    ticket_page.open()
    ticket_page.search()
    ticket_page.buy_first()
    ticket_page.expect_order_total(TICKET_TOTAL)
    ticket_page.pay()
    ticket_page.expect_pay_status("ISSUED")
    ticket_page.refund()
    ticket_page.expect_refund_amount(TICKET_TOTAL)
    actual = ticket_page.ticket_count_text()
    assert actual == "门票列表（3）", \
        "全链路完成后门票列表应仍展示 3 个，实际 {}".format(actual)
