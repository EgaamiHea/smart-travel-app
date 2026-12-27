# -*- coding: utf-8 -*-
"""机票域契约业务事实常量（单一真相源，api/ui 用例共享）。

出处：docs/api_flight_contract.md（v0.2）。本模块只放"契约规定的业务事实/期望值基准"
（票价、退款率、航班号、舱位），不放测试输入（PASSENGER/MOBILE）或造数意图值
（INIT_BALANCE）——后者单文件自用，保留在各用例 inline，避免过度抽象。

契约票价/费率/航班调整时只改本模块一处，杜绝跨文件漂移（曾出现 FARE/REFUND_RATE
在 tests/api/test_flight.py 与 tests/ui/test_ui_flight.py 各定义一份）。
"""

# ── 契约第3节：航班与舱位基线 ──
FLIGHT_NO = "MU5101"         # 练手航班（上海→北京）
CABIN = "ECONOMY"            # 经济舱
CABIN_BUSINESS = "BUSINESS"  # 商务舱（TC-1013 库存扣减用）
FARE = 680                   # MU5101 经济舱票价（期望值以契约为准，不从被测系统取数）
SOLD_OUT_FLIGHT = "CA1832"   # 经济舱余票 0 的售罄航班
TARGET_FLIGHT = "HO1251"     # 契约第6节：改签目标航班（上海→深圳）
TARGET_FARE = 520            # HO1251 经济舱票价（改签差价 = TARGET_FARE - FARE）

# ── 契约第5节：退款比例 ──
REFUND_RATE = 0.8            # 退票退 80%，向下取整（❓分档规则待定，变更只改这里）