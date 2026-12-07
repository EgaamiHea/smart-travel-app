# -*- coding: utf-8 -*-
"""测试装配层：夹具与全局配置注入。

依赖方向单向：用例 → conftest fixtures → apis/config 封装层，不反向引用被测代码。
"""
import pytest
from playwright.sync_api import sync_playwright

from apis.ai_admin_api import AdminApi, AiApi
from apis.base_api import ApiClient
from apis.flight_api import FlightApi
from apis.hotel_api import HotelApi
from apis.ticket_api import TicketApi
from config.settings import settings


@pytest.fixture(scope="session")
def _playwright():
    """会话级 playwright 实例，所有 request context 共享（Sync API 不允许多个实例）。"""
    with sync_playwright() as p:
        yield p


@pytest.fixture(scope="session")
def api_context(_playwright):
    """会话级 API 请求上下文（复用 Playwright APIRequestContext）。"""
    if not settings.ready:
        pytest.skip("BASE_URL/API_TOKEN 未配置（检查 .env）")
    context = _playwright.request.new_context(
        base_url=settings.BASE_URL,
        extra_http_headers={"Authorization": "Bearer " + settings.API_TOKEN},
    )
    yield context
    context.dispose()


@pytest.fixture(scope="session")
def api_client(api_context):
    return ApiClient(api_context)


@pytest.fixture(scope="session")
def flight_api(api_client):
    return FlightApi(api_client)


@pytest.fixture(scope="session")
def hotel_api(api_client):
    return HotelApi(api_client)


@pytest.fixture(scope="session")
def ticket_api(api_client):
    return TicketApi(api_client)


@pytest.fixture(scope="session")
def ai_api(api_client):
    return AiApi(api_client)


@pytest.fixture(scope="session")
def admin_api(api_client):
    return AdminApi(api_client)


@pytest.fixture(scope="session")
def anonymous_client(_playwright):
    """无鉴权头的裸客户端，仅供鉴权用例验证 401。"""
    if not settings.ready:
        pytest.skip("BASE_URL/API_TOKEN 未配置（检查 .env）")
    context = _playwright.request.new_context(base_url=settings.BASE_URL)
    yield ApiClient(context)
    context.dispose()


@pytest.fixture(autouse=True)
def _clean_env(api_client):
    """用例结束后重置 Mock 数据（幂等造数，保证用例间不串扰）。"""
    yield
    api_client.post("/api/admin/reset", {})
