"""运行时度量摘要插件：每次 pytest 结束在终端打印标准化度量块。规则：R-CASE-005

还原团队级看板的运行时体验——跑完即见"总用例/已执行/通过/失败/通过率/达标线/耗时"。
本插件只做可见性（display-only），**不改变 pytest 退出码**；达标判定由
framework/gates/pass_rate.py 在 CI 中执行。计数、口径与格式化全部复用 pass_rate
模块（compute_metrics / format_summary），避免运行时显示与门禁判定两处漂移。

注册：pytest.ini addopts 的 `-p framework.metrics_plugin`。本插件不声明任何
addoption，与 framework/pytest_plugin.py（--tier）无钩子冲突，可全局加载。
"""

from __future__ import annotations

import time
from typing import Optional

from framework.gates.pass_rate import (
    DEFAULT_MIN_PASS_RATE,
    compute_metrics,
    format_summary,
)

_START: Optional[float] = None


def pytest_sessionstart(session):
    """记录会话起始时刻，用于摘要里的耗时（终端无现成总耗时可取）。"""
    global _START
    _START = time.time()


def _count(stats: dict, key: str) -> int:
    return len(stats.get(key, []))


def pytest_terminal_summary(terminalreporter):
    """跑完打印度量块。计数取自 terminalreporter.stats（error 键为单数）。"""
    stats = terminalreporter.stats
    metrics = compute_metrics(
        passed=_count(stats, "passed"),
        failed=_count(stats, "failed"),
        errors=_count(stats, "error"),
        skipped=_count(stats, "skipped"),
        duration=(time.time() - _START) if _START else 0.0,
    )
    terminalreporter.write_line("")
    for line in format_summary(metrics, DEFAULT_MIN_PASS_RATE).splitlines():
        terminalreporter.write_line(line)
