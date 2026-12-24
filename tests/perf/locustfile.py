# -*- coding: utf-8 -*-
"""C 端 Mock 后端性能压测（locust）。

流量模型（贴近旅行业务：轻写重读）：
- 只读检索（权重 5）：机票 / 酒店 / 门票三域搜索轮询
- 只读查询（权重 3）：健康检查 + 账户余额
- 写闭环（权重 2）：机票 搜索→下单→支付→退票（退票归还库存，数据自洽可长跑）
- 酒店写闭环（权重 1）：酒店 搜索→详情→下单→支付→退订（退订归还库存与金额）

运行方式：
    GUI 调试：  locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000
    无头压测：  locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 \
                    --headless -u 20 -r 5 -t 60s --csv tests/perf/baseline

环境变量：
    API_TOKEN  Mock 后端鉴权 token（默认 dev-token，与 backend 一致）
"""
import os

import requests
from locust import HttpUser, between, events, task

API_TOKEN = os.environ.get("API_TOKEN", "dev-token")
HEADERS = {
    "Authorization": f"Bearer {API_TOKEN}",
    "Content-Type": "application/json",
}

# Mock 造数固定航线（上海→北京）：MU5101 经济舱有票
_FLIGHT_SEARCH = {"dep_city": "上海", "arr_city": "北京", "dep_date": "2026-12-20"}
_HOTEL_SEARCH = {"city": "上海", "check_in": "2026-12-20", "check_out": "2026-12-21"}
_TICKET_SEARCH = {"city": "上海"}
_ORDER_BODY = {
    "flight_no": "MU5101",
    "cabin": "ECONOMY",
    "passengers": [{"name": "压测乘客", "id_card": "310101199001011234"}],
    "contact_mobile": "13800138000",
}
# 酒店写闭环固定入参（房型 id 运行时从详情接口取）
_HOTEL_ORDER = {
    "check_in": "2026-12-20", "check_out": "2026-12-21",
    "guest_name": "压测住客", "contact_mobile": "13800138000", "rooms": 1,
}


def _check(resp, name: str):
    """Mock 信封断言：HTTP 200 且 code==0 才算成功，返回 data。"""
    body = {}
    if resp.status_code == 200:
        try:
            body = resp.json()
        except ValueError:
            pass
    if resp.status_code == 200 and body.get("code") == 0:
        resp.success()
        return body.get("data")
    resp.failure(f"{name} 业务失败: HTTP {resp.status_code} code={body.get('code')}")
    return None


@events.test_start.add_listener
def _prepare(environment, **_kwargs):
    """压测前重置数据并抬高余额（幂等造数，保证可重复跑）。"""
    host = environment.host or "http://127.0.0.1:8000"
    requests.post(f"{host}/api/admin/reset", timeout=5)
    requests.post(
        f"{host}/api/admin/balance", json={"balance": 10_000_000},
        headers=HEADERS, timeout=5,
    )


class TravelUser(HttpUser):
    wait_time = between(0.2, 0.8)

    @task(5)
    def browse_search(self):
        """只读：三域搜索轮询。"""
        with self.client.post(
            "/api/flight/search", json=_FLIGHT_SEARCH, headers=HEADERS,
            catch_response=True, name="POST /api/flight/search",
        ) as r:
            _check(r, "机票搜索")
        with self.client.post(
            "/api/hotel/search", json=_HOTEL_SEARCH, headers=HEADERS,
            catch_response=True, name="POST /api/hotel/search",
        ) as r:
            _check(r, "酒店搜索")
        with self.client.post(
            "/api/ticket/search", json=_TICKET_SEARCH, headers=HEADERS,
            catch_response=True, name="POST /api/ticket/search",
        ) as r:
            _check(r, "门票搜索")

    @task(3)
    def query_status(self):
        """只读：健康检查 + 账户余额。"""
        with self.client.get(
            "/healthz", catch_response=True, name="GET /healthz",
        ) as r:
            if r.status_code == 200:
                r.success()
            else:
                r.failure(f"healthz HTTP {r.status_code}")
        with self.client.get(
            "/api/account/balance", headers=HEADERS,
            catch_response=True, name="GET /api/account/balance",
        ) as r:
            _check(r, "余额查询")

    @task(2)
    def flight_order_loop(self):
        """写闭环：下单→支付→退票（库存与余额可回收）。"""
        # 下单
        with self.client.post(
            "/api/flight/orders", json=_ORDER_BODY, headers=HEADERS,
            catch_response=True, name="POST /api/flight/orders",
        ) as r:
            data = _check(r, "机票下单")
        order_no = (data or {}).get("order_no")
        if not order_no:
            return
        # 支付
        with self.client.post(
            f"/api/flight/orders/{order_no}/pay", json={"pay_method": "BALANCE"},
            headers=HEADERS, catch_response=True,
            name="POST /api/flight/orders/{order_no}/pay",
        ) as r:
            _check(r, "机票支付")
        # 退票（归还 80% 金额与库存）
        with self.client.post(
            f"/api/flight/orders/{order_no}/refund", json={},
            headers=HEADERS, catch_response=True,
            name="POST /api/flight/orders/{order_no}/refund",
        ) as r:
            _check(r, "机票退票")

    @task(1)
    def hotel_order_loop(self):
        """酒店写闭环：搜索→详情→下单→支付→退订（退订归还库存与金额，可长跑）。"""
        # 搜索拿酒店 id
        with self.client.post(
            "/api/hotel/search", json=_HOTEL_SEARCH, headers=HEADERS,
            catch_response=True, name="POST /api/hotel/search",
        ) as r:
            hotels = _check(r, "酒店搜索") or []
        if not hotels:
            return
        hotel_id = hotels[0]["hotel_id"]
        # 详情拿房型 id（搜索响应不含房型列表）
        with self.client.get(
            f"/api/hotel/{hotel_id}", headers=HEADERS,
            catch_response=True, name="GET /api/hotel/{hotel_id}",
        ) as r:
            detail = _check(r, "酒店详情") or {}
        rooms = detail.get("rooms") or []
        if not rooms:
            return
        order_body = dict(_HOTEL_ORDER, hotel_id=hotel_id, room_id=rooms[0]["room_id"])
        # 下单
        with self.client.post(
            "/api/hotel/orders", json=order_body, headers=HEADERS,
            catch_response=True, name="POST /api/hotel/orders",
        ) as r:
            data = _check(r, "酒店下单")
        order_no = (data or {}).get("order_no")
        if not order_no:
            return
        # 支付（PENDING_PAYMENT -> CONFIRMED）
        with self.client.post(
            f"/api/hotel/orders/{order_no}/pay", json={"pay_method": "BALANCE"},
            headers=HEADERS, catch_response=True,
            name="POST /api/hotel/orders/{order_no}/pay",
        ) as r:
            _check(r, "酒店支付")
        # 退订（仅 CONFIRMED 可退；入住前 24h 以上全退，归还库存与金额）
        with self.client.post(
            f"/api/hotel/orders/{order_no}/cancel", json={},
            headers=HEADERS, catch_response=True,
            name="POST /api/hotel/orders/{order_no}/cancel",
        ) as r:
            _check(r, "酒店退订")
