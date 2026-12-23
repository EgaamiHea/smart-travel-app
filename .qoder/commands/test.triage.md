---
description: 失败分诊编排：收集失败证据→triage 五分类→按分类派单（修用例/提缺陷/修环境/标 flaky/契约裁决）
---

编排失败分诊（本命令只编排，判定交 triage 角色）：

1. 收集证据：失败用例 nodeid、报错输出（终端/junitxml）、最近一次通过的对照。
2. 交 triage 做五分类根因判定（产品缺陷/用例缺陷/环境/抖动/契约漂移），
   每条附证据行；复跑验证最多 2 次。
3. 按分类派单：
   - 产品缺陷 → 输出缺陷单草稿（引用契约条款）；
   - 用例缺陷 → 交 case-author（走 /test.new 流程增强）；
   - 环境问题 → 输出恢复步骤（mock 后端/.env），不改代码；
   - 抖动 → 标 flaky 建议 + /test.run repeat 连跑取证；
   - 契约漂移 → 差异清单交契约 Owner，用例暂不动。
4. 复盘沉淀：确认为真实缺口的失败提示走 /kb.mine 沉淀知识条目。

输入：失败用例名或 junitxml 路径（如 "/test.triage tests/api/test_flight.py::test_x"）。