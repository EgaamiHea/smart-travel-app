---
title: 机票接口契约草案
owner: order-qa
status: draft
last_reviewed: 2026-12-08
scope: docs/api_flight_contract.md
---

# 机票接口契约草案 v0.2

> 本契约为测试侧起草的接口约定，作为 Mock 后端实现与用例断言的唯一基准。
> 未确认项以 ❓ 标注并集中列于文末「待确认清单」，确认后升版回填。
> v0.2：新增「6. 机票改签」（配合需求 TC-2001~2003，SOP 任务 7 演练）。

## 通用约定

- URL 前缀：`BASE_URL`（默认 `http://127.0.0.1:8000`）
- Content-Type：`application/json; charset=utf-8`
- Authorization：`Bearer {API_TOKEN}`（所有业务接口需要；未携带/错误返回 HTTP 401）
- 统一响应信封：`{code, message, data}`；`code=0` 业务成功，非 0 为业务错误（`data=null`）；HTTP 层 401/404/500 与业务码互不混淆 ❓ 401 是否走信封

## 错误码表

| code | HTTP | 含义 |
|---|---|---|
| 0 | 200 | 成功 |
| 1001 | 400 | 参数缺失/格式错误 |
| 1002 | 404 | 航班不存在 |
| 2001 | 404 | 订单不存在 |
| 2002 | 409 | 订单状态不允许该操作 |
| 2003 | 409 | 该航班该舱位余票不足 |
| 3001 | 409 | 账户余额不足 |
| 5000 | 500 | 服务内部错误 |

## 1. 航班搜索 POST /api/flight/search

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| dep_city | string | 是 | 出发城市（如 "上海"） |
| arr_city | string | 是 | 到达城市（如 "北京"） |
| dep_date | string | 是 | 出发日期 `YYYY-MM-DD` |
| cabin | string | 否 | 舱位 `ECONOMY/BUSINESS/FIRST`，缺省 ECONOMY ❓ 缺省行为 |
| sort | string | 否 | 排序 `price_asc/price_desc/dep_time`，缺省 `dep_time` |

响应 data：

```
[{flight_no, airline, dep_airport, arr_airport, dep_time, arr_time,
  cabins:[{cabin, price, seats_left}], aircraft}]
```

字段说明：`price` 单位元（整数）；`seats_left` 余票数（0 表示售罄）。

## 2. 创建机票订单 POST /api/flight/orders

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| flight_no | string | 是 | 航班号（如 "MU5101"） |
| cabin | string | 是 | 舱位 |
| passengers | array | 是 | 乘机人列表，1~9 人 |
| passengers[].name | string | 是 | 姓名 |
| passengers[].id_card | string | 是 | 证件号（18 位） |
| contact_mobile | string | 是 | 联系手机（11 位） |

响应 data：`{order_no, status: "PENDING_PAYMENT", total_amount, deadline}`

`deadline` 为支付截止时间（ISO8601），超时未支付订单自动取消 ❓ 超时时间长度。

## 3. 订单支付 POST /api/flight/orders/{order_no}/pay

请求参数：`{pay_method: "BALANCE/ALIPAY/WECHAT"}` ❓ 聚合支付范围

响应 data：`{order_no, status: "ISSUED", ticket_nos: [string]}`（支付即出票）

## 4. 订单详情 GET /api/flight/orders/{order_no}

响应 data：`{order_no, flight_no, status, total_amount, passengers, ticket_nos, created_at}`

`status` 枚举：`PENDING_PAYMENT / ISSUED / CANCELLED / REFUNDED`

## 5. 退票 POST /api/flight/orders/{order_no}/refund

请求参数：`{reason}`（选填）

响应 data：`{order_no, status: "REFUNDED", refund_amount}`

退票规则（草案）：`ISSUED` 状态可退；退款金额 = 票面价 × 80%（❓ 手续费比例按起飞前时间分档）。

## 6. 机票改签 POST /api/flight/orders/{order_no}/change

前置条件：订单 `status=ISSUED`（未出行）。

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| new_flight_no | string | 是 | 目标航班号（如 "HO1251"） |
| new_cabin | string | 否 | 目标舱位 `ECONOMY/BUSINESS/FIRST`，缺省与原订单舱位一致 |

响应 data：`{order_no, status: "ISSUED", new_flight_no, price_diff}`

改签规则（草案）：
- `price_diff = (新舱位票价 - 原舱位票价) × 乘机人数`；为正需补差价（余额不足返回 3001），为负退回余额。
- 改签成功后：订单 `flight_no`/`cabin` 更新为目标航班，`ticket_nos` 重新生成；原航班该舱位余票归还，目标航班该舱位余票扣减。
- 错误码：订单不存在 2001；状态非 ISSUED 2002；目标航班/舱位不存在 1002；目标舱位余票不足 2003。

## 待确认清单

- ❓ 401 响应是否走统一信封
- ❓ cabin 缺省值行为
- ❓ 订单超时未支付自动取消的时长
- ❓ 聚合支付方式枚举范围
- ❓ 退票手续费分档规则（拟按起飞前 24h/2h 分档）
- ❓ 改签是否收手续费（拟与退票同口径分档）
