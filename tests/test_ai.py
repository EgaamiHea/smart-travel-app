# -*- coding: utf-8 -*-
"""AI 行程助手用例。

双模式断言策略：
- mock 模式（未配置 DEEPSEEK_API_KEY）：结构断言，确定性输出；
- llm 模式（配置 key）：降级为结构断言（mode/itinerary 字段存在），不校验内容。
"""
import pytest

pytestmark = pytest.mark.domain("travel-booking")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1301")
def test_ai_plan_mock_mode_returns_itinerary(ai_api):
    """TC-1301 P0 行程规划：mock 模式返回天数对应的行程结构。"""
    status, body = ai_api.plan("帮我规划上海3天亲子游", city="上海", days=3)
    assert status == 200 and body.get("code") is None, "AI 接口不走信封，实际 {}/{}".format(status, body)
    assert body["mode"] in ("mock", "llm"), "mode 应为 mock/llm，实际 {}".format(body["mode"])
    plan = body["plan"]
    assert len(plan["itinerary"]) == 3, "行程天数应 3，实际 {}".format(len(plan["itinerary"]))
    for day in plan["itinerary"]:
        assert day["day"] and isinstance(day["items"], list), "每天应有 day 与 items 列表"


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1302")
def test_ai_plan_missing_query(ai_api):
    """TC-1302 P1 query 缺失返回 1001。"""
    status, body = ai_api.plan("")
    assert status == 400, "HTTP 状态码应 400，实际 {}".format(status)
    assert body["code"] == 1001, "业务码应 1001，实际 {}".format(body["code"])


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1303")
def test_ai_plan_days_out_of_range_falls_back(ai_api):
    """TC-1303 P1 days 越界（10）回落默认 3 天。"""
    status, body = ai_api.plan("规划行程", city="上海", days=10)
    assert status == 200, "HTTP 状态码应 200，实际 {}".format(status)
    assert len(body["plan"]["itinerary"]) <= 3, "越界 days 应回落默认天数"
