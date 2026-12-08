---
description: 启动/续跑 Ralph 可续跑流水线：plan 确认→cli start/resume→状态与止损查看
---

编排 Ralph 循环（判定逻辑全在 tools/ralph/，本命令只做编排）：

1. 确认 plan：`.qoder/plans/runs/<name>/plan.md` 必含 goal/scope/acceptance/budget/stop_loss；
   缺失先从 `.qoder/plans/templates/feature-loop.md` 复制补齐，等用户确认。
2. 启动：`python tools/ralph/cli.py start --plan .qoder/plans/runs/<name> --agent-cmd "<agent 命令>"`
   （离线演示用 `python tools/ralph/demo_agent.py`；真实 agent 替换 --agent-cmd 即可）。
3. 中断续跑：`python tools/ralph/cli.py resume --plan .qoder/plans/runs/<name>`——
   从 state.json 恢复，ledger 只追加，不重头再来。
4. 查看：`python tools/ralph/cli.py status --plan .qoder/plans/runs/<name>`；
   停止谓词（acceptance 达成/预算耗尽/连续 3 轮无新增覆盖/同一 blocker 2 轮）由执行器判定。
5. 收尾：验收只信 verify 硬产物（pytest 退出码/覆盖点数）；
   needs-human 状态列出 blocker 交人工，不许自行放宽 acceptance。

输入示例："/ralph.start demo"、"/ralph.start demo resume"。