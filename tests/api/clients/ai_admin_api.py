# -*- coding: utf-8 -*-
"""AI 智能体与管理员接口封装。"""


class AiApi(object):
    def __init__(self, client):
        self._client = client

    def plan(self, query, city=None, days=None):
        payload = {"query": query}
        if city:
            payload["city"] = city
        if days is not None:
            payload["days"] = days
        return self._client.post("/api/ai/plan", payload)


class AdminApi(object):
    """测试造数专用（幂等）。"""

    def __init__(self, client):
        self._client = client

    def reset(self):
        return self._client.post("/api/admin/reset", {})

    def set_balance(self, balance):
        return self._client.post("/api/admin/balance", {"balance": balance})

    def set_stock(self, product_id, stock):
        return self._client.post("/api/admin/stock", {"product_id": product_id, "stock": stock})

    def get_balance(self):
        return self._client.get("/api/account/balance")
