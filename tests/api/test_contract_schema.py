# -*- coding: utf-8 -*-
"""响应契约结构校验用例（机器可校验，补 A 类"无自动契约校验"缺口）。

ID 段 TC-1701+：契约结构校验专用。逐接口校验响应信封 {code,message,data} 与 data 结构
符合 JSON Schema——字段缺失 / 类型错 / 枚举越界都会被抓。
含 TC-1706 反例自测：故意用坏结构喂 schema，证明 schema 有"牙齿"，防止太松恒过的假绿。
"""
from jsonschema import Draft202012Validator

import pytest

from tests.api.contracts import schemas as S

pytestmark = pytest.mark.domain("travel-booking")

# 合成数据，非真实 PII；远未来日期防过期
PASSENGER = {"name": "张三", "id_card": "110101199001011234"}
MOBILE = "13800138000"
FLIGHT_NO = "MU5101"
CABIN = "ECONOMY"
ROUTE = ("上海", "北京", "2027-06-01")


def _assert_schema(instance, schema, ctx):
    """按 schema 校验；失败时打印字段路径与首条原因，便于定位。"""
    errors = sorted(
        Draft202012Validator(schema).iter_errors(instance),
        key=lambda e: list(e.absolute_path),
    )
    if errors:
        e = errors[0]
        path = "/".join(str(p) for p in e.absolute_path) or "<root>"
        pytest.fail("[契约结构不符] {} 路径 {}：{}".format(ctx, path, e.message))


def _assert_envelope_and_data(body, data_schema, ctx):
    assert isinstance(body, dict), "{} 响应体应为对象，实际 {}".format(ctx, type(body).__name__)
    _assert_schema(body, S.ENVELOPE_SCHEMA, ctx + ".envelope")
    assert body["code"] == 0, "{} 业务码应 0，实际 {}".format(ctx, body["code"])
    _assert_schema(body["data"], data_schema, ctx + ".data")


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1701")
def test_flight_search_response_matches_contract(flight_api):
    """TC-1701 机票搜索响应结构符合契约。"""
    status, body = flight_api.search(*ROUTE)
    assert status == 200, "HTTP 应 200，实际 {}".format(status)
    _assert_envelope_and_data(body, S.FLIGHT_SEARCH_SCHEMA, "flight/search")
    assert len(body["data"]) >= 1, "命中航班不应为空（防空数组恒过 schema 的假绿）"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1702")
def test_flight_order_lifecycle_response_schemas(flight_api):
    """TC-1702 下单→支付→详情→退票 各响应结构符合契约。"""
    st, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    assert st == 200, "下单应 200，实际 {} {}".format(st, body)
    _assert_envelope_and_data(body, S.FLIGHT_ORDER_CREATE_SCHEMA, "flight/order.create")
    order_no = body["data"]["order_no"]

    st, body = flight_api.pay(order_no)
    assert st == 200, "支付应 200，实际 {} {}".format(st, body)
    _assert_envelope_and_data(body, S.FLIGHT_PAY_SCHEMA, "flight/order.pay")

    st, body = flight_api.detail(order_no)
    assert st == 200, "详情应 200，实际 {} {}".format(st, body)
    _assert_envelope_and_data(body, S.FLIGHT_DETAIL_SCHEMA, "flight/order.detail")

    st, body = flight_api.refund(order_no)
    assert st == 200, "退票应 200，实际 {} {}".format(st, body)
    _assert_envelope_and_data(body, S.FLIGHT_REFUND_SCHEMA, "flight/order.refund")


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1703")
def test_hotel_search_response_matches_contract(hotel_api):
    """TC-1703 酒店搜索响应结构符合契约。"""
    st, body = hotel_api.search("上海", "2027-06-01", "2027-06-02")
    assert st == 200, "酒店搜索应 200，实际 {}".format(st)
    _assert_envelope_and_data(body, S.HOTEL_SEARCH_SCHEMA, "hotel/search")
    assert len(body["data"]) >= 1, "命中酒店不应为空"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1704")
def test_ticket_search_response_matches_contract(ticket_api):
    """TC-1704 门票搜索响应结构符合契约。"""
    st, body = ticket_api.search("上海")
    assert st == 200, "门票搜索应 200，实际 {}".format(st)
    _assert_envelope_and_data(body, S.TICKET_SEARCH_SCHEMA, "ticket/search")
    assert len(body["data"]) >= 1, "命中门票不应为空"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1705")
def test_invalid_request_returns_error_envelope(flight_api):
    """TC-1705 非法请求返回错误信封：code 非 0、data 为 null。"""
    st, body = flight_api.search(dep_city="上海", arr_city="北京")  # 缺 dep_date
    assert st == 400, "缺必填应 400，实际 {}".format(st)
    _assert_schema(body, S.ERROR_BODY_SCHEMA, "flight/search.error")
    assert body["code"] == 1001, "错误码应 1001，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1706")
def test_flight_search_schema_rejects_bad_structure():
    """TC-1706 反例自测：缺必填 / 枚举越界 / 类型错必须被 schema 拒绝（证明 schema 有效）。"""
    bad_missing = [{"flight_no": "MU5101"}]  # 缺 airline/cabins 等
    bad_enum = [{
        "flight_no": "X", "airline": "A", "dep_airport": "d", "arr_airport": "a",
        "dep_time": "08:00", "arr_time": "10:00", "aircraft": "A320",
        "cabins": [{"cabin": "PREMIUM", "price": 1, "seats_left": 1}],  # 舱位枚举越界
    }]
    bad_type = [{
        "flight_no": "X", "airline": "A", "dep_airport": "d", "arr_airport": "a",
        "dep_time": "08:00", "arr_time": "10:00", "aircraft": "A320",
        "cabins": [{"cabin": "ECONOMY", "price": "680", "seats_left": 1}],  # price 应是整数
    }]
    validator = Draft202012Validator(S.FLIGHT_SEARCH_SCHEMA)
    for idx, inst in enumerate((bad_missing, bad_enum, bad_type), 1):
        assert not validator.is_valid(inst), \
            "反例 {} 应被判不合法（否则 schema 太松，契约校验形同虚设）".format(idx)
