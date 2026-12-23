# -*- coding: utf-8 -*-
"""酒店域接口封装（契约：docs/api_hotel_contract.md）。"""


class HotelApi(object):
    def __init__(self, client):
        self._client = client

    def search(self, city, check_in, check_out, keyword=None, star=None, sort=None):
        payload = {"city": city, "check_in": check_in, "check_out": check_out}
        if keyword:
            payload["keyword"] = keyword
        if star:
            payload["star"] = star
        if sort:
            payload["sort"] = sort
        return self._client.post("/api/hotel/search", payload)

    def detail(self, hotel_id):
        return self._client.get("/api/hotel/{}".format(hotel_id))

    def create_order(self, hotel_id, room_id, check_in, check_out, guest_name, contact_mobile, rooms=1):
        return self._client.post("/api/hotel/orders", {
            "hotel_id": hotel_id, "room_id": room_id, "check_in": check_in,
            "check_out": check_out, "guest_name": guest_name,
            "contact_mobile": contact_mobile, "rooms": rooms,
        })

    def pay(self, order_no, pay_method="BALANCE"):
        return self._client.post("/api/hotel/orders/{}/pay".format(order_no), {"pay_method": pay_method})

    def order_detail(self, order_no):
        return self._client.get("/api/hotel/orders/{}".format(order_no))

    def cancel(self, order_no):
        return self._client.post("/api/hotel/orders/{}/cancel".format(order_no), {})

    def review(self, order_no, rating, content=""):
        return self._client.post("/api/hotel/orders/{}/review".format(order_no), {"rating": rating, "content": content})
