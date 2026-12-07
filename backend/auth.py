# -*- coding: utf-8 -*-
"""Bearer 鉴权与统一响应信封。"""
import functools
import os

from flask import jsonify, request


API_TOKEN = os.environ.get("API_TOKEN", "dev-token")


def ok(data=None, message="success"):
    return jsonify({"code": 0, "message": message, "data": data}), 200


def err(code, message, http=400):
    return jsonify({"code": code, "message": message, "data": None}), http


def require_token(view):
    """校验 Authorization: Bearer {API_TOKEN}，失败返回 HTTP 401（不走信封）。"""

    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        auth = request.headers.get("Authorization", "")
        if not auth.startswith("Bearer ") or auth[7:] != API_TOKEN:
            return jsonify({"code": 401, "message": "unauthorized", "data": None}), 401
        return view(*args, **kwargs)

    return wrapper


def get_body():
    """读取 JSON 请求体，异常时返回 None。"""
    try:
        return request.get_json(force=True) or {}
    except Exception:
        return None
