# -*- coding: utf-8 -*-
"""Flask Mock 后端入口。

启动：python -m backend.app（默认 127.0.0.1:8000，MOCK_PORT 可覆盖）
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
            """仅调试：DEBUG_API_LOG=1 时打印 API 请求/响应。"""
            from flask import request
            if request.path.startswith("/api/"):
                print("[API] {} {}".format(request.method, request.path), flush=True)
                if request.method == "POST":
                    print("  请求体:", request.get_json(silent=True), flush=True)
                print("  响应体:", resp.get_json(), flush=True)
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
