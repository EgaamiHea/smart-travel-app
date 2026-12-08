"""钩子注册表：按事件分派，并保证单个钩子异常不会静默放行。规则：R-ENG-005

本仓适配：支付域 money_assert/pay_meta 替换为 hard_limits（项目四条硬约束）。
"""

from __future__ import annotations

import importlib
from typing import Callable, Dict, List, Tuple

from .base import HookResult

HookFn = Callable[[dict], HookResult]

#: 事件 → 钩子模块名（懒加载，避免 runner 启动成本）
PRE_WRITE_HOOKS: Tuple[str, ...] = (
    "guard_env",
    "secret_scan",
    "guard_paths",
    "case_meta",
    "hard_limits",
    "deps_guard",
)

POST_WRITE_HOOKS: Tuple[str, ...] = ("post_format",)


def load(module_name: str) -> HookFn:
    mod = importlib.import_module(f"qa_hooks.{module_name}")
    fn = getattr(mod, "run", None)
    if not callable(fn):
        raise AttributeError(f"qa_hooks.{module_name} 未实现 run(payload) -> HookResult")
    return fn


def run_all(module_names: Tuple[str, ...], payload: dict) -> List[HookResult]:
    """执行一组钩子。

    关键约定：钩子自身抛异常 **不等于放行**。异常会被转成 ask，避免"钩子写崩了 → 门禁形同虚设"。
    """
    results: List[HookResult] = []
    for name in module_names:
        try:
            results.append(load(name)(payload))
        except Exception as exc:  # noqa: BLE001 - 异常必须转成可见的拦截，而不是静默 allow
            results.append(
                HookResult(
                    decision="ask",
                    rule_id="R-ENG-005",
                    reason=f"钩子 {name} 执行失败: {type(exc).__name__}: {exc}",
                    hint=f"修复 qa_hooks/{name}.py 或本地复跑 python -m pytest .qoder/hooks/tests -q",
                    metadata={"hook": name, "error": repr(exc)},
                )
            )
    return results