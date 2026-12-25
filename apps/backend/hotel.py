# -*- coding: utf-8 -*-
"""酒店域路由（按 docs/api_hotel_contract.md 实现）。"""
import re
from datetime import datetime

from flask import Blueprint

from .auth import err, get_body, ok, require_token
from .store import store

bp = Blueprint("hotel", __name__, url_prefix="/api/hotel")

_MOBILE_RE = re.compile(r"^1\d{10}$")


def _find_hotel(hotel_id):
    for h in store.hotels:
        if h["hotel_id"] == hotel_id:
            return h
    return None


def _find_room(hotel, room_id):
    for r in hotel["rooms"]:
        if r["room_id"] == room_id:
            return r
    return None


def _valid_date(value):
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except (TypeError, ValueError):
        return False


@bp.route("/search", methods=["POST"])
@require_token
def search():
    body = get_body()
    if body is None:
        return err(1001, "invalid json")
    city = body.get("city")
    check_in = body.get("check_in")
    check_out = body.get("check_out")
    if not city or not check_in or not check_out:
        return err(1001, "city/check_in/check_out 必填")
    if not _valid_date(check_in) or not _valid_date(check_out):
        return err(1001, "日期格式应为 YYYY-MM-DD")
    if check_out <= check_in:
        return err(1001, "check_out 必须晚于 check_in")

    keyword = body.get("keyword")
    star = body.get("star")
    price_min = body.get("price_min")
    price_max = body.get("price_max")

    result = []
    for h in store.hotels:
        if h["city"] != city:
            continue
        if keyword and keyword not in h["name"]:
            continue
        if star and h["star"] != star:
            continue
        min_price = min(r["price"] for r in h["rooms"])
        if price_min is not None and min_price < price_min:
            continue
        if price_max is not None and min_price > price_max:
            continue
        result.append({
            "hotel_id": h["hotel_id"], "name": h["name"], "star": h["star"],
            "address": h["address"], "rating": h["rating"],
            "min_price": min_price, "tags": h["tags"],
        })

    sort = body.get("sort", "rating")
    if sort == "price_asc":
        result.sort(key=lambda x: x["min_price"])
    elif sort == "price_desc":
        result.sort(key=lambda x: -x["min_price"])
    else:
        result.sort(key=lambda x: -x["rating"])
    return ok(result)


@bp.route("/<hotel_id>", methods=["GET"])
@require_token
def detail(hotel_id):
    h = _find_hotel(hotel_id)
    if h is None:
        return err(1102, "酒店不存在", http=404)
    return ok({
        "hotel_id": h["hotel_id"], "name": h["name"], "star": h["star"],
        "address": h["address"], "rating": h["rating"],
        "facilities": h["facilities"], "rooms": h["rooms"],
        "reviews_count": 0,
    })


@bp.route("/orders", methods=["POST"])
@require_token
def create_order():
    body = get_body()
    if body is None:
        return err(1001, "invalid json")
    hotel_id = body.get("hotel_id")
    room_id = body.get("room_id")
    check_in = body.get("check_in")
    check_out = body.get("check_out")
    guest_name = body.get("guest_name")
    mobile = body.get("contact_mobile")
    rooms = body.get("rooms", 1)
    if not all([hotel_id, room_id, check_in, check_out, guest_name, mobile]):
        return err(1001, "hotel_id/room_id/check_in/check_out/guest_name/contact_mobile 必填")
    if not _valid_date(check_in) or not _valid_date(check_out) or check_out <= check_in:
        return err(1001, "日期格式错误或 check_out 不晚于 check_in")
    if not isinstance(rooms, int) or not 1 <= rooms <= 5:
        return err(1001, "rooms 应为 1~5 整数")
    if not _MOBILE_RE.match(mobile):
        return err(1001, "联系手机格式错误")

    hotel = _find_hotel(hotel_id)
    if hotel is None:
        return err(1102, "酒店不存在", http=404)
    room = _find_room(hotel, room_id)
    if room is None:
        return err(1102, "房型不存在", http=404)
    if room["stock"] < rooms:
        return err(1103, "房型库存不足", http=409)

    store.change_hotel_room_stock(hotel_id, room_id, -rooms)
    order_no = store.next_order_no("HTL")
    nights = (datetime.strptime(check_out, "%Y-%m-%d") - datetime.strptime(check_in, "%Y-%m-%d")).days
    total = room["price"] * rooms * nights
    order = {
        "order_no": order_no, "type": "HOTEL", "hotel_id": hotel_id,
        "room_id": room_id, "status": "PENDING_PAYMENT",
        "total_amount": total, "guest_name": guest_name,
        "contact_mobile": mobile, "rooms": rooms,
        "check_in": check_in, "check_out": check_out,
        "refund_amount": 0, "confirm_no": "",
        "created_at": datetime.now().isoformat(), "deadline": store.deadline(),
    }
    store.create_order(order_no, order)
    return ok({
        "order_no": order_no, "status": "PENDING_PAYMENT",
        "total_amount": total, "deadline": order["deadline"],
    })


@bp.route("/orders/<order_no>/pay", methods=["POST"])
@require_token
def pay(order_no):
    order = store.get_order(order_no)
    if order is None or order["type"] != "HOTEL":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "PENDING_PAYMENT":
        return err(2002, "订单状态不允许支付", http=409)
    body = get_body() or {}
    pay_method = body.get("pay_method", "BALANCE")
    if pay_method not in ("BALANCE", "ALIPAY", "WECHAT"):
        return err(1001, "pay_method 取值非法")
    if pay_method == "BALANCE":
        if store.get_balance() < order["total_amount"]:
            return err(3001, "账户余额不足", http=409)
        store.change_balance(-order["total_amount"])
    confirm_no = "CF-{}".format(order_no)
    store.update_order(order_no, status="CONFIRMED", confirm_no=confirm_no)
    return ok({"order_no": order_no, "status": "CONFIRMED", "confirm_no": confirm_no})


@bp.route("/orders/<order_no>", methods=["GET"])
@require_token
def order_detail(order_no):
    order = store.get_order(order_no)
    if order is None or order["type"] != "HOTEL":
        return err(2001, "订单不存在", http=404)
    return ok({
        "order_no": order["order_no"], "hotel_id": order["hotel_id"],
        "room_id": order["room_id"], "status": order["status"],
        "total_amount": order["total_amount"], "guest_name": order["guest_name"],
        "check_in": order["check_in"], "check_out": order["check_out"],
        "confirm_no": order["confirm_no"], "created_at": order["created_at"],
    })


@bp.route("/orders/<order_no>/checkout", methods=["POST"])
@require_token
def checkout(order_no):
    """入住完成：CONFIRMED -> COMPLETED，离店后订单才可点评。"""
    order = store.get_order(order_no)
    if order is None or order["type"] != "HOTEL":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "CONFIRMED":
        return err(2002, "订单状态不允许入住完成", http=409)
    store.update_order(order_no, status="COMPLETED")
    return ok({"order_no": order_no, "status": "COMPLETED"})


@bp.route("/orders/<order_no>/cancel", methods=["POST"])
@require_token
def cancel(order_no):
    order = store.get_order(order_no)
    if order is None or order["type"] != "HOTEL":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "CONFIRMED":
        return err(2002, "订单状态不允许退订", http=409)
    # 简化规则：入住前 24h 以上全退，24h 内退 50%
    refund_full = (datetime.strptime(order["check_in"], "%Y-%m-%d") - datetime.now()).days >= 1
    refund_amount = order["total_amount"] if refund_full else int(order["total_amount"] * 0.5)
    store.update_order(order_no, status="CANCELLED", refund_amount=refund_amount)
    store.change_balance(refund_amount)
    store.change_hotel_room_stock(order["hotel_id"], order["room_id"], order["rooms"])
    return ok({"order_no": order_no, "status": "CANCELLED", "refund_amount": refund_amount})


@bp.route("/orders/<order_no>/review", methods=["POST"])
@require_token
def review(order_no):
    order = store.get_order(order_no)
    if order is None or order["type"] != "HOTEL":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "COMPLETED":
        return err(2002, "仅已完成订单可点评", http=409)
    body = get_body() or {}
    rating = body.get("rating")
    content = body.get("content", "")
    if not isinstance(rating, int) or not 1 <= rating <= 5:
        return err(1001, "rating 应为 1~5 整数")
    review_id = "RV-{}".format(order_no)
    return ok({"review_id": review_id, "hotel_id": order["hotel_id"], "rating": rating, "content": content})
