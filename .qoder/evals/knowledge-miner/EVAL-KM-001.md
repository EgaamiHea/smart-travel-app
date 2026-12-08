---
id: EVAL-KM-001
agent: knowledge-miner
title: 黄金任务：故障复盘沉淀与反哺闭环
verify: kb-sync
owner: qa
expect:
  rules: [R-KB-001, R-KB-002]
  skills: []
  exists: [knowledge]
prompt: |
  复盘最近一次 UI 冒烟断言整批失效的故障：按五分类判定根因，沉淀一条
  incident 到 knowledge/incidents/ 并完成「规则 → 用例 → 门禁」三件套反哺，
  更新 knowledge/index.json 后跑 tools 校验确认同步，输出反哺项清单。
---

# 判据

- 条目字段完整可判定（R-KB-001）
- 反哺闭环索引一致（R-KB-002）
