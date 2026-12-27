# -*- coding: utf-8 -*-
"""机票域接口用例（契约：docs/api_flight_contract.md）。

13 列元数据：ID | 模块 | 优先级 | 用例名称 | 接口名称 | 前置条件 |
请求URL | 请求方法 | 请求头 | 请求参数类型 | 请求参数 | 预期结果 | 实际结果
"""
import pytest

from tests.data.flight_contract import (
    FLIGHT_NO, CABIN, CABIN_BUSINESS, FARE,
    SOLD_OUT_FLIGHT, TARGET_FLIGHT, TARGET_FARE, REFUND_RATE,
)

# ─── 测试输入 / 造数意图值（单文件自用，inline 保留）───
# 契约业务事实（票价/费率/航班/舱位）已收敛到 tests/data/flight_contract.py，api/ui 共享单一真相源。
PASSENGER = {"name": "张三", "id_card": "110101199001011234"}  # 合成数据，非真实 PII
MOBILE = "13800138000"
INIT_BALANCE = 1000   # 造数基线：绝对赋值保幂等，不依赖上游用例残留
ROUTE = ("上海", "北京", "2026-12-20")  # search 参数元组：解包传入 search(*ROUTE)；远未来日期防过期数据

pytestmark = pytest.mark.domain("travel-booking")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1001")
def test_flight_search_returns_sorted_flights(flight_api):
    """TC-1001 P0 机票搜索成功：返回上海→北京航班且按出发时间升序。"""
    status, body = flight_api.search(*ROUTE)
    assert status == 200, "HTTP 状态码应 200，实际 {}".format(status)
    assert body["code"] == 0, "业务码应 0，实际 {}".format(body["code"])
    flights = body["data"]
    assert len(flights) >= 1, "至少返回 1 个航班，实际 {}".format(len(flights))
    assert all(f["flight_no"] for f in flights), "航班号不应为空"
    times = [f["dep_time"] for f in flights]
    assert times == sorted(times), "默认应按出发时间升序，实际 {}".format(times)


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1002")
def test_flight_create_pay_issue_main_flow(flight_api):
    """TC-1002 P0 主链路：下单→支付→出票，票号数量=乘机人数。"""
    status, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    assert status == 200 and body["code"] == 0, "下单应成功，实际 {}/{}".format(status, body)
    order_no = body["data"]["order_no"]
    assert body["data"]["status"] == "PENDING_PAYMENT"
    assert body["data"]["total_amount"] == FARE, "单张经济舱票价应为 {}".format(FARE)

    status, body = flight_api.pay(order_no)
    assert status == 200 and body["code"] == 0, "支付应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "ISSUED"
    assert len(body["data"]["ticket_nos"]) == 1, "票号数量应等于乘机人数"

    status, body = flight_api.detail(order_no)
    assert body["data"]["status"] == "ISSUED"
    assert body["data"]["flight_no"] == FLIGHT_NO


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1003")
def test_flight_refund_returns_80_percent(flight_api):
    """TC-1003 P0 退票：已出票订单退款金额为票面价 80%。"""
    _, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    order_no = body["data"]["order_no"]
    total = body["data"]["total_amount"]
    flight_api.pay(order_no)

    status, body = flight_api.refund(order_no)
    assert status == 200 and body["code"] == 0, "退票应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "REFUNDED"
    assert body["data"]["refund_amount"] == int(total * REFUND_RATE), "退款应为票面价 80%"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1004")
def test_flight_search_missing_required_field(flight_api):
    """TC-1004 P1 缺少必填参数 dep_date 返回 1001。"""
    status, body = flight_api.search(dep_city="上海", arr_city="北京")
    assert status == 400, "HTTP 状态码应 400，实际 {}".format(status)
    assert body["code"] == 1001, "业务码应 1001，实际 {}".format(body["code"])
    assert body["data"] is None


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1005")
def test_flight_search_invalid_date_format(flight_api):
    """TC-1005 P1 日期格式错误返回 1001。"""
    status, body = flight_api.search("上海", "北京", "2026/12/20")
    assert status == 400 and body["code"] == 1001, "日期格式错误应报 1001，实际 {}/{}".format(status, body)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1006")
def test_flight_create_order_flight_not_found(flight_api):
    """TC-1006 P1 航班不存在返回 404/1002。"""
    status, body = flight_api.create_order("XX9999", CABIN, [PASSENGER], MOBILE)
    assert status == 404, "HTTP 状态码应 404，实际 {}".format(status)
    assert body["code"] == 1002, "业务码应 1002，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1007")
def test_flight_create_order_no_seats_left(flight_api):
    """TC-1007 P1 余票不足（CA1832 经济舱 seats_left=0）返回 409/2003。"""
    status, body = flight_api.create_order(SOLD_OUT_FLIGHT, CABIN, [PASSENGER], MOBILE)
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 2003, "业务码应 2003，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1008")
def test_flight_create_order_invalid_id_card(flight_api):
    """TC-1008 P1 证件号格式非法返回 1001。"""
    bad = {"name": "张三", "id_card": "123"}
    status, body = flight_api.create_order(FLIGHT_NO, CABIN, [bad], MOBILE)
    assert status == 400 and body["code"] == 1001, "证件号非法应报 1001，实际 {}/{}".format(status, body)


@pytest.mark.domain("travel")
@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1009")
def test_flight_refund_twice_rejected(flight_api, admin_api):
    """TC-1009 P1 重复退票：拒绝 409/2002 + 拒绝零副作用（余额/状态/座位不变）。

    缺陷动机：财务对账发现一笔订单被退了两次款，接口日志里第二次明明返回 409——
    「假拒绝」类缺陷：后端若先执行退款再检查状态，返回码完美但钱真动了；
    只断返回码抓不到，故用「拒绝断言 + 三重复查（证据A/B/C）」断世界没变。
    契约依据：退票须 ISSUED；REFUNDED 再退返 409/2002（travel-v0.1 第 5 节）。
    """
    # 步骤1 造数：余额绝对赋值基线值（幂等，不吃上游用例剩饭），再查回验证造数生效
    status, body = admin_api.set_balance(INIT_BALANCE)
    assert status == 200 and body["code"] == 0, "造数应成功，实际 {}/{}".format(status, body)
    status, body = admin_api.get_balance()
    assert body["data"]["balance"] == INIT_BALANCE, "造数后余额应 {}，实际 {}".format(INIT_BALANCE, body["data"]["balance"])

    # 步骤2 下单+支付：走到退票前置态（ISSUED、余额 320）；链路静默失败会让「第二次被拒」不可信
    status, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    assert status == 200 and body["code"] == 0, "下单应成功，实际 {}/{}".format(status, body)
    order_no = body["data"]["order_no"]
    status, body = flight_api.pay(order_no)
    assert status == 200 and body["code"] == 0, "支付应成功，实际 {}/{}".format(status, body)

    # 步骤3 首次退票：立住 REFUNDED 基线（非本用例重点，但必须断成功，否则全案语义不成立）
    status, body = flight_api.refund(order_no)
    assert status == 200 and body["code"] == 0, "首次退票应成功，实际 {}/{}".format(status, body)

    # 定格「拒绝前的世界」：余额/状态/座位三个快照变量，作为证据A/B/C 的对照锚点
    status, body = admin_api.get_balance()
    balance_snapshot = body["data"]["balance"]
    assert balance_snapshot == INIT_BALANCE - FARE + int(FARE * REFUND_RATE), "首次退票后余额应为 864，实际 {}".format(balance_snapshot)
    status, body = flight_api.detail(order_no)
    status_snapshot = body["data"]["status"]
    assert status_snapshot == "REFUNDED", "首次退票后状态应 REFUNDED，实际 {}".format(status_snapshot)
    _, body = flight_api.search(*ROUTE)
    target_before = next(f for f in body["data"] if f["flight_no"] == FLIGHT_NO)
    seats_snapshot = target_before["cabins"][0]["seats_left"]

    # 触发：第二次退票——本用例主张：应被拒（这是第二次 refund，断言方向与步骤3相反）
    status, body = flight_api.refund(order_no)
    assert status == 409 and body["code"] == 2002, "重复退票应报 409/2002，实际 {}/{}".format(status, body)

    # 证据A 余额没再动：若后端「先退后拒」，这里红灯直指资金缺陷
    status, body = admin_api.get_balance()
    assert body["data"]["balance"] == balance_snapshot, \
        "拒绝后余额应保持 {}，实际 {}".format(balance_snapshot, body["data"]["balance"])

    # 证据B 状态没被改写：拒绝操作不得再动状态机
    status, body = flight_api.detail(order_no)
    assert body["data"]["status"] == status_snapshot, \
        "拒绝后状态应保持 {}，实际 {}".format(status_snapshot, body["data"]["status"])

    # 证据C 座位没被二次归还：重新查询+新响应定位（旧快照不会自动刷新）
    _, body = flight_api.search(*ROUTE)
    target_after = next(f for f in body["data"] if f["flight_no"] == FLIGHT_NO)
    assert target_after["cabins"][0]["seats_left"] == seats_snapshot, \
        "拒绝后座位应保持 {}，实际 {}".format(seats_snapshot, target_after["cabins"][0]["seats_left"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1010")
def test_flight_pay_twice_rejected(flight_api):
    """TC-1010 P1 已出票订单重复支付返回 409/2002。"""
    _, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    order_no = body["data"]["order_no"]
    flight_api.pay(order_no)

    status, body = flight_api.pay(order_no)
    assert status == 409 and body["code"] == 2002, "重复支付应报 2002，实际 {}/{}".format(status, body)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1011")
def test_flight_pay_insufficient_balance(flight_api, admin_api):
    """TC-1011 P1 余额不足返回 409/3001（admin 造数将余额置 100）。"""
    admin_api.set_balance(100)
    _, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    order_no = body["data"]["order_no"]

    status, body = flight_api.pay(order_no)
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 3001, "业务码应 3001，实际 {}".format(body["code"])


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.2", req="TC-2001")
def test_flight_change_lower_price_refunds_diff(flight_api):
    """TC-2001 P0 改签成功：MU5101(680)→HO1251(520) 退差价 160，订单航班更新。"""
    _, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    order_no = body["data"]["order_no"]
    flight_api.pay(order_no)

    status, body = flight_api.change(order_no, TARGET_FLIGHT)
    assert status == 200 and body["code"] == 0, "改签应成功，实际 {}/{}".format(status, body)
    assert body["data"]["status"] == "ISSUED"
    assert body["data"]["new_flight_no"] == TARGET_FLIGHT
    assert body["data"]["price_diff"] == (TARGET_FARE - FARE), \
        "低价改签应退差价 {}，实际 {}".format(TARGET_FARE - FARE, body["data"]["price_diff"])

    status, body = flight_api.detail(order_no)
    assert body["data"]["flight_no"] == TARGET_FLIGHT, "订单航班应更新为目标航班"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.2", req="TC-2002")
def test_flight_change_no_seats_left(flight_api):
    """TC-2002 P1 目标航班无座（CA1832 ECONOMY seats_left=0）改签返回 409/2003。"""
    _, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    order_no = body["data"]["order_no"]
    flight_api.pay(order_no)

    status, body = flight_api.change(order_no, SOLD_OUT_FLIGHT)
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 2003, "业务码应 2003，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.2", req="TC-2003")
def test_flight_change_pending_payment_rejected(flight_api):
    """TC-2003 P1 未支付订单改签返回 409/2002。"""
    _, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    order_no = body["data"]["order_no"]

    status, body = flight_api.change(order_no, TARGET_FLIGHT)
    assert status == 409, "HTTP 状态码应 409，实际 {}".format(status)
    assert body["code"] == 2002, "业务码应 2002，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1012")
def test_flight_search_bad_date_format_rejected(flight_api):
    """TC-1012 P1 日期值越界（格式合法但月份/日非法，区别于 TC-1005 的格式错误）返回 1001。"""
    status, body = flight_api.search("上海", "北京", "2026-13-45")
    expected = 1001
    assert status == 400, "HTTP 状态码应 400，实际 {}".format(status)
    assert body["code"] == expected, "业务码应 {}，实际 {}".format(expected,body["code"])
    assert body["data"] is None, "错误响应 data 应为 None，实际 {}".format(body["data"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1013")
def test_flight_create_order_stock_depleted_after_sequential_orders(flight_api):
    """TC-1013 P1 库存扣减：CA1832 商务舱仅 4 座，连下 4 单后第 5 单应 409/2003。

    设计意图：逐单下单能暴露「下单不扣库存」类缺陷（单笔订单多人无法发现累积未扣减）。
    """
    for i in range(4):
        status, body = flight_api.create_order(SOLD_OUT_FLIGHT, CABIN_BUSINESS, [PASSENGER], MOBILE)
        assert status == 200 and body["code"] == 0, \
            "第 {} 单应成功（基线库存 4 座），实际 {}/{}".format(i + 1, status, body)

    status, body = flight_api.create_order(SOLD_OUT_FLIGHT, CABIN_BUSINESS, [PASSENGER], MOBILE)
    assert status == 409, \
        "库存耗尽后第 5 单应被拒 409，实际 {}——期望库存不足但下单成功".format(status)
    assert body["code"] == 2003, \
        "业务码应 2003（余票不足），实际 {}".format(body["code"])

@pytest.mark.domain("travel")
@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1014")
def test_flight_pay_success(flight_api, admin_api):
    """TC-1014 P1 支付成功：订单状态 PENDING_PAYMENT→ISSUED，余额精确扣减 680。

    缺陷动机：只断言「支付返回 200」抓不到「支付不扣钱 / 不改订单状态」类缺陷，
    故用双证据链（订单状态流转 + 余额变化量）替代单一返回值断言。
    契约依据：MU5101 经济舱票价 680 元（travel-v0.1）。
    """
    # 步骤1 造数：余额绝对赋值基线值（幂等，不吃上游用例剩饭），再查回验证造数生效
    status, body = admin_api.set_balance(INIT_BALANCE)
    assert status == 200 and body["code"] == 0, "造数应成功，实际 {}/{}".format(status, body)
    status, body = admin_api.get_balance()
    assert body["data"]["balance"] == INIT_BALANCE, "造数后余额应 {}，实际 {}".format(INIT_BALANCE, body["data"]["balance"])

    # 步骤2 触发下单：MU5101 经济舱 1 人（票价 680），取订单号
    status, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    assert status == 200 and body["code"] == 0, "下单应成功，实际 {}/{}".format(status, body)
    order_no = body["data"]["order_no"]

    # 步骤3 定格起点：下单后、支付前状态应为 PENDING_PAYMENT，与步骤5的 ISSUED 构成状态流转证据链
    status, body = flight_api.detail(order_no)
    assert body["data"]["status"] == "PENDING_PAYMENT", "订单状态应更新为 PENDING_PAYMENT——实际 {}".format(body["data"]["status"])

    # 步骤4 触发支付：BALANCE 为 pay() 默认支付方式（扣账户余额）
    status, body = flight_api.pay(order_no)
    assert status == 200 and body["code"] == 0, "支付成功，实际 {}/{}".format(status, body)

    # 证据1 订单状态：支付成功后应流转为 ISSUED
    status, body = flight_api.detail(order_no)
    assert body["data"]["status"] == "ISSUED", "订单状态应 ISSUED，实际 {}".format(body["data"]["status"])

    # 证据2 余额变化：初始 1000 − 票价 680 = 320（期望值用算式表达来源，不用裸数字）
    status, body = admin_api.get_balance()
    assert body["data"]["balance"] == INIT_BALANCE - FARE, "支付后余额应为 320，实际 {}".format(body["data"]["balance"])


@pytest.mark.domain("travel")
@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1015")
def test_flight_refund_success(flight_api, admin_api):
    """TC-1015 P1 退票成功：状态 REFUNDED、退款 544、余额回补 864、座位归还 +1。

    缺陷动机：只断言「退票返回 200」抓不到「退票不退钱 / 不还座位 / 不改状态」类缺陷，
    故用四证据链（退款金额 + 状态流转 + 余额变化量 + 库存变化量）替代单一返回值断言。
    契约依据：MU5101 经济舱 680 元，退款 = int(票面 × REFUND_RATE)（travel-v0.1 第 5 节）。
    """
    # 步骤1 造数：余额绝对赋值基线值（幂等，不吃上游用例剩饭），再查回验证造数生效
    status, body = admin_api.set_balance(INIT_BALANCE)
    assert status == 200 and body["code"] == 0, "造数应成功，实际 {}/{}".format(status, body)
    status, body = admin_api.get_balance()
    assert body["data"]["balance"] == INIT_BALANCE, "造数后余额应 {}，实际 {}".format(INIT_BALANCE, body["data"]["balance"])

    # 步骤2 下单并支付：走到「已出票、余额 320」的退票前置状态
    status, body = flight_api.create_order(FLIGHT_NO, CABIN, [PASSENGER], MOBILE)
    assert status == 200 and body["code"] == 0, "下单应成功，实际 {}/{}".format(status, body)
    order_no = body["data"]["order_no"]
    status, body = flight_api.detail(order_no)
    assert body["data"]["status"] == "PENDING_PAYMENT", "支付前状态应 PENDING_PAYMENT，实际 {}".format(body["data"]["status"])
    status, body = flight_api.pay(order_no)
    assert status == 200 and body["code"] == 0, "支付应成功，实际 {}/{}".format(status, body)

    # 步骤3 定格库存基线：search 响应是列表，按航班号定位后取 seats_left 存变量（快照）
    _, body = flight_api.search(*ROUTE)
    target_before = next(f for f in body["data"] if f["flight_no"] == FLIGHT_NO)
    seats_before = target_before["cabins"][0]["seats_left"]
    assert seats_before is not None, "MU5101 基线库存应可查，实际 {}".format(seats_before)

    # 证据① 退款金额：退票响应自带 refund_amount，最直接的契约字段
    status, body = flight_api.refund(order_no)
    assert status == 200 and body["code"] == 0, "退票应成功，实际 {}/{}".format(status, body)
    refund_amount = body["data"]["refund_amount"]
    assert refund_amount == int(FARE * REFUND_RATE), "退款金额应为 {}，实际 {}".format(int(FARE * REFUND_RATE), refund_amount)

    # 证据② 订单状态：退票成功后流转为 REFUNDED
    status, body = flight_api.detail(order_no)
    assert body["data"]["status"] == "REFUNDED", "订单状态应 REFUNDED，实际 {}".format(body["data"]["status"])

    # 证据③ 余额回补：1000 − 680 + int(680 × REFUND_RATE) = 864（复刻契约取整规则）
    status, body = admin_api.get_balance()
    assert body["data"]["balance"] == INIT_BALANCE - FARE + int(FARE * REFUND_RATE), "退票后余额应为 864，实际 {}".format(body["data"]["balance"])

    # 证据④ 座位归还：重新查询并从【新响应】定位（旧快照不会自动刷新），比基线 +1
    _, body = flight_api.search(*ROUTE)
    target_after = next(f for f in body["data"] if f["flight_no"] == FLIGHT_NO)
    seats_after = target_after["cabins"][0]["seats_left"]
    assert seats_after == seats_before + 1, "退票应归还 1 个座位，实际 {} → {}".format(seats_before, seats_after)
