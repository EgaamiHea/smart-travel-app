# -*- coding: utf-8 -*-
"""门票玩乐域路由（按 docs/api_ticket_contract.md 实现）。"""
import re
from datetime import datetime

from flask import Blueprint

from .auth import err, get_body, ok, require_token
from .store import store

bp = Blueprint("ticket", __name__, url_prefix="/api/ticket")

_MOBILE_RE = re.compile(r"^1\d{10}$")


def _find_product(product_id):
    for t in store.tickets:
        if t["product_id"] == product_id:
            return t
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
    if not city:
        return err(1001, "city 必填")
    category = body.get("category")
    keyword = body.get("keyword")
    date = body.get("date")
    if date is not None and not _valid_date(date):
        return err(1001, "date 格式应为 YYYY-MM-DD")

    result = []
    for t in store.tickets:
        if t["city"] != city:
            continue
        if category and t["category"] != category:
            continue
        if keyword and keyword not in t["name"]:
            continue
        result.append({
            "product_id": t["product_id"], "name": t["name"],
            "category": t["category"], "city": t["city"],
            "price": t["price"], "stock": t["stock"],
            "rating": t["rating"], "tags": t["tags"],
        })
    return ok(result)


@bp.route("/<product_id>", methods=["GET"])
@require_token
def detail(product_id):
    t = _find_product(product_id)
    if t is None:
        return err(1202, "商品不存在", http=404)
    return ok({
        "product_id": t["product_id"], "name": t["name"],
        "category": t["category"], "city": t["city"],
        "price": t["price"], "stock": t["stock"],
        "description": t["description"], "open_time": t["open_time"],
        "address": t["address"], "refund_policy": t["refund_policy"],
        "dates": [{"date": datetime.now().strftime("%Y-%m-%d"), "stock": t["stock"], "price": t["price"]}],
    })


@bp.route("/orders", methods=["POST"])
@require_token
def create_order():
    body = get_body()
    if body is None:
        return err(1001, "invalid json")
    product_id = body.get("product_id")
    visit_date = body.get("visit_date")
    quantity = body.get("quantity")
    visitor_name = body.get("visitor_name")
    mobile = body.get("contact_mobile")
    if not all([product_id, visit_date, quantity, visitor_name, mobile]):
        return err(1001, "product_id/visit_date/quantity/visitor_name/contact_mobile 必填")
    if not _valid_date(visit_date):
        return err(1001, "visit_date 格式应为 YYYY-MM-DD")
    if not isinstance(quantity, int) or not 1 <= quantity <= 20:
        return err(1001, "quantity 应为 1~20 整数")
    if not _MOBILE_RE.match(mobile):
        return err(1001, "联系手机格式错误")

    product = _find_product(product_id)
    if product is None:
        return err(1202, "商品不存在", http=404)
    if product["stock"] < quantity:
        return err(1203, "库存不足", http=409)

    store.change_ticket_stock(product_id, -quantity)
    order_no = store.next_order_no("TCK")
    total = product["price"] * quantity
    order = {
        "order_no": order_no, "type": "TICKET", "product_id": product_id,
        "status": "PENDING_PAYMENT", "total_amount": total,
        "visit_date": visit_date, "quantity": quantity,
        "visitor_name": visitor_name, "contact_mobile": mobile,
        "ticket_codes": [], "refund_amount": 0,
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
    if order is None or order["type"] != "TICKET":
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
    ticket_codes = ["TK-{}-{}".format(order_no, i + 1) for i in range(order["quantity"])]
    store.update_order(order_no, status="ISSUED", ticket_codes=ticket_codes)
    return ok({"order_no": order_no, "status": "ISSUED", "ticket_codes": ticket_codes})


@bp.route("/orders/<order_no>", methods=["GET"])
@require_token
def order_detail(order_no):
    order = store.get_order(order_no)
    if order is None or order["type"] != "TICKET":
        return err(2001, "订单不存在", http=404)
    return ok({
        "order_no": order["order_no"], "product_id": order["product_id"],
        "status": order["status"], "total_amount": order["total_amount"],
        "visit_date": order["visit_date"], "quantity": order["quantity"],
        "ticket_codes": order["ticket_codes"], "created_at": order["created_at"],
    })


@bp.route("/orders/<order_no>/refund", methods=["POST"])
@require_token
def refund(order_no):
    order = store.get_order(order_no)
    if order is None or order["type"] != "TICKET":
        return err(2001, "订单不存在", http=404)
    if order["status"] != "ISSUED":
        return err(2002, "订单状态不允许退款", http=409)
    # 简化规则：游玩日前 48h 以上全退，48h 内退 70%
    refund_full = (datetime.strptime(order["visit_date"], "%Y-%m-%d") - datetime.now()).days >= 2
    refund_amount = order["total_amount"] if refund_full else int(order["total_amount"] * 0.7)
    store.update_order(order_no, status="REFUNDED", refund_amount=refund_amount)
    store.change_balance(refund_amount)
    store.change_ticket_stock(order["product_id"], order["quantity"])
    return ok({"order_no": order_no, "status": "REFUNDED", "refund_amount": refund_amount})
