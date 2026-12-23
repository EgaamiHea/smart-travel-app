# -*- coding: utf-8 -*-
"""小程序用例装配：session 级复用开发者工具连接，function 级复位数据与页面栈。

连接方式采用「连接模式」（不传 project_path）：先由 CLI `auto --auto-port` 开启
自动化端口，minium 直连 ws://localhost:<port>。原因——minium 1.6.1 的 launch 模式
对开发者工具 2.02.2612010 的 CLI 输出解析不兼容（把正常 stderr 进度误判为启动错误），
连接模式绕过该解析，实测可用。
"""
import pytest

from config.settings import settings


@pytest.fixture(scope="session")
def mini_app():
    """整套 mini 用例共享一个 minium 连接（连不上即视为环境问题 skip，不 fail）。"""
    if not settings.mini_ready:
        pytest.skip("WEAPP_PROJECT_PATH / WEAPP_CLI_PATH 未配置，跳过小程序用例")
    try:
        import minium
    except ImportError:
        pytest.skip("minium 未安装，跳过小程序用例")
    try:
        mini = minium.Minium(
            {"test_port": settings.WEAPP_AUTO_PORT}, uri="ws://localhost"
        )
        # 探活：能读到系统信息才算连上
        info = mini.get_system_info()
        assert info.get("brand"), "minium 已连接但读不到系统信息"
    except Exception as exc:  # noqa: BLE001  环境未就绪（IDE 未开/端口未 auto）→ skip
        pytest.skip("小程序自动化通道未就绪（需先 cli auto --auto-port {}）：{}".format(
            settings.WEAPP_AUTO_PORT, exc))
    yield mini
    try:
        mini.stop()
    except Exception:  # noqa: BLE001  连接模式下 stop 可能无效，忽略
        pass


@pytest.fixture(autouse=True)
def _reset_mini(mini_app, admin_api):
    """每条用例前：后端幂等造数 + 小程序回到机票页（避免页面栈/数据污染下一条）。"""
    status, body = admin_api.reset()
    assert status == 200 and body["code"] == 0, "环境重置失败: {}".format(body)
    mini_app.app.relaunch("/pages/flight/flight")
    mini_app.app.wait_for_page("pages/flight/flight", max_timeout=15)
