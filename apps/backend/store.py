# -*- coding: utf-8 -*-
"""内存数据存储与幂等造数。

硬约束：造数脚本必须幂等，重复执行不得产生脏数据。
实现：seed() 每次执行前先清空全部数据再重建基线，可重复调用。
"""
import copy
from datetime import datetime, timedelta

from .store_backend import StoreBackend


# ---------- 基线数据模板（只读） ----------
_FLIGHT_TEMPLATE = [
    {
        "flight_no": "MU5101", "airline": "东方航空",
        "dep_city": "上海", "arr_city": "北京",
        "dep_airport": "虹桥T2", "arr_airport": "首都T2",
        "dep_time": "08:00", "arr_time": "10:20",
        "aircraft": "空客A320",
        "cabins": [
            {"cabin": "ECONOMY", "price": 680, "seats_left": 50},
            {"cabin": "BUSINESS", "price": 1680, "seats_left": 8},
        ],
    },
    {
        "flight_no": "CA1832", "airline": "中国国航",
        "dep_city": "上海", "arr_city": "北京",
        "dep_airport": "虹桥T2", "arr_airport": "首都T3",
        "dep_time": "12:30", "arr_time": "14:50",
        "aircraft": "波音737",
        "cabins": [
            {"cabin": "ECONOMY", "price": 590, "seats_left": 0},
            {"cabin": "BUSINESS", "price": 1580, "seats_left": 4},
        ],
    },
    {
        "flight_no": "HO1251", "airline": "吉祥航空",
        "dep_city": "上海", "arr_city": "深圳",
        "dep_airport": "浦东T2", "arr_airport": "宝安T3",
        "dep_time": "09:15", "arr_time": "11:45",
        "aircraft": "空客A321",
        "cabins": [
            {"cabin": "ECONOMY", "price": 520, "seats_left": 30},
            {"cabin": "FIRST", "price": 2380, "seats_left": 6},
        ],
    },
]

_HOTEL_TEMPLATE = [
    {
        "hotel_id": "H001", "name": "外滩悦居酒店", "star": "FIVE",
        "city": "上海", "address": "中山东一路88号", "rating": 4.8,
        "facilities": ["免费WiFi", "健身房", "江景房"],
        "tags": ["江景", "豪华"],
        "rooms": [
            {"room_id": "H001-R01", "name": "高级大床房", "price": 880, "stock": 20, "breakfast": True},
            {"room_id": "H001-R02", "name": "豪华江景房", "price": 1280, "stock": 10, "breakfast": True},
        ],
    },
    {
        "hotel_id": "H002", "name": "虹桥商务酒店", "star": "FOUR",
        "city": "上海", "address": "申长路1000号", "rating": 4.5,
        "facilities": ["免费WiFi", "会议室"],
        "tags": ["商务", "近机场"],
        "rooms": [
            {"room_id": "H002-R01", "name": "标准双床房", "price": 460, "stock": 40, "breakfast": False},
            {"room_id": "H002-R02", "name": "行政大床房", "price": 680, "stock": 15, "breakfast": True},
        ],
    },
    {
        "hotel_id": "H003", "name": "浦东家庭旅馆", "star": "THREE",
        "city": "上海", "address": "川沙新镇123号", "rating": 4.2,
        "facilities": ["免费WiFi", "家庭房"],
        "tags": ["亲子", "经济"],
        "rooms": [
            {"room_id": "H003-R01", "name": "家庭套房", "price": 320, "stock": 12, "breakfast": False},
        ],
    },
]

_TICKET_TEMPLATE = [
    {
        "product_id": "T001", "name": "上海迪士尼乐园门票", "category": "SCENIC",
        "city": "上海", "price": 575, "stock": 500, "rating": 4.9,
        "tags": ["亲子", "热门"],
        "description": "含全天畅玩门票一张", "open_time": "08:30-21:30",
        "address": "浦东新区川沙新镇黄赵路310号",
        "refund_policy": "游玩日前48h以上全退，48h内退70%",
    },
    {
        "product_id": "T002", "name": "外滩夜游一日游", "category": "DAY_TOUR",
        "city": "上海", "price": 158, "stock": 60, "rating": 4.6,
        "tags": ["夜游", "拼团"],
        "description": "含黄浦江游船票与导游讲解", "open_time": "18:00-21:00",
        "address": "中山东二路481号十六铺码头",
        "refund_policy": "游玩日前48h以上全退，48h内退70%",
    },
    {
        "product_id": "T003", "name": "上海马戏城演出票", "category": "SHOW",
        "city": "上海", "price": 280, "stock": 80, "rating": 4.7,
        "tags": ["演出"],
        "description": "晚间场次VIP座", "open_time": "19:30-21:00",
        "address": "共和新路2266号",
        "refund_policy": "开演前48h以上全退，48h内退70%",
    },
]

_BALANCE_INIT = 1000000  # 初始账户余额（元）


class InMemoryStoreBackend(StoreBackend):
    """内存版存储实现（StoreBackend 的唯一实现），seed() 幂等。

    真库/分布式版可另建 `SqliteStoreBackend(StoreBackend)` 替换注入（见 P1/P3 演进）。
    """

    def __init__(self):
        self.flights = []
        self.hotels = []
        self.tickets = []
        self.orders = {}
        self.balance = 0
        self._seq = 0
        self.seed()

    def seed(self):
        """幂等造数：清空重建基线。"""
        self.flights = copy.deepcopy(_FLIGHT_TEMPLATE)
        self.hotels = copy.deepcopy(_HOTEL_TEMPLATE)
        self.tickets = copy.deepcopy(_TICKET_TEMPLATE)
        self.orders = {}
        self.balance = _BALANCE_INIT
        self._seq = 0

    def next_order_no(self, prefix):
        self._seq += 1
        now = datetime.now().strftime("%Y%m%d")
        return "{}{}{:04d}".format(prefix, now, self._seq)

    def deadline(self, minutes=30):
        return (datetime.now() + timedelta(minutes=minutes)).isoformat()

    # ---- 订单仓储（内存版：直接操作 self.orders，行为等价于原先的裸读写）----
    def get_order(self, order_no):
        return self.orders.get(order_no)

    def create_order(self, order_no, data):
        self.orders[order_no] = data

    def update_order(self, order_no, **fields):
        order = self.orders.get(order_no)
        if order is not None:
            order.update(fields)

    # ---- 余额 ----
    def get_balance(self):
        return self.balance

    def set_balance(self, value):
        self.balance = value

    def change_balance(self, delta):
        self.balance += delta

    # ---- 库存 ----
    def change_flight_seats(self, flight_no, cabin, delta):
        for f in self.flights:
            if f["flight_no"] == flight_no:
                for c in f["cabins"]:
                    if c["cabin"] == cabin:
                        c["seats_left"] += delta
                        return c["seats_left"]
        return None

    def change_hotel_room_stock(self, hotel_id, room_id, delta):
        for h in self.hotels:
            if h["hotel_id"] == hotel_id:
                for r in h["rooms"]:
                    if r["room_id"] == room_id:
                        r["stock"] += delta
                        return r["stock"]
        return None

    def change_ticket_stock(self, product_id, delta):
        for t in self.tickets:
            if t["product_id"] == product_id:
                t["stock"] += delta
                return t["stock"]
        return None

    def set_ticket_stock(self, product_id, stock):
        for t in self.tickets:
            if t["product_id"] == product_id:
                t["stock"] = stock
                return True
        return False


Store = InMemoryStoreBackend  # 向后兼容别名


def _make_store():
    """配置驱动注入存储实现（P3：接缝可插拔，业务蓝图无感）。

    STORE_BACKEND=sqlite 时落库（默认内存版，行为与既有测试完全一致）。
    """
    import os
    if os.environ.get("STORE_BACKEND", "memory").lower() == "sqlite":
        from .sqlite_store import SqliteStoreBackend
        return SqliteStoreBackend(os.environ.get("SQLITE_DB_PATH", "artifacts/store.db"))
    return InMemoryStoreBackend()


store = _make_store()
