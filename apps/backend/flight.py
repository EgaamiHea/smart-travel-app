# -*- coding: utf-8 -*-
"""机票域路由（按 docs/api_flight_contract.md 实现）。"""
import re
from datetime import datetime

from flask import Blueprint

from .auth import err, get_body, ok, require_token
from .store import store

bp = Blueprint("flight", __name__, url_prefix="/api/flight")

_ID_CARD_RE = re.compile(r"^\d{17}[\dXx]$")
_MOBILE_RE = re.compile(r"^1\d{10}$")


def _find_flight(flight_no):
    for f in store.flights:
        if f["flight_no"] == flight_no:
            return f
    return None


def _find_cabin(flight, cabin):
    for c in flight["cabins"]:
        if c["cabin"] == cabin:
            return c
    return None


@bp.route("/search", methods=["POST"])
@require_token
def search():
    body = get_body()
    if body is None:
        return err(1001, "invalid json")
    dep_city = body.get("dep_city")
    arr_city = body.get("arr_city")
    dep_date = body.get("dep_date")
    if not dep_city or not arr_city or not dep_date:
        return err(1001, "dep_city/arr_city/dep_date 必填")
    try:
        datetime.strptime(dep_date, "%Y-%m-%d")
    except ValueError:
        return err(1001, "dep_date 格式应为 YYYY-MM-DD")

    cabin = body.get("cabin") or "ECONOMY"
    if cabin not in ("ECONOMY", "BUSINESS", "FIRST"):
        return err(1001, "cabin 取值非法")

    result = []
    for f in store.flights:
        if f["dep_city"] != dep_city or f["arr_city"] != arr_city:
            continue
        c = _find_cabin(f, cabin)
        if c is None:
            continue
        result.append({
            "flight_no": f["flight_no"], "airline": f["airline"],
            "dep_airport": f["dep_airport"], "arr_airport": f["arr_airport"],
            "dep_time": f["dep_time"], "arr_time": f["arr_time"],
            "aircraft": f["aircraft"],
            "cabins": [{"cabin": c["cabin"], "price": c["price"], "seats_left": c["seats_left"]}],
        })

    sort = body.get("sort", "dep_time")
    if sort == "price_asc":
        result.sort(key=lambda x: x["cabins"][0]["price"])
    elif sort == "price_desc":
        result.sort(key=lambda x: -x["cabins"][0]["price"])
    # 缺省 dep_time：模板顺序即时间升序
    return ok(result)


@bp.route("/orders", methods=["POST"])
@require_token
def create_order():
    body = get_body()
    if body is None:
        return err(1001, "invalid json")
    flight_no = body.get("flight_no")
    cabin = body.get("cabin")
    passengers = body.get("passengers")
    mobile = body.get("contact_mobile")
    if not flight_no or not cabin or not passengers or not mobile:
        return err(1001, "flight_no/cabin/passengers/contact_mobile 必填")
    if not isinstance(passengers, list) or not 1 <= len(passengers) <= 9:
        return err(1001, "passengers 应为 1~9 人列表")
    for p in passengers:
        if not p.get("name") or not p.get("id_card"):
            return err(1001, "乘机人 name/id_card 必填")
        if not _ID_CARD_RE.match(p["id_card"]):
            return err(1001, "证件号格式错误")
    if not _MOBILE_RE.match(mobile):
        return err(1001, "联系手机格式错误")

    flight = _find_flight(flight_no)
    if flight is None:
        return err(1002, "航班不存在", http=404)
    c = _find_cabin(flight, cabin)
    if c is None:
        return err(1002, "该航班无此舱位", http=404)
    if c["seats_left"] < len(passengers):
        return err(2003, "该航班该舱位余票不足", http=409)

    c["seats_left"] -= len(passengers)
    order_no = store.next_order_no("FLT")
    total = c["price"] * len(passengers)
    store.orders[order_no] = {
        "order_no": order_no, "type": "FLIGHT", "flight_no": flight_no,
        "cabin": cabin, "status": "PENDING_PAYMENT",
        "total_amount": total, "unit_price": c["price"],
        "passengers": passengers, "contact_mobile": mobile,
        "ticket_nos": [], "refund_amount": 0,
        "created_at": datetime.now().isoformat(), "deadline": store.deadline(),
    }
    return ok({
        "order_no": order_no, "status": "PENDING_PAYMENT",
        "total_amount": total, "deadline": store.orders[order_no]["deadline"],
    })


@bp.route("/orders/<order_no>/pay", methods=["POST"])
@require_token
def pay(order_no):
    order = store.orders.get(order_no)
    if order is None or order["type"] != "FLIGHT":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "PENDING_PAYMENT":
        return err(2002, "订单状态不允许支付", http=409)

    body = get_body() or {}
    pay_method = body.get("pay_method", "BALANCE")
    if pay_method not in ("BALANCE", "ALIPAY", "WECHAT"):
        return err(1001, "pay_method 取值非法")
    if pay_method == "BALANCE":
        if store.balance < order["total_amount"]:
            return err(3001, "账户余额不足", http=409)
        store.balance -= order["total_amount"]

    order["status"] = "ISSUED"
    order["ticket_nos"] = ["{}-{}".format(order_no, i + 1) for i in range(len(order["passengers"]))]
    return ok({"order_no": order_no, "status": "ISSUED", "ticket_nos": order["ticket_nos"]})


@bp.route("/orders/<order_no>", methods=["GET"])
@require_token
def detail(order_no):
    order = store.orders.get(order_no)
    if order is None or order["type"] != "FLIGHT":
        return err(2001, "订单不存在", http=404)
    return ok({
        "order_no": order["order_no"], "flight_no": order["flight_no"],
        "status": order["status"], "total_amount": order["total_amount"],
        "passengers": order["passengers"], "ticket_nos": order["ticket_nos"],
        "created_at": order["created_at"],
    })


@bp.route("/orders/<order_no>/refund", methods=["POST"])
@require_token
def refund(order_no):
    order = store.orders.get(order_no)
    if order is None or order["type"] != "FLIGHT":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "ISSUED":
        return err(2002, "订单状态不允许退票", http=409)
    order["status"] = "REFUNDED"
    order["refund_amount"] = int(order["total_amount"] * 0.8)
    store.balance += order["refund_amount"]
    flight = _find_flight(order["flight_no"])
    c = _find_cabin(flight, order["cabin"])
    if c is not None:
        c["seats_left"] += len(order["passengers"])
    return ok({"order_no": order_no, "status": "REFUNDED", "refund_amount": order["refund_amount"]})


@bp.route("/orders/<order_no>/change", methods=["POST"])
@require_token
def change(order_no):
    """机票改签（契约 v0.2 第 6 节）：ISSUED 可改，差价多退少补。"""
    order = store.orders.get(order_no)
    if order is None or order["type"] != "FLIGHT":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "ISSUED":
        return err(2002, "订单状态不允许改签", http=409)

    body = get_body() or {}
    new_flight_no = body.get("new_flight_no")
    if not new_flight_no:
        return err(1001, "new_flight_no 必填")
    new_flight = _find_flight(new_flight_no)
    if new_flight is None:
        return err(1002, "航班不存在", http=404)

    new_cabin = body.get("new_cabin") or order["cabin"]
    if new_cabin not in ("ECONOMY", "BUSINESS", "FIRST"):
        return err(1001, "new_cabin 取值非法")
    c_new = _find_cabin(new_flight, new_cabin)
    if c_new is None:
        return err(1002, "该航班无此舱位", http=404)

    n = len(order["passengers"])
    if c_new["seats_left"] < n:
        return err(2003, "该航班该舱位余票不足", http=409)

    price_diff = (c_new["price"] - order["unit_price"]) * n
    if price_diff > 0:
        if store.balance < price_diff:
            return err(3001, "账户余额不足", http=409)
        store.balance -= price_diff
    elif price_diff < 0:
        store.balance += -price_diff

    # 原航班归还座位，目标航班扣减（同航班同舱位时加减相抵）
    old_flight = _find_flight(order["flight_no"])
    c_old = _find_cabin(old_flight, order["cabin"]) if old_flight else None
    if c_old is not None:
        c_old["seats_left"] += n
    c_new["seats_left"] -= n

    order["flight_no"] = new_flight_no
    order["cabin"] = new_cabin
    order["unit_price"] = c_new["price"]
    order["total_amount"] += price_diff
    order["ticket_nos"] = ["{}-{}".format(order_no, i + 1) for i in range(n)]
    return ok({
        "order_no": order_no, "status": "ISSUED",
        "new_flight_no": new_flight_no, "price_diff": price_diff,
    })
