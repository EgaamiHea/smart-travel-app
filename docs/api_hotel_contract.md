---
title: 酒店接口契约草案
owner: order-qa
status: draft
last_reviewed: 2026-12-08
scope: docs/api_hotel_contract.md
---

# 酒店接口契约草案 v0.1

> 本契约为测试侧起草的接口约定，作为 Mock 后端实现与用例断言的唯一基准。
> 未确认项以 ❓ 标注并集中列于文末「待确认清单」，确认后升版回填。

## 通用约定

- URL 前缀：`BASE_URL`（默认 `http://127.0.0.1:8000`）
- Content-Type：`application/json; charset=utf-8`
- Authorization：`Bearer {API_TOKEN}`（所有业务接口需要；未携带/错误返回 HTTP 401）
- 统一响应信封：`{code, message, data}`；`code=0` 业务成功，非 0 为业务错误（`data=null`）

## 错误码表

| code | HTTP | 含义 |
|---|---|---|
| 0 | 200 | 成功 |
| 1001 | 400 | 参数缺失/格式错误 |
| 1102 | 404 | 酒店不存在 |
| 1103 | 409 | 房型库存不足 |
| 2001 | 404 | 订单不存在 |
| 2002 | 409 | 订单状态不允许该操作 |
| 3001 | 409 | 账户余额不足 |
| 5000 | 500 | 服务内部错误 |

## 1. 酒店搜索 POST /api/hotel/search

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| city | string | 是 | 城市（如 "上海"） |
| check_in | string | 是 | 入住日期 `YYYY-MM-DD` |
| check_out | string | 是 | 离店日期 `YYYY-MM-DD`，必须晚于 check_in |
| keyword | string | 否 | 酒店名关键词 |
| star | string | 否 | 星级过滤 `THREE/FOUR/FIVE` |
| price_min / price_max | int | 否 | 价格区间（元） |
| sort | string | 否 | 排序 `price_asc/price_desc/rating`，缺省 `rating` |

响应 data：

```
[{hotel_id, name, star, address, rating, min_price, tags:[string]}]
```

## 2. 酒店详情 GET /api/hotel/{hotel_id}

响应 data：

```
{hotel_id, name, star, address, rating, facilities:[string],
 rooms:[{room_id, name, price, stock, breakfast}], reviews_count}
```

## 3. 创建酒店订单 POST /api/hotel/orders

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| hotel_id | string | 是 | 酒店 ID |
| room_id | string | 是 | 房型 ID |
| check_in / check_out | string | 是 | 入住/离店日期 |
| guest_name | string | 是 | 入住人姓名 |
| contact_mobile | string | 是 | 联系手机（11 位） |
| rooms | int | 是 | 房间数（1~5） |

响应 data：`{order_no, status: "PENDING_PAYMENT", total_amount, deadline}`

## 4. 订单支付 POST /api/hotel/orders/{order_no}/pay

请求参数：`{pay_method: "BALANCE/ALIPAY/WECHAT"}` ❓ 聚合支付范围

响应 data：`{order_no, status: "CONFIRMED", confirm_no}`

## 5. 订单详情 GET /api/hotel/orders/{order_no}

`status` 枚举：`PENDING_PAYMENT / CONFIRMED / CHECKED_IN / COMPLETED / CANCELLED`

## 6. 退订 POST /api/hotel/orders/{order_no}/cancel

请求参数：`{reason}`（选填）

响应 data：`{order_no, status: "CANCELLED", refund_amount}`

退订规则（草案）：`CONFIRMED` 状态可退；入住前 24h 以上全退，24h 内退 50% ❓ 分档规则。

## 7. 点评 POST /api/hotel/orders/{order_no}/review

请求参数：`{rating: 1~5, content}`（仅 `COMPLETED` 状态可评）

响应 data：`{review_id, hotel_id, rating, content}`

## 待确认清单

- ❓ 聚合支付方式枚举范围
- ❓ 退订手续费分档规则（拟按入住前 24h 分档）
- ❓ 点评是否支持追评/商家回复
