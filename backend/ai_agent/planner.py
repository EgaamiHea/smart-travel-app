# -*- coding: utf-8 -*-
"""AI 行程助手。

双模式设计（面试可讲点）：
- llm 模式：配置 DEEPSEEK_API_KEY 时代理 DeepSeek chat/completions；
- mock 模式：未配置 key 时走规则模板生成确定性行程，供自动化测试稳定断言。
响应携带 mode 字段，用例按 mode 走不同断言策略。
"""
import json
import os

import requests
from flask import Blueprint, request

from ..auth import err, get_body, ok, require_token

ai_bp = Blueprint("ai", __name__, url_prefix="/api/ai")

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

# 规则模板池（mock 模式）：城市 -> 行程骨架
_MOCK_TEMPLATES = {
    "上海": [
        ("第一天", ["外滩夜景漫步", "入住外滩悦居酒店（豪华江景房）"]),
        ("第二天", ["上海迪士尼乐园全天游玩", "乐园内晚餐"]),
        ("第三天", ["城隍庙与豫园游览", "返程前外滩夜游一日游"]),
    ],
    "北京": [
        ("第一天", ["故宫博物院", "景山公园俯瞰全景"]),
        ("第二天", ["八达岭长城一日游", "鸟巢水立方夜景"]),
        ("第三天", ["颐和园", "返程前国贸商圈购物"]),
    ],
    "深圳": [
        ("第一天", ["深圳湾公园", "入住酒店休息"]),
        ("第二天", ["欢乐谷一日游"]),
    ],
    "default": [
        ("第一天", ["抵达目的地，办理酒店入住", "市区漫步"]),
        ("第二天", ["热门景点游玩"]),
        ("第三天", ["返程"]),
    ],
}

_SYSTEM_PROMPT = (
    "你是专业旅行行程规划助手。根据用户需求输出 JSON，格式："
    '{"itinerary": [{"day": "第一天", "items": ["活动1", "活动2"]}], "tips": ["建议1"]}。'
    "只输出 JSON，不要其他文字。"
)


def _mock_plan(city, days):
    tpl = _MOCK_TEMPLATES.get(city) or _MOCK_TEMPLATES["default"]
    itinerary = [{"day": day, "items": items} for day, items in tpl[:days]]
    return {
        "mode": "mock",
        "plan": {
            "city": city,
            "days": len(itinerary),
            "itinerary": itinerary,
            "tips": ["行程供参考，具体商品可在一键下单中预订"],
        },
    }


def _llm_plan(query, city, days):
    user_content = "目的地：{}；天数：{}；需求：{}".format(city or "待定", days, query)
    try:
        resp = requests.post(
            DEEPSEEK_BASE_URL.rstrip("/") + "/chat/completions",
            headers={
                "Authorization": "Bearer " + DEEPSEEK_API_KEY,
                "Content-Type": "application/json",
            },
            json={
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_content},
                ],
                "temperature": 0.7,
            },
            timeout=30,
        )
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        plan = json.loads(content)
        return {"mode": "llm", "plan": {"city": city, "days": days, **plan}}
    except Exception as exc:  # LLM 不可用时降级 mock，保证服务可用
        plan = _mock_plan(city, days)
        plan["mode"] = "mock"
        plan["fallback_reason"] = "llm unavailable: {}".format(type(exc).__name__)
        return plan


@ai_bp.route("/plan", methods=["POST"])
@require_token
def plan():
    body = get_body()
    if body is None:
        return err(1001, "invalid json")
    query = body.get("query")
    if not query:
        return err(1001, "query 必填")
    city = body.get("city") or ""
    days = body.get("days")
    if not isinstance(days, int) or not 1 <= days <= 7:
        days = 3

    if DEEPSEEK_API_KEY:
        return ok(_llm_plan(query, city, days))
    return ok(_mock_plan(city, days))
