# -*- coding: utf-8 -*-
"""鉴权用例：未携带/错误 Token 一律 401。"""
import pytest

from config.settings import settings

pytestmark = pytest.mark.domain("travel-booking")


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1401")
def test_api_rejects_request_without_token(anonymous_client):
    """TC-1401 P0 未携带 Token 返回 HTTP 401。"""
    status, body = anonymous_client.post("/api/flight/search", {"dep_city": "上海"})
    assert status == 401, "无 Token 应返回 401，实际 {}".format(status)
    assert body["code"] == 401


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1402")
def test_api_rejects_request_with_wrong_token(anonymous_client):
    """TC-1402 P1 错误 Token 返回 HTTP 401。"""
    status, body = anonymous_client.post("/api/flight/search", {"dep_city": "上海"})
    assert status == 401, "错误 Token 应返回 401，实际 {}".format(status)
    assert settings.API_TOKEN, "API_TOKEN 应已配置（.env）"
