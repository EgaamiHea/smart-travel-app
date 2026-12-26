# -*- coding: utf-8 -*-
"""持久层落库校验用例（P3：证明 StoreBackend 接缝可插拔、SQLite 版真把状态写进库）。

ID 段 TC-1710+：存储层。直接对 SqliteStoreBackend 做单元级校验，不依赖实时后端。
纪律：断言走"独立 sqlite3 连接"读 .db 文件，不经被测类自身方法——避免"用写入的
getter 读回"的自证假绿；同时校验内存 catalog 回填与库值一致（读写缓存不脱节）。
演进背景见 docs/架构对标-业内规范体检与持久层演进.md（P3 真库）。
"""
import json
import sqlite3

import pytest

from apps.backend.store import InMemoryStoreBackend, store
from apps.backend.sqlite_store import SqliteStoreBackend

pytestmark = pytest.mark.domain("travel-booking")


def _raw(con, sql, args=()):
    return con.execute(sql, args).fetchone()


@pytest.fixture
def sqlite_store(tmp_path):
    """独立临时库文件的 SqliteStoreBackend；用例结束随 tmp_path 自动清理。"""
    return SqliteStoreBackend(str(tmp_path / "store_test.db"))


@pytest.fixture
def raw_conn(sqlite_store):
    """另开一条只读连接直查 .db，模拟"进程外校验落库结果"。"""
    con = sqlite3.connect(sqlite_store.db_path)
    yield con
    con.close()


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1710")
def test_order_persisted_to_sqlite(sqlite_store, raw_conn):
    """TC-1710 下单/改单后，orders 表持久化行与最终状态一致。"""
    sqlite_store.create_order("FLT202701010001", {
        "order_no": "FLT202701010001", "type": "FLIGHT",
        "status": "PENDING_PAYMENT", "total_amount": 680,
    })
    sqlite_store.update_order("FLT202701010001", status="ISSUED", ticket_nos=["MU-1"])

    row = _raw(raw_conn, "SELECT status, payload FROM orders WHERE order_no=?", ("FLT202701010001",))
    assert row is not None, "订单应已落库，orders 表查无此行"
    assert row[0] == "ISSUED", "库中 status 应为 ISSUED，实际 {}".format(row[0])
    payload = json.loads(row[1])
    assert payload["ticket_nos"] == ["MU-1"], "库中票号应持久化，实际 {}".format(payload.get("ticket_nos"))


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1711")
def test_flight_seat_change_persisted_and_synced(sqlite_store, raw_conn):
    """TC-1711 扣减余票：库中 seats_left 与内存 catalog 属性同步减少。"""
    base = _raw(raw_conn, "SELECT seats_left FROM flight_stock WHERE flight_no='MU5101' AND cabin='ECONOMY'")[0]
    new = sqlite_store.change_flight_seats("MU5101", "ECONOMY", -2)

    assert new == base - 2, "变更返回值应为 {}，实际 {}".format(base - 2, new)
    db_val = _raw(raw_conn, "SELECT seats_left FROM flight_stock WHERE flight_no='MU5101' AND cabin='ECONOMY'")[0]
    assert db_val == base - 2, "库中余票应落库为 {}，实际 {}".format(base - 2, db_val)
    mem_val = sqlite_store.flights[0]["cabins"][0]["seats_left"]
    assert mem_val == db_val, "内存 catalog 应回填与库一致，内存 {} 库 {}".format(mem_val, db_val)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1712")
def test_balance_change_persisted(sqlite_store, raw_conn):
    """TC-1712 余额增量：account 表落库，get_balance 与库值一致。"""
    start = sqlite_store.get_balance()
    sqlite_store.change_balance(-1280)

    db_val = _raw(raw_conn, "SELECT balance FROM account WHERE id=1")[0]
    assert db_val == start - 1280, "库中余额应落库为 {}，实际 {}".format(start - 1280, db_val)
    assert sqlite_store.get_balance() == db_val, "get_balance 应与库一致"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1713")
def test_seed_is_idempotent_reset(sqlite_store, raw_conn):
    """TC-1713 seed() 幂等：建单/改库存后重置，订单清空、余额与库存回基线。"""
    sqlite_store.create_order("TCK202701010001", {
        "order_no": "TCK202701010001", "type": "TICKET", "status": "PENDING_PAYMENT",
    })
    sqlite_store.change_ticket_stock("T001", -5)

    sqlite_store.seed()
    again = sqlite_store.get_order("TCK202701010001")
    assert again is None, "seed 后订单应被清空，实际仍存在"
    assert sqlite_store.get_balance() == 1000000, "seed 后余额应回初始 1000000"
    db_stock = _raw(raw_conn, "SELECT stock FROM ticket_stock WHERE product_id='T001'")[0]
    assert db_stock == 500, "seed 后 T001 库存应回基线 500，实际 {}".format(db_stock)


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1714")
def test_default_store_backend_is_memory():
    """TC-1714 未设 STORE_BACKEND 时默认注入内存版——切换是配置驱动、opt-in 的。"""
    assert isinstance(store, InMemoryStoreBackend), \
        "默认 store 应为 InMemoryStoreBackend，实际 {}（检查是否误设 STORE_BACKEND 环境变量）".format(type(store).__name__)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1715")
def test_data_survives_process_restart(tmp_path):
    """TC-1715 重启不丢数据：同库文件重建实例（模拟新进程），订单/余额/库存仍在。

    第二实例代表“重启后的新进程”：读同一个 .db 文件。必须保留上一进程的写入，
    而非被启动初始化洗掉（区分于 seed() 显式重置）。
    """
    db = str(tmp_path / "restart.db")
    first = SqliteStoreBackend(db)
    first.create_order("FLT202701010001", {
        "order_no": "FLT202701010001", "type": "FLIGHT",
        "status": "ISSUED", "total_amount": 680, "ticket_nos": ["MU-1"],
    })
    first.change_flight_seats("MU5101", "ECONOMY", -3)
    first.change_balance(-680)
    seat_before = first.flights[0]["cabins"][0]["seats_left"]
    bal_before = first.get_balance()

    # 模拟重启：新实例、同库文件
    second = SqliteStoreBackend(db)
    order = second.get_order("FLT202701010001")
    assert order is not None, "重启后订单应仍存在，实际丢失（启动时被误重置）"
    assert order["status"] == "ISSUED" and order["ticket_nos"] == ["MU-1"], \
        "重启后订单字段应不变，实际 {}".format(order)
    assert second.get_balance() == bal_before, \
        "重启后余额应为 {}，实际 {}".format(bal_before, second.get_balance())
    assert second.flights[0]["cabins"][0]["seats_left"] == seat_before, \
        "重启后内存 catalog 库存应从库复原为 {}，实际 {}".format(
            seat_before, second.flights[0]["cabins"][0]["seats_left"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1716")
def test_order_no_unique_across_restart(tmp_path):
    """TC-1716 跨重启不撞号：重启后生成的新订单号不得与历史单重复（防静默覆盖）。"""
    db = str(tmp_path / "uniq.db")
    first = SqliteStoreBackend(db)
    no1 = first.next_order_no("FLT")
    first.create_order(no1, {"order_no": no1, "type": "FLIGHT", "status": "PENDING_PAYMENT"})

    second = SqliteStoreBackend(db)  # 重启：_seq 从既有订单数兜底
    no2 = second.next_order_no("FLT")
    assert no1 != no2, "重启后新单号不应与历史单撞号，均为 {}".format(no1)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1717")
def test_explicit_reset_still_wipes_persisted(tmp_path):
    """TC-1717 重置与重启分道：/api/admin/reset 走的 seed() 仍应清库回基线（测试隔离不变）。"""
    db = str(tmp_path / "reset.db")
    first = SqliteStoreBackend(db)
    first.create_order("FLT202701010050", {"order_no": "FLT202701010050", "type": "FLIGHT", "status": "ISSUED"})

    # 显式重置（测试 setup 会走这个路径）必须把重启保留的数据也擦干净
    SqliteStoreBackend(db).seed()
    after = SqliteStoreBackend(db)
    assert after.get_order("FLT202701010050") is None, "seed() 应清空订单（测试隔离），重启保留不得牺牲重置语义"
    assert after.get_balance() == 1000000, "seed() 后余额应回基线"
