---
description: 需求号→检索知识库与存量用例→测试点清单确认→按 13 列模板产出用例（编排 case-author）
---

按以下强制步骤编排新用例产出（本命令只编排，不替代各角色规范）：

1. **路由**：经 domain-router 判定归属域；无法判定先反问，不猜域。
2. **检索（强制，不可跳过）**：查 knowledge/index.json 与 tests/ 存量用例，
   输出相似故障 Top3 与存量用例命中清单；无命中显式写"无历史故障参考"。
3. **测试点清单**：输出 `| # | 测试点 | 判定依据 | tier | 来源 |`，等用户确认。
4. **产出**：确认后交 case-author，按 13 列模板（test-case-generation）+
   coding-standard 写用例；每条带 domain/tier/trace 元数据（R-CASE-001）。
5. **自检**：`python -m pytest tests --collect-only -q` 可收集；
   提交前 pre-commit 钩子会拦截缺 trace/locator/sleep/硬编码地址。

输入：需求号或需求描述（如 "/test.new TC-0007 机票查询参数上限校验"）。