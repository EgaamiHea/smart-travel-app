# -*- coding: utf-8 -*-
"""SQLite 持久层实现（P3：验证 P1 接缝 + P2 方法接口真的能替换）。

对标业内"依赖倒置 + 配置驱动注入"：`STORE_BACKEND=sqlite` 时后端改用本实现，
业务蓝图（flight/hotel/ticket）零改动——因为它们只经 StoreBackend 方法读写可变状态。

设计：
- 可变状态（订单 / 余额 / 库存）落 SQLite 表，作为唯一事实来源（DB 端做增量）。
- catalog（flights/hotels/tickets）仍保留为内存列表属性，因为业务读路径（搜索/详情）
  直接遍历属性；每次库存变更后回填内存缓存，二者保持一致。
- 仅用标准库 sqlite3，不引新依赖（避开 requirements 门禁）。
"""
import json
import sqlite3
from datetime import datetime, timedelta

from .store import (
    _BALANCE_INIT,
    _FLIGHT_TEMPLATE,
    _HOTEL_TEMPLATE,
    _TICKET_TEMPLATE,
)
from .store_backend import StoreBackend

_SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (
    order_no TEXT PRIMARY KEY,
    type     TEXT,
    status   TEXT,
    payload  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS account (
    id      INTEGER PRIMARY KEY CHECK (id = 1),
    balance INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS flight_stock (
    flight_no  TEXT NOT NULL,
    cabin      TEXT NOT NULL,
    seats_left INTEGER NOT NULL,
    PRIMARY KEY (flight_no, cabin)
);
CREATE TABLE IF NOT EXISTS hotel_stock (
    hotel_id TEXT NOT NULL,
    room_id  TEXT NOT NULL,
    stock    INTEGER NOT NULL,
    PRIMARY KEY (hotel_id, room_id)
);
CREATE TABLE IF NOT EXISTS ticket_stock (
    product_id TEXT PRIMARY KEY,
    stock      INTEGER NOT NULL
);
"""


class SqliteStoreBackend(StoreBackend):
    """SQLite 落库版存储。方法语义与 InMemoryStoreBackend 等价，只是状态持久化到文件。"""

    def __init__(self, db_path="artifacts/store.db"):
        self.db_path = db_path
        self._seq = 0
        self.flights = []
        self.hotels = []
        self.tickets = []
        self.balance = _BALANCE_INIT
        with self._conn() as con:
            con.executescript(_SCHEMA)
        # 关键区分：仅空库首次启动灌基线；已有数据则载入并保留（重启不丢数据）。
        # 显式重置走 seed()（/api/admin/reset 与测试隔离调用），不受此处影响。
        if self._is_empty():
            self.seed()
        else:
            self._load_catalog()

    def _conn(self):
        return sqlite3.connect(self.db_path)

    def _is_empty(self):
        """account 表无行视为全新库（首次启动）。"""
        with self._conn() as con:
            row = con.execute("SELECT COUNT(*) FROM account").fetchone()
        return not row or row[0] == 0

    def _load_catalog(self):
        """重启路径：从模板重建 catalog 结构，再用库中持久化的库存/余额/序号覆盖，复原视图。"""
        self.flights = json.loads(json.dumps(_FLIGHT_TEMPLATE, ensure_ascii=False))
        self.hotels = json.loads(json.dumps(_HOTEL_TEMPLATE, ensure_ascii=False))
        self.tickets = json.loads(json.dumps(_TICKET_TEMPLATE, ensure_ascii=False))
        with self._conn() as con:
            for fn, cabin, val in con.execute("SELECT flight_no, cabin, seats_left FROM flight_stock"):
                self._sync_flight(fn, cabin, val)
            for hid, rid, val in con.execute("SELECT hotel_id, room_id, stock FROM hotel_stock"):
                self._sync_hotel(hid, rid, val)
            for pid, val in con.execute("SELECT product_id, stock FROM ticket_stock"):
                self._sync_ticket(pid, val)
            bal = con.execute("SELECT balance FROM account WHERE id=1").fetchone()
            self.balance = bal[0] if bal else _BALANCE_INIT
            # 序号以既有订单数兜底，配合 next_order_no 去重循环，防重启后撞号
            self._seq = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]

    # ---- 幂等造数：重置内存 catalog + 清空重建所有表 ----
    def seed(self):
        self.flights = json.loads(json.dumps(_FLIGHT_TEMPLATE, ensure_ascii=False))
        self.hotels = json.loads(json.dumps(_HOTEL_TEMPLATE, ensure_ascii=False))
        self.tickets = json.loads(json.dumps(_TICKET_TEMPLATE, ensure_ascii=False))
        self.balance = _BALANCE_INIT
        self._seq = 0
        with self._conn() as con:
            con.execute("DELETE FROM orders")
            con.execute("DELETE FROM flight_stock")
            con.execute("DELETE FROM hotel_stock")
            con.execute("DELETE FROM ticket_stock")
            con.execute("INSERT OR REPLACE INTO account(id, balance) VALUES(1, ?)", (_BALANCE_INIT,))
            for f in self.flights:
                for c in f["cabins"]:
                    con.execute("INSERT INTO flight_stock(flight_no, cabin, seats_left) VALUES(?,?,?)",
                                (f["flight_no"], c["cabin"], c["seats_left"]))
            for h in self.hotels:
                for r in h["rooms"]:
                    con.execute("INSERT INTO hotel_stock(hotel_id, room_id, stock) VALUES(?,?,?)",
                                (h["hotel_id"], r["room_id"], r["stock"]))
            for t in self.tickets:
                con.execute("INSERT INTO ticket_stock(product_id, stock) VALUES(?,?)",
                            (t["product_id"], t["stock"]))

    def next_order_no(self, prefix):
        """重启安全：跳过与既有订单的撞号，避免重启后新单与历史单同号被静默覆盖。"""
        while True:
            self._seq += 1
            order_no = "{}{}{:04d}".format(prefix, datetime.now().strftime("%Y%m%d"), self._seq)
            if self.get_order(order_no) is None:
                return order_no

    def deadline(self, minutes=30):
        return (datetime.now() + timedelta(minutes=minutes)).isoformat()

    # ---- 订单：整笔以 JSON 落 orders 表 ----
    def get_order(self, order_no):
        with self._conn() as con:
            row = con.execute("SELECT payload FROM orders WHERE order_no=?", (order_no,)).fetchone()
        return json.loads(row[0]) if row else None

    def create_order(self, order_no, data):
        with self._conn() as con:
            con.execute(
                "INSERT OR REPLACE INTO orders(order_no, type, status, payload) VALUES(?,?,?,?)",
                (order_no, data.get("type"), data.get("status"), json.dumps(data, ensure_ascii=False)),
            )

    def update_order(self, order_no, **fields):
        order = self.get_order(order_no)
        if order is None:
            return
        order.update(fields)
        with self._conn() as con:
            con.execute("UPDATE orders SET status=?, payload=? WHERE order_no=?",
                        (order.get("status"), json.dumps(order, ensure_ascii=False), order_no))

    # ---- 余额：DB account 表为事实来源 ----
    def get_balance(self):
        with self._conn() as con:
            row = con.execute("SELECT balance FROM account WHERE id=1").fetchone()
        return row[0] if row else 0

    def set_balance(self, value):
        self.balance = value
        with self._conn() as con:
            con.execute("INSERT OR REPLACE INTO account(id, balance) VALUES(1, ?)", (value,))

    def change_balance(self, delta):
        with self._conn() as con:
            con.execute("UPDATE account SET balance = balance + ? WHERE id=1", (delta,))
        self.balance = self.get_balance()

    # ---- 库存：DB 表做增量，回填内存 catalog 保持一致 ----
    def change_flight_seats(self, flight_no, cabin, delta):
        with self._conn() as con:
            cur = con.execute("UPDATE flight_stock SET seats_left = seats_left + ? WHERE flight_no=? AND cabin=?",
                              (delta, flight_no, cabin))
            if cur.rowcount == 0:
                return None
            new = con.execute("SELECT seats_left FROM flight_stock WHERE flight_no=? AND cabin=?",
                              (flight_no, cabin)).fetchone()[0]
        self._sync_flight(flight_no, cabin, new)
        return new

    def change_hotel_room_stock(self, hotel_id, room_id, delta):
        with self._conn() as con:
            cur = con.execute("UPDATE hotel_stock SET stock = stock + ? WHERE hotel_id=? AND room_id=?",
                              (delta, hotel_id, room_id))
            if cur.rowcount == 0:
                return None
            new = con.execute("SELECT stock FROM hotel_stock WHERE hotel_id=? AND room_id=?",
                              (hotel_id, room_id)).fetchone()[0]
        self._sync_hotel(hotel_id, room_id, new)
        return new

    def change_ticket_stock(self, product_id, delta):
        with self._conn() as con:
            cur = con.execute("UPDATE ticket_stock SET stock = stock + ? WHERE product_id=?",
                              (delta, product_id))
            if cur.rowcount == 0:
                return None
            new = con.execute("SELECT stock FROM ticket_stock WHERE product_id=?", (product_id,)).fetchone()[0]
        self._sync_ticket(product_id, new)
        return new

    def set_ticket_stock(self, product_id, stock):
        with self._conn() as con:
            cur = con.execute("UPDATE ticket_stock SET stock=? WHERE product_id=?", (stock, product_id))
            hit = cur.rowcount > 0
        if hit:
            self._sync_ticket(product_id, stock)
        return hit

    # ---- 内存 catalog 回填（业务读路径读的是属性，变更后同步）----
    def _sync_flight(self, flight_no, cabin, value):
        for f in self.flights:
            if f["flight_no"] == flight_no:
                for c in f["cabins"]:
                    if c["cabin"] == cabin:
                        c["seats_left"] = value
                        return

    def _sync_hotel(self, hotel_id, room_id, value):
        for h in self.hotels:
            if h["hotel_id"] == hotel_id:
                for r in h["rooms"]:
                    if r["room_id"] == room_id:
                        r["stock"] = value
                        return

    def _sync_ticket(self, product_id, value):
        for t in self.tickets:
            if t["product_id"] == product_id:
                t["stock"] = value
                return
