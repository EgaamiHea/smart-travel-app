"""pytest 全局插件：--tier 分级执行。规则：R-CASE-001（tier 标记）的消费端。

用法：
    python -m pytest tests --tier smoke     # 只跑 smoke 集
    python -m pytest tests --tier smoke,core

未带 tier 标记的用例在任何 --tier 过滤下都会被剔除（无分级不许进执行集）。
通过根 conftest 的 pytest_plugins 注册；tools/framework 自测时以 -p 显式加载。
"""

from typing import List


def pytest_addoption(parser):
    parser.addoption("--tier", action="store", default="",
                     help="按 tier 标记过滤执行集，逗号分隔（smoke|core|full|perf）")


def pytest_collection_modifyitems(config, items):
    raw = config.getoption("--tier")
    if not raw:
        return
    wanted = {t.strip() for t in raw.split(",") if t.strip()}
    selected: List = []
    deselected: List = []
    for item in items:
        tiers = {m.args[0] for m in item.iter_markers("tier") if m.args}
        if tiers & wanted:
            selected.append(item)
        else:
            deselected.append(item)
    if deselected:
        config.hook.pytest_deselected(items=deselected)
        items[:] = selected