# -*- coding: utf-8 -*-
"""接口响应结构的 JSON Schema 定义（机器可校验契约）。

基准：docs/api_*_contract.md 与后端实现 apps/backend/{flight,hotel,ticket}.py 的实际返回字段。
用途：test_contract_schema.py 用它对响应做结构校验——字段缺失 / 类型错 / 枚举越界都会被抓，
补齐"契约是纯人读 Markdown、无自动校验"的缺口（见 docs/架构对标-…md A 类体检）。

纪律：仅对契约已明确的字段做约束；契约未定义项（如 order_no 精确格式，需求确认单 Q2 ❓）
只断言已知前缀，不把未定当已知，避免把偶然行为固化成契约。
"""

# 通用响应信封：ok()/err() 均为 {code:int, message:str, data:any}
ENVELOPE_SCHEMA = {
    "type": "object",
    "required": ["code", "message", "data"],
    "properties": {
        "code": {"type": "integer"},
        "message": {"type": "string"},
        "data": {},
    },
}

# 错误信封：err() → code 非 0、data 恒为 null
ERROR_BODY_SCHEMA = {
    "type": "object",
    "required": ["code", "message", "data"],
    "properties": {
        "code": {"type": "integer", "minimum": 1},
        "message": {"type": "string", "minLength": 1},
        "data": {"type": "null"},
    },
}

_CABIN_ENUM = ["ECONOMY", "BUSINESS", "FIRST"]

FLIGHT_SEARCH_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "required": ["flight_no", "airline", "dep_airport", "arr_airport",
                     "dep_time", "arr_time", "aircraft", "cabins"],
        "properties": {
            "flight_no": {"type": "string", "minLength": 1},
            "airline": {"type": "string"},
            "dep_airport": {"type": "string"},
            "arr_airport": {"type": "string"},
            "dep_time": {"type": "string"},
            "arr_time": {"type": "string"},
            "aircraft": {"type": "string"},
            "cabins": {
                "type": "array", "minItems": 1,
                "items": {
                    "type": "object",
                    "required": ["cabin", "price", "seats_left"],
                    "properties": {
                        "cabin": {"enum": _CABIN_ENUM},
                        "price": {"type": "integer", "minimum": 0},
                        "seats_left": {"type": "integer", "minimum": 0},
                    },
                },
            },
        },
    },
}

FLIGHT_ORDER_CREATE_SCHEMA = {
    "type": "object",
    "required": ["order_no", "status", "total_amount", "deadline"],
    "properties": {
        "order_no": {"type": "string", "pattern": "^FLT"},  # 精确格式契约未定(Q2)，只校前缀
        "status": {"const": "PENDING_PAYMENT"},
        "total_amount": {"type": "integer", "minimum": 0},
        "deadline": {"type": "string", "minLength": 1},
    },
}

FLIGHT_PAY_SCHEMA = {
    "type": "object",
    "required": ["order_no", "status", "ticket_nos"],
    "properties": {
        "order_no": {"type": "string"},
        "status": {"const": "ISSUED"},
        "ticket_nos": {"type": "array", "minItems": 1, "items": {"type": "string"}},
    },
}

FLIGHT_DETAIL_SCHEMA = {
    "type": "object",
    "required": ["order_no", "flight_no", "status", "total_amount",
                 "passengers", "ticket_nos", "created_at"],
    "properties": {
        "order_no": {"type": "string"},
        "flight_no": {"type": "string"},
        "status": {"enum": ["PENDING_PAYMENT", "ISSUED", "REFUNDED"]},
        "total_amount": {"type": "integer", "minimum": 0},
        "passengers": {
            "type": "array", "minItems": 1,
            "items": {"type": "object", "required": ["name", "id_card"]},
        },
        "ticket_nos": {"type": "array", "items": {"type": "string"}},
        "created_at": {"type": "string"},
    },
}

FLIGHT_REFUND_SCHEMA = {
    "type": "object",
    "required": ["order_no", "status", "refund_amount"],
    "properties": {
        "order_no": {"type": "string"},
        "status": {"const": "REFUNDED"},
        "refund_amount": {"type": "integer", "minimum": 0},
    },
}

HOTEL_SEARCH_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "required": ["hotel_id", "name", "star", "address", "rating", "min_price", "tags"],
        "properties": {
            "hotel_id": {"type": "string", "minLength": 1},
            "name": {"type": "string"},
            "star": {"enum": ["FIVE", "FOUR", "THREE", "TWO", "ONE"]},
            "address": {"type": "string"},
            "rating": {"type": "number"},
            "min_price": {"type": "integer", "minimum": 0},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
    },
}

TICKET_SEARCH_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "required": ["product_id", "name", "category", "city", "price", "stock", "rating", "tags"],
        "properties": {
            "product_id": {"type": "string", "minLength": 1},
            "name": {"type": "string"},
            "category": {"type": "string"},
            "city": {"type": "string"},
            "price": {"type": "integer", "minimum": 0},
            "stock": {"type": "integer", "minimum": 0},
            "rating": {"type": "number"},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
    },
}
