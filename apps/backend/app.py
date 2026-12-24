# -*- coding: utf-8 -*-
"""Flask Mock 后端入口。

启动：python -m apps.backend.app（默认 127.0.0.1:8000，MOCK_PORT 可覆盖）
"""
import os

from flask import Flask

from .auth import err, ok, require_token
from .flight import bp as flight_bp
from .hotel import bp as hotel_bp
from .store import store
from .ticket import bp as ticket_bp
from .ai_agent import ai_bp

_DEBUG_API_LOG = os.environ.get("DEBUG_API_LOG") == "1"
# 深度排障逃生开关：显式 DEBUG_API_LOG_FULL=1 才打印未脱敏原文，仅限本地、用完即关。
_DEBUG_API_LOG_FULL = os.environ.get("DEBUG_API_LOG_FULL") == "1"

# 调试日志中需脱敏的 PII 字段名关键词（key 小写后包含任一 token 即脱敏，兼容 contact_mobile 等变体）。
_PII_TOKENS = ("name", "mobile", "phone", "id_card", "idcard", "identity")


def _is_pii(key):
    """字段名是否命中 PII（子串匹配，宁可多脱敏不漏）。"""
    k = key.lower()
    return any(t in k for t in _PII_TOKENS)


def _mask_value(key, value):
    """按字段类型对单个 PII 值做掩码，保留可读前/后缀便于排查。"""
    s = value if isinstance(value, str) else str(value)
    k = key.lower()
    if "id_card" in k or "idcard" in k or "identity" in k:
        return s[:6] + "*" * max(0, len(s) - 10) + s[-4:] if len(s) >= 11 else "*" * len(s)
    if "mobile" in k or "phone" in k:
        return s[:3] + "****" + s[-4:] if len(s) >= 8 else "*" * len(s)
    # name 等：仅保留首字符
    return s[0] + "*" * max(1, len(s) - 1) if s else s


def _mask_pii(obj):
    """递归复制并脱敏 dict/list 中的 PII 字段；不修改原对象，仅供打印。"""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if _is_pii(k) and isinstance(v, str):
                out[k] = _mask_value(k, v)
            else:
                out[k] = _mask_pii(v)
        return out
    if isinstance(obj, list):
        return [_mask_pii(x) for x in obj]
    return obj


def create_app():
    app = Flask(__name__)
    app.register_blueprint(flight_bp)
    app.register_blueprint(hotel_bp)
    app.register_blueprint(ticket_bp)
    app.register_blueprint(ai_bp)

    @app.after_request
    def allow_cors(resp):
        """Flutter Web 跨端口访问 Mock 后端所需（开发/测试环境放行）。"""
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
        return resp

    if _DEBUG_API_LOG:
        @app.after_request
        def log_api(resp):
            """仅调试：DEBUG_API_LOG=1 时打印 API 请求/响应（PII 默认脱敏）。

            深度排障需看原文时额外设 DEBUG_API_LOG_FULL=1，仅限本地、用完即关。
            """
            from flask import request
            if request.path.startswith("/api/"):
                print("[API] {} {}".format(request.method, request.path), flush=True)
                if _DEBUG_API_LOG_FULL:
                    body_in, body_out = request.get_json(silent=True), resp.get_json()
                else:
                    body_in = _mask_pii(request.get_json(silent=True))
                    body_out = _mask_pii(resp.get_json())
                if request.method == "POST":
                    print("  请求体:", body_in, flush=True)
                print("  响应体:", body_out, flush=True)
            return resp

    @app.route("/api/<path:path>", methods=["OPTIONS"])
    @app.route("/<path:path>", methods=["OPTIONS"])
    def preflight(path):
        return ok({"message": "preflight ok"})

    @app.route("/healthz")
    def healthz():
        return ok({"status": "UP"})

    @app.route("/api/account/balance")
    @require_token
    def balance():
        return ok({"balance": store.balance})

    @app.route("/api/admin/reset", methods=["POST"])
    def reset():
        """幂等造数入口：清空重建基线数据，测试前后调用保证环境干净。"""
        store.seed()
        return ok({"message": "reset done"})

    @app.route("/api/admin/balance", methods=["POST"])
    def set_balance():
        """测试造数：设置账户余额（幂等，配合余额不足场景）。"""
        from flask import request
        body = request.get_json(force=True) or {}
        balance = body.get("balance")
        if not isinstance(balance, int) or balance < 0:
            return err(1001, "balance 应为非负整数")
        store.balance = balance
        return ok({"balance": store.balance})

    @app.route("/api/admin/stock", methods=["POST"])
    def set_stock():
        """测试造数：设置门票商品库存（幂等，配合库存不足场景）。"""
        from flask import request
        body = request.get_json(force=True) or {}
        product_id = body.get("product_id")
        stock = body.get("stock")
        if not product_id or not isinstance(stock, int) or stock < 0:
            return err(1001, "product_id/stock 必填且 stock 非负")
        for t in store.tickets:
            if t["product_id"] == product_id:
                t["stock"] = stock
                return ok({"product_id": product_id, "stock": stock})
        return err(1202, "商品不存在", http=404)

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("MOCK_PORT", "8000"))
    # debug 默认关闭：Flask reloader 在长驻脚本下偶发 master 持 socket 不应答；
    # 需要热重载时显式 FLASK_DEBUG=1 启动。
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=port, debug=debug)
