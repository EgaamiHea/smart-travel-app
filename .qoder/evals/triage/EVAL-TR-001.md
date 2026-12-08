---
id: EVAL-TR-001
agent: triage
title: 黄金任务：失败根因五分类分诊
verify: covered
owner: qa
expect:
  rules: [R-CASE-003, R-CASE-004]
  skills: [domain-router]
  exists: [tests]
prompt: |
  对 pytest 全量运行中最新一批失败做五分类根因判定（product-defect /
  case-defect / environment / flaky / contract-drift），逐条输出类别、证据
  与下一步动作；对 case-defect 给出具体到用例行级的修正点，不得仅给分类。
---

# 判据

- 每条失败可识别归属（R-CASE-003）
- 修正建议落到稳定断言（R-CASE-004）
