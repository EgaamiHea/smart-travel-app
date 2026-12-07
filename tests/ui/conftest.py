# -*- coding: utf-8 -*-
"""UI 用例装配：前置重置 Mock 数据，保证断言基于确定性造数（幂等）。"""
import pytest


@pytest.fixture(autouse=True)
def _reset_before_ui(admin_api):
    status, body = admin_api.reset()
    assert status == 200 and body["code"] == 0, "环境重置失败: {}".format(body)
