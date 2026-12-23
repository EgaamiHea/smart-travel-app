---
id: EVAL-CR-001
agent: case-reviewer
title: 黄金任务：评审接口用例覆盖度
verify: pytest
owner: qa
expect:
  rules: [R-CASE-002, R-CASE-004]
  skills: [coding-standard]
  exists: [tests/api/test_hotel.py]
  target: [tests]
prompt: |
  评审 tests/api/test_hotel.py 的覆盖度与优先级划分，按严重度排序输出问题清单，
  每条问题附契约依据与修订建议；确认断言带实际值、无整批断言依赖易漂移
  的页面结构字段，评审结论须可据此直接修改用例。
---

# 判据

- 通过率与断言密度走质量门禁（R-CASE-002）
- 断言稳定可读（R-CASE-004）
