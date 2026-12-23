# -*- coding: utf-8 -*-
"""门票玩乐域接口封装（契约：docs/api_ticket_contract.md）。"""


class TicketApi(object):
    def __init__(self, client):
        self._client = client

    def search(self, city, category=None, keyword=None, date=None):
        payload = {"city": city}
        if category:
            payload["category"] = category
        if keyword:
            payload["keyword"] = keyword
        if date:
            payload["date"] = date
        return self._client.post("/api/ticket/search", payload)

    def detail(self, product_id):
        return self._client.get("/api/ticket/{}".format(product_id))

    def create_order(self, product_id, visit_date, quantity, visitor_name, contact_mobile):
        return self._client.post("/api/ticket/orders", {
            "product_id": product_id, "visit_date": visit_date,
            "quantity": quantity, "visitor_name": visitor_name,
            "contact_mobile": contact_mobile,
        })

    def pay(self, order_no, pay_method="BALANCE"):
        return self._client.post("/api/ticket/orders/{}/pay".format(order_no), {"pay_method": pay_method})

    def order_detail(self, order_no):
        return self._client.get("/api/ticket/orders/{}".format(order_no))

    def refund(self, order_no):
        return self._client.post("/api/ticket/orders/{}/refund".format(order_no), {})
