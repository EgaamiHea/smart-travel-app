# -*- coding: utf-8 -*-
"""门票玩乐域接口用例（契约：docs/api_ticket_contract.md）。

13 列元数据：ID | 模块 | 优先级 | 用例名称 | 接口名称 | 前置条件 |
请求URL | 请求方法 | 请求头 | 请求参数类型 | 请求参数 | 预期结果 | 实际结果
"""
from datetime import datetime, timedelta

import pytest

MOBILE = "13800138000"

pytestmark = pytest.mark.domain("travel-booking")


def _future_date(days):
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1201")
def test_ticket_search_returns_products(ticket_api):
    """TC-1201 P0 商品搜索成功：上海返回 3 个商品。"""
    status, body = ticket_api.search("上海")
    assert status == 200 and body["code"] == 0, "搜索应成功，实际 {}/{}".format(status, body)
    assert len(body["data"]) == 3, "上海应有 3 个商品，实际 {}".format(len(body["data"]))


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1202")
def test_ticket_create_pay_issue_main_flow(ticket_api):
    """TC-1202 P0 主链路：下单→支付→出票，票码数量=数量。"""
    status, body = ticket_api.create_order("T001", _future_date(10), 2, "张三", MOBILE)
    assert status == 200 and body["code"] == 0, "下单应成功，实际 {}/{}".format(status, body)
    order_no = body["data"]["order_no"]
    assert body["data"]["total_amount"] == 575 * 2, "金额应为 575×2"
    assert body["data"]["status"] == "PENDING_PAYMENT"

    status, body = ticket_api.pay(order_no)
    assert status == 200 and body["code"] == 0, "支付应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "ISSUED"
    assert len(body["data"]["ticket_codes"]) == 2, "票码数量应等于购买数量"


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1203")
def test_ticket_refund_full_before_48h(ticket_api):
    """TC-1203 P0 退款：游玩日前 48h 以上全额退款。"""
    _, body = ticket_api.create_order("T001", _future_date(10), 2, "张三", MOBILE)
    order_no = body["data"]["order_no"]
    total = body["data"]["total_amount"]
    ticket_api.pay(order_no)

    status, body = ticket_api.refund(order_no)
    assert status == 200 and body["code"] == 0, "退款应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "REFUNDED"
    assert body["data"]["refund_amount"] == total, "游玩前 48h 以上应全额退款"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1204")
def test_ticket_create_order_quantity_exceeded(ticket_api):
    """TC-1204 P1 数量超上限（21）返回 1001。"""
    status, body = ticket_api.create_order("T001", _future_date(10), 21, "张三", MOBILE)
    assert status == 400 and body["code"] == 1001, "数量超限应报 1001，实际 {}/{}".format(status, body)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1205")
def test_ticket_create_order_product_not_found(ticket_api):
    """TC-1205 P1 商品不存在返回 404/1202。"""
    status, body = ticket_api.create_order("T999", _future_date(10), 1, "张三", MOBILE)
    assert status == 404, "HTTP 状态码应 404，实际 {}".format(status)
    assert body["code"] == 1202, "业务码应 1202，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1206")
def test_ticket_create_order_stock_exhausted(ticket_api, admin_api):
    """TC-1206 P1 库存不足（admin 造数将库存置 2，购买 3）返回 409/1203。"""
    admin_api.set_stock("T001", 2)
    status, body = ticket_api.create_order("T001", _future_date(10), 3, "张三", MOBILE)
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 1203, "业务码应 1203，实际 {}".format(body["code"])
