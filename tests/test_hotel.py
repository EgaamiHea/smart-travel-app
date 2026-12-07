# -*- coding: utf-8 -*-
"""酒店域接口用例（契约：docs/api_hotel_contract.md）。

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
@pytest.mark.trace(contract="travel-v0.1", req="TC-1101")
def test_hotel_search_returns_rating_sorted(hotel_api):
    """TC-1101 P0 酒店搜索成功：返回上海酒店且按评分降序。"""
    status, body = hotel_api.search("上海", _future_date(10), _future_date(12))
    assert status == 200 and body["code"] == 0, "搜索应成功，实际 {}/{}".format(status, body)
    hotels = body["data"]
    assert len(hotels) == 3, "上海应有 3 家酒店，实际 {}".format(len(hotels))
    ratings = [h["rating"] for h in hotels]
    assert ratings == sorted(ratings, reverse=True), "默认应按评分降序，实际 {}".format(ratings)


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1102")
def test_hotel_create_pay_confirm_main_flow(hotel_api):
    """TC-1102 P0 主链路：下单→支付→确认，金额=单价×晚数。"""
    status, body = hotel_api.create_order(
        "H001", "H001-R01", _future_date(10), _future_date(12), "张三", MOBILE, rooms=1)
    assert status == 200 and body["code"] == 0, "下单应成功，实际 {}/{}".format(status, body)
    order_no = body["data"]["order_no"]
    assert body["data"]["total_amount"] == 880 * 2, "金额应为 880×2 晚"
    assert body["data"]["status"] == "PENDING_PAYMENT"

    status, body = hotel_api.pay(order_no)
    assert status == 200 and body["code"] == 0, "支付应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "CONFIRMED"
    assert body["data"]["confirm_no"].startswith("CF-")

    status, body = hotel_api.order_detail(order_no)
    assert body["data"]["status"] == "CONFIRMED"


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1103")
def test_hotel_cancel_full_refund_before_24h(hotel_api):
    """TC-1103 P0 退订：入住前 24h 以上全额退款。"""
    _, body = hotel_api.create_order("H001", "H001-R01", _future_date(10), _future_date(12), "张三", MOBILE)
    order_no = body["data"]["order_no"]
    total = body["data"]["total_amount"]
    hotel_api.pay(order_no)

    status, body = hotel_api.cancel(order_no)
    assert status == 200 and body["code"] == 0, "退订应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "CANCELLED"
    assert body["data"]["refund_amount"] == total, "入住前 24h 以上应全额退款"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1104")
def test_hotel_search_checkout_not_after_checkin(hotel_api):
    """TC-1104 P1 check_out 不晚于 check_in 返回 1001。"""
    status, body = hotel_api.search("上海", _future_date(12), _future_date(10))
    assert status == 400 and body["code"] == 1001, "日期非法应报 1001，实际 {}/{}".format(status, body)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1105")
def test_hotel_create_order_room_stock_exhausted(hotel_api):
    """TC-1105 P1 房型库存不足（H003 库存 12，连续预订至超售）返回 1103。"""
    check_in, check_out = _future_date(10), _future_date(11)
    hotel_api.create_order("H003", "H003-R01", check_in, check_out, "张三", MOBILE, rooms=5)
    hotel_api.create_order("H003", "H003-R01", check_in, check_out, "李四", MOBILE, rooms=5)
    status, body = hotel_api.create_order("H003", "H003-R01", check_in, check_out, "王五", MOBILE, rooms=5)
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 1103, "业务码应 1103，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1106")
def test_hotel_search_filter_by_star(hotel_api):
    """TC-1106 P1 星级过滤：FIVE 只返回五星酒店。"""
    status, body = hotel_api.search("上海", _future_date(10), _future_date(12), star="FIVE")
    hotels = body["data"]
    assert len(hotels) == 1, "五星酒店应仅 1 家，实际 {}".format(len(hotels))
    assert hotels[0]["hotel_id"] == "H001"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1107")
def test_hotel_review_rejected_when_not_completed(hotel_api):
    """TC-1107 P1 非 COMPLETED 订单点评返回 409/2002。"""
    _, body = hotel_api.create_order("H001", "H001-R01", _future_date(10), _future_date(12), "张三", MOBILE)
    order_no = body["data"]["order_no"]
    hotel_api.pay(order_no)

    status, body = hotel_api.review(order_no, 5, "很好")
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 2002, "业务码应 2002，实际 {}".format(body["code"])
