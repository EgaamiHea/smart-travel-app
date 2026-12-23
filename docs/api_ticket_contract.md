---
title: 门票玩乐接口契约草案
owner: order-qa
status: draft
last_reviewed: 2026-12-08
scope: docs/api_ticket_contract.md
---

# 门票玩乐接口契约草案 v0.1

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
| 1202 | 404 | 商品不存在 |
| 1203 | 409 | 库存不足 |
| 2001 | 404 | 订单不存在 |
| 2002 | 409 | 订单状态不允许该操作 |
| 3001 | 409 | 账户余额不足 |
| 5000 | 500 | 服务内部错误 |

## 1. 商品搜索 POST /api/ticket/search

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| city | string | 是 | 目的地城市 |
| category | string | 否 | 分类 `SCENIC/DAY_TOUR/SHOW`，缺省返回全部 ❓ 缺省行为 |
| keyword | string | 否 | 名称关键词 |
| date | string | 否 | 游玩日期 `YYYY-MM-DD`（不传则查所有可订日期） |

响应 data：

```
[{product_id, name, category, city, price, stock, rating, tags:[string]}]
```

## 2. 商品详情 GET /api/ticket/{product_id}

响应 data：

```
{product_id, name, category, city, price, stock, description,
 open_time, address, refund_policy, dates:[{date, stock, price}]}
```

## 3. 创建门票订单 POST /api/ticket/orders

请求参数：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| product_id | string | 是 | 商品 ID |
| visit_date | string | 是 | 游玩日期 `YYYY-MM-DD` |
| quantity | int | 是 | 数量（1~20） |
| visitor_name | string | 是 | 取票人姓名 |
| contact_mobile | string | 是 | 联系手机（11 位） |

响应 data：`{order_no, status: "PENDING_PAYMENT", total_amount, deadline}`

## 4. 订单支付 POST /api/ticket/orders/{order_no}/pay

请求参数：`{pay_method: "BALANCE/ALIPAY/WECHAT"}` ❓ 聚合支付范围

响应 data：`{order_no, status: "ISSUED", ticket_codes: [string]}`

## 5. 订单详情 GET /api/ticket/orders/{order_no}

`status` 枚举：`PENDING_PAYMENT / ISSUED / USED / CANCELLED / REFUNDED`

## 6. 退款 POST /api/ticket/orders/{order_no}/refund

请求参数：`{reason}`（选填）

响应 data：`{order_no, status: "REFUNDED", refund_amount}`

退款规则（草案）：未使用（`ISSUED`）可退；游玩日前 48h 以上全退，48h 内退 70%，过期不退 ❓ 分档规则。

## 待确认清单

- ❓ category 缺省值行为
- ❓ 聚合支付方式枚举范围
- ❓ 退款分档规则（拟按游玩前 48h 分档）
- ❓ 门票核销方式（ticket_codes 是否支持线下核销回写 `USED`）
