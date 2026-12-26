# -*- coding: utf-8 -*-
"""持久层带练门禁脚本：双后端回归矩阵 + 端到端重启存活验证。

站在测试视角验证 P1–P3 的成果"从外向内"成立：
1. 后端无关性矩阵——同一套 `tests/api/` 分别打到 memory 后端与 sqlite 后端，两轮都绿，
   即证明业务蓝图只依赖 `StoreBackend` 接口、换存储实现行为不变（非破坏 / 接缝可插拔）。
2. 端到端重启存活——经 HTTP 真实下单并改余额，杀掉进程、用同一 .db 文件重启，再经 HTTP
   读回：订单仍在、余额未被启动初始化洗回基线。把单元级"模拟重启"升级为"真进程重启"。

设计取舍：服务起停与就绪轮询属于测试编排基础设施，放在 tools/（纯标准库），
既避开 tests/ 的 R-HL-002（禁 sleep）/R-HL-003（禁硬编码 URL）用例层约束，又不引入新依赖。

用法：
    .venv/bin/python tools/verify_persistence_matrix.py            # 矩阵 + 重启，全跑
    .venv/bin/python tools/verify_persistence_matrix.py --only-restart
    .venv/bin/python tools/verify_persistence_matrix.py --only-matrix
退出码：全部通过 0；任一失败非 0（可直接挂 CI 独立 job）。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
TOKEN = "matrix-verify-token"  # 脚本自用的一次性 token，非真实凭据

# 业务事实（与 apps/backend/store.py 基线一致，仅作造数输入）
FLIGHT_NO = "MU5101"          # ECONOMY 基线 50 座，充足
CABIN = "ECONOMY"
PASSENGER = {"name": "张三", "id_card": "110101199001011234"}  # 合成数据
MOBILE = "13800138000"
DEMO_BALANCE = 54321          # 重启后应原样存活的余额


def free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def start_server(port: int, backend: str, db: str = None):
    env = os.environ.copy()
    env["API_TOKEN"] = TOKEN
    env["STORE_BACKEND"] = backend
    if db:
        env["SQLITE_DB_PATH"] = db
    args = [PY, "-u", "-m", "flask", "--app", "apps.backend.app", "run",
            "--host", "127.0.0.1", "--port", str(port)]
    return subprocess.Popen(args, cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def stop_server(proc) -> None:
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()


def wait_health(port: int, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen("http://127.0.0.1:{}/healthz".format(port), timeout=1) as r:
                if r.status == 200:
                    return True
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(0.3)
    return False


def _call(method: str, port: int, path: str, payload=None):
    url = "http://127.0.0.1:{}{}".format(port, path)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": "Bearer " + TOKEN,
                                          "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, None


def run_matrix() -> bool:
    """同一套 tests/api 打两种后端，两轮都绿 = 后端无关性成立。"""
    print("\n[矩阵] 回归 tests/api/ against memory & sqlite backends")
    all_ok = True
    for backend in ("memory", "sqlite"):
        port = free_port()
        db = os.path.join(tempfile.mkdtemp(prefix="matrix_"), "store.db") if backend == "sqlite" else None
        proc = start_server(port, backend, db)
        try:
            if not wait_health(port):
                print("  {:<7} → 服务未就绪(FAIL)".format(backend))
                all_ok = False
                continue
            env = os.environ.copy()
            env["BASE_URL"] = "http://127.0.0.1:{}".format(port)
            env["API_TOKEN"] = TOKEN
            print("  {:<7} → 运行 pytest (:{}) ...".format(backend, port))
            rc = subprocess.call([PY, "-m", "pytest", "tests/api/", "-q", "-o", "addopts="],
                                 cwd=ROOT, env=env)
            ok = rc == 0
            all_ok = all_ok and ok
            print("  {:<7} → {}".format(backend, "PASS" if ok else "FAIL(rc={})".format(rc)))
        finally:
            stop_server(proc)
            if db:
                shutil.rmtree(os.path.dirname(db), ignore_errors=True)
    return all_ok


def run_restart_demo() -> bool:
    """真进程重启：下单+改余额 → 杀进程 → 同库重启 → HTTP 读回应原样存活。"""
    print("\n[重启] 端到端进程重启存活 (sqlite 后端)")
    workdir = tempfile.mkdtemp(prefix="restart_")
    db = os.path.join(workdir, "store.db")
    port = free_port()
    order_no = None
    try:
        proc = start_server(port, "sqlite", db)
        if not wait_health(port):
            print("  首次启动未就绪(FAIL)")
            return False
        # 改余额（admin 端点）+ 真实下单（HTTP）
        _call("POST", port, "/api/admin/balance", {"balance": DEMO_BALANCE})
        st, body = _call("POST", port, "/api/flight/orders", {
            "flight_no": FLIGHT_NO, "cabin": CABIN,
            "passengers": [PASSENGER], "contact_mobile": MOBILE,
        })
        if st != 200 or not (body or {}).get("data"):
            print("  下单失败(FAIL) st={} body={}".format(st, body))
            return False
        order_no = body["data"]["order_no"]
        bal_a = _call("GET", port, "/api/account/balance")[1]["data"]["balance"]
        print("  进程A：下单 {}，余额={}".format(order_no, bal_a))
        stop_server(proc)

        # 用同一 .db 重启新进程
        proc2 = start_server(port, "sqlite", db)
        if not wait_health(port):
            print("  重启后未就绪(FAIL)")
            return False
        bal_b = _call("GET", port, "/api/account/balance")[1]["data"]["balance"]
        st2, d2 = _call("GET", port, "/api/flight/orders/{}".format(order_no))
        stop_server(proc2)

        bal_ok = bal_b == DEMO_BALANCE
        order_ok = st2 == 200 and d2 and d2.get("data", {}).get("order_no") == order_no
        print("  进程B(重启)：余额={} 期望{} [{}]；订单存活 [{}]".format(
            bal_b, DEMO_BALANCE, "OK" if bal_ok else "MISMATCH", "OK" if order_ok else "MISSING"))
        return bal_ok and order_ok
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="持久层带练门禁：双后端矩阵 + 重启存活")
    ap.add_argument("--only-matrix", action="store_true", help="只跑双后端回归矩阵")
    ap.add_argument("--only-restart", action="store_true", help="只跑端到端重启存活")
    args = ap.parse_args(argv)

    do_matrix = not args.only_restart
    do_restart = not args.only_matrix
    ok = True
    if do_matrix:
        ok = run_matrix() and ok
    if do_restart:
        ok = run_restart_demo() and ok

    print("\n=== verify_persistence_matrix: {} ===".format("ALL PASS" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
