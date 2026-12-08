"""停止谓词：Ralph 只信外部可验证信号，不信 Agent 的自然语言。

命中任一即停，不允许"再试一轮看看"：
1. 全部验收项达成 → succeed
2. 迭代/墙钟预算耗尽 → fail
3. 连续 stale_cover_rounds 轮无新增覆盖 → block（提示词或拆解有缺陷）
4. 同一 blocker 连续 stale_block_rounds 轮 → block（环境类问题）
5. 连续 stale_timeout_rounds 轮超时 → block（宿主/CLI 异常）
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:  # 仅类型引用，避免循环导入
    from .loop import RalphConfig
    from .state import RalphState

VERDICTS = {"continue", "succeed", "fail", "block"}


def decide_stop(state: "RalphState", cfg: "RalphConfig") -> Tuple[str, str]:
    """返回 (verdict, reason)；verdict != continue 时主循环退出。"""
    if state.all_acceptance_done():
        return "succeed", "acceptance met"
    if state.iteration >= cfg.max_iterations:
        return "fail", f"max iterations ({cfg.max_iterations})"
    if state.elapsed_min() > cfg.wall_clock_min:
        return "fail", f"wall clock exceeded ({state.elapsed_min()} > {cfg.wall_clock_min} min)"

    # 无新增覆盖 → 提示词或分解方式有问题，继续跑只会烧钱
    if int(state.progress.get("no_new_cover", 0)) >= cfg.stale_cover_rounds:
        return "block", "连续多轮无新增覆盖，需人工重新拆解任务"

    # 同一 blocker 反复出现 → 环境类问题，Agent 自己解决不了
    if state.same_blocker_rounds() >= cfg.stale_block_rounds:
        return "block", f"blocker 未解: {state.blockers[-1]['detail']}"

    # 连续超时 → 宿主/网络异常
    if state.rounds_since("timeout") >= cfg.stale_timeout_rounds:
        return "block", "连续超时，检查 agent CLI 与环境连通性"

    return "continue", ""