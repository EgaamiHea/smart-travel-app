# -*- coding: utf-8 -*-
"""API 客户端基类：包装外部注入的请求上下文（Playwright APIRequestContext）。

分层约定：URL 拼接与请求发送只出现在 tests/api/clients/ 内，用例层只调用语义化方法。
"""


class ApiClient(object):
    def __init__(self, request_context):
        self._rc = request_context

    def post(self, path, payload=None):
        resp = self._rc.post(path, data=payload)
        body = None
        try:
            body = resp.json()
        except Exception:
            body = resp.text()
        return resp.status, body

    def get(self, path):
        resp = self._rc.get(path)
        body = None
        try:
            body = resp.json()
        except Exception:
            body = resp.text()
        return resp.status, body
