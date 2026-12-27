# -*- coding: utf-8 -*-
"""机票页 UI 用例（被测对象：Flutter Web 语义树；PO 分层见 tests/ui/pages/flight_page.py）。

用例层零 locator：所有定位与可见性断言收敛在 Page Object 内（hard-limits 硬约束）。
"""
import re

import pytest

from config.settings import settings
from tests.data.flight_contract import FARE, REFUND_RATE
from tests.ui.pages.flight_page import FlightPage
from tests.ui.pages.visual_assert import VisualAssert

pytestmark = pytest.mark.domain("travel-booking")

# 契约业务事实（FARE/REFUND_RATE）取自 tests/data/flight_contract.py 单一真相源，期望值用算式引用而非裸数字


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1501")
def test_flight_search_default_route_shows_list(page):
    """TC-1501 机票搜索_默认上海北京_展示航班列表 (P0)。

    前置：Mock 造数含上海→北京 2 条航线（MU5101/CA1832）。
    断言：列表标题「航班列表（2）」，且 MU5101 卡片可见。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    actual = flight_page.flight_count_text()
    assert actual == "航班列表（2）", \
        "航班列表标题应为「航班列表（2）」，实际 {}".format(actual)
    flight_page.expect_mu5101_card()


@pytest.mark.tier("smoke")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1502")
def test_flight_order_pay_refund_full_chain(page):
    """TC-1502 机票下单支付退票_全链路_状态流转正确 (P0)。

    前置：Mock 造数 MU5101 经济舱有票（680 元），账户余额充足。
    断言：下单成功 → 支付成功 ISSUED → 退票成功（退款 544 = 680×0.8）。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    flight_page.order_mu5101()
    flight_page.pay()
    flight_page.expect_pay_status("ISSUED")
    flight_page.refund()
    flight_page.expect_refund_amount(int(FARE * REFUND_RATE))
    actual = flight_page.flight_count_text()
    assert actual == "航班列表（2）", \
        "全链路完成后航班列表应仍展示 2 条，实际 {}".format(actual)


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1503")
def test_flight_order_invalid_id_card_blocked(page):
    """TC-1503 机票下单_证件号非法_参数校验拦截 (P1)。

    前置：乘机人证件号改为非法值（"123"）。
    断言：下单失败，提示「证件号格式错误」。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    flight_page.fill_id_card("123")
    flight_page.click_order_mu5101()
    flight_page.expect_error("证件号格式错误")


@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1504")
def test_flight_search_no_result_shows_empty_state(page):
    """TC-1504 机票搜索_不存在的航线_展示含城市名的空状态提示 (P1)。

    前置：搜索拉萨→三亚（Mock 造数中无此航线，搜索结果为空数组）。
    断言：展示「未找到 拉萨→三亚 的航班，请更换城市或日期重试」。
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search_no_result_route("拉萨", "三亚", "2026-12-20")
    flight_page.expect_message(
        re.compile("未找到 拉萨→三亚 的航班"), timeout_ms=10_000)


@pytest.mark.visual
@pytest.mark.tier("full")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1505")
def test_flight_card_no_text_truncation(page):
    """TC-1505 机票卡片视觉完整性_像素层文本与语义层一致 (P2)。

    前置：搜索默认航线上海→北京，MU5101 卡片渲染完成。
    断言：卡片像素层转写出的文字与语义层 aria-label 一致，无缺字/占位符。
    说明：判定在 pages/visual_assert.py 代码侧完成（转写 + 语义层比对）；
          下方 prompt 只用于失败信息展示，不参与模型提问——把 PASS/FAIL
          规则交给模型裁决会退化成恒真断言（详见 TESTUI-2026-0001）。
    注意：需要 VLM_BACKEND 配置 + Ollama/GPT-4o 服务可用，否则 skip。
    """
    if not settings.visual_ready:
        pytest.skip("VLM_BACKEND/VLM_MODEL 未配置，跳过视觉断言用例")

    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    flight_page.expect_mu5101_card()

    va = VisualAssert(page)
    judged = va.assert_region(
        flight_page.get_mu5101_card(),
        "MU5101 卡片的航班号、两个机场名、时间区间、航空公司、机型应完整渲染，"
        "不得出现豆腐块或被裁切",
    )
    # 留档必须存在：证据链断裂（判定图与留档图不同源）曾经骗过一整轮复盘
    assert judged is not None and judged.exists(), \
        "视觉断言未落盘送模型的截图，取证链不可用"


@pytest.mark.xfail(reason="#1 Flutter flight_page.dart:149 无 seats_left gate，售罄航班下单按钮仍可点（实测 enabled）；修复后自动 XPASS 提醒转常规用例", strict=True)
@pytest.mark.tier("core")
@pytest.mark.trace(contract="travel-v0.1", req="TC-1506")
def test_flight_soldout_button_should_be_disabled(page):
    """TC-1506(#1) 机票搜索_售罄航班下单入口_应不可下单 (P1)。

    前置：Mock 造数 CA1832 经济舱余票为 0（store seed）。
    应有行为：售罄航班的下单按钮应禁用/不可交互（同小程序 TC-1606 的 L2 对照）。
    现状：Flutter flight_page.dart:149 无 seats_left gate，按钮仍可点 → 未修前 RED。
    （提测为 xfail，保 CI 绿；Flutter 补 gate 后转 XPASS 提醒提升为常规用例。）
    """
    flight_page = FlightPage(page)
    flight_page.open()
    flight_page.search()
    flight_page.expect_ca1832_order_disabled()
