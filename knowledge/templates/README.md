# 知识条目模板（复制后改名到对应目录；本文件名为 README.md，不被索引扫描）

## incident 模板

```markdown
---
id: ORDER-2026-NNNN
type: incident
title: 一句话现象
domain: order-fulfilment
severity: P0|P1|P2
occurred: YYYY-MM-DD
detected_by: 谁/哪道门禁发现的（不是测试发现要显式写明）
owner: order-qa
status: open|action|closed
due: YYYY-MM-DD
root_cause_class: product-defect|case-defect|environment|flaky|contract-drift
detection_gap: |
  为什么测试没拦住（必填，≥40 字符，禁"暂无/待补充"）：
  逐层说明用例层/断言层/数据层各自的缺口。
feedback:
  rules: [R-XXX-NNN]
  cases: [tests/api/test_xxx.py]
  gates: [.qoder/hooks/src/qa_hooks/xxx.py]
---

# 现象 / # 根因 / # 为什么测试没拦住 / # 反哺三件套（状态表） / # 回放验证 / # 已知坑
```

## pattern / playbook

- pattern：同上但 type=pattern，severity 必填，无需 due；正文写"共性缺口 + 判别特征 + 最小有效增量"。
- playbook：type=playbook，status=active；正文写"适用场景 + 步骤 + 验收命令"。

## 纪律

- id 与文件名一致；反哺项必须指向仓库实物（check_kb_sync 核对）。
- 规则正文需就近（±12 行）回指故障号，保证双向可追溯。
- 写完跑 `python tools/build_kb_index.py && python tools/check_kb_sync.py`。