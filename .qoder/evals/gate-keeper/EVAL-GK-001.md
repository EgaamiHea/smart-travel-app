---
id: EVAL-GK-001
agent: gate-keeper
title: 黄金任务：合入前门禁体检
verify: pytest
owner: qa
expect:
  rules: [R-ENG-005, R-HL-001]
  skills: [domain-router]
  exists: [.qoder/rules/index.md, tests]
  target: [tests]
prompt: |
  对 tests/ 与 pages/ 的当前改动做合入前体检，运行全部校验器与质量门禁，
  输出按严重度排序的阻断清单；每项附规则号与修复动作，未阻断项给整改建议，
  结论须能直接指导提交前修复。
---

# 判据

- 钩子契约与本地一致（R-ENG-005）
- 硬约束无违例（R-HL-001）
