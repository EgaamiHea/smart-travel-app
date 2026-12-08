"""smart-travel-app 硬门禁钩子包（qa-forge 单仓适配）。

统一契约：每个钩子模块暴露 ``run(payload: dict) -> HookResult``。
宿主（Agent / git pre-commit / CI）通过 ``qa_hooks.runner`` 调用，三处复用同一批实现。
"""

from .base import HookResult, aggregate, normalize_event

__all__ = ["HookResult", "aggregate", "normalize_event"]
__version__ = "0.1.0"