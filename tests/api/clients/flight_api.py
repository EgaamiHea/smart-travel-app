# -*- coding: utf-8 -*-
"""机票域接口封装（契约：docs/api_flight_contract.md）。"""


class FlightApi(object):
    def __init__(self, client):
        self._client = client

    def search(self, dep_city=None, arr_city=None, dep_date=None, cabin=None, sort=None):
        payload = {}
        if dep_city:
            payload["dep_city"] = dep_city
        if arr_city:
            payload["arr_city"] = arr_city
        if dep_date:
            payload["dep_date"] = dep_date
        if cabin:
            payload["cabin"] = cabin
        if sort:
            payload["sort"] = sort
        return self._client.post("/api/flight/search", payload)

    def create_order(self, flight_no, cabin, passengers, contact_mobile):
        return self._client.post("/api/flight/orders", {
            "flight_no": flight_no, "cabin": cabin,
            "passengers": passengers, "contact_mobile": contact_mobile,
        })

    def pay(self, order_no, pay_method="BALANCE"):
        return self._client.post("/api/flight/orders/{}/pay".format(order_no), {"pay_method": pay_method})

    def detail(self, order_no):
        return self._client.get("/api/flight/orders/{}".format(order_no))

    def refund(self, order_no):
        return self._client.post("/api/flight/orders/{}/refund".format(order_no), {})

    def change(self, order_no, new_flight_no, new_cabin=None):
        payload = {"new_flight_no": new_flight_no}
        if new_cabin:
            payload["new_cabin"] = new_cabin
        return self._client.post("/api/flight/orders/{}/change".format(order_no), payload)
