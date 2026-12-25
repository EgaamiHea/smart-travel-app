# -*- coding: utf-8 -*-
"""数据层契约（持久层接缝）。

对标业内"依赖倒置"：业务代码面向 `StoreBackend` 接口编程，不绑死具体存储实现。
- 当前唯一实现是内存版 `InMemoryStoreBackend`（见 store.py）。
- 未来接真库时，新增 `class SqliteStoreBackend(StoreBackend)` 替换注入即可，
  调用方（flight/hotel/ticket 蓝图）无需改动。

演进路线见 docs/架构对标-业内规范体检与持久层演进.md（P1 立接缝）。
"""
from abc import ABC, abstractmethod


class StoreBackend(ABC):
    """进程内/落库存储的统一契约。

    属性契约（内存版直接在实例上维护；真库版应改为方法访问，见 P2 调用点收敛）：
        flights / hotels / tickets: 商品基线列表
        orders:  {order_no: 订单dict}
        balance: 账户余额（元）
    """

    # ---- 属性契约（仅声明，供实现方对齐；不在此赋值）----
    flights: list
    hotels: list
    tickets: list
    orders: dict
    balance: int

    @abstractmethod
    def seed(self):
        """幂等造数：清空全部数据再重建基线，可重复调用。"""

    @abstractmethod
    def next_order_no(self, prefix):
        """生成订单号。真库/分布式版应换成雪花/号段以保证全局唯一（见需求确认单 Q2）。"""

    @abstractmethod
    def deadline(self, minutes=30):
        """相对当前时间 +minutes 的 ISO 截止时间。"""
