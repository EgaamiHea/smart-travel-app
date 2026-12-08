---
description: 故障复盘沉淀编排：knowledge-miner 写条目→反哺三件套派单→kb 索引重建与一致性校验
---

编排知识沉淀（本命令只编排，条目内容由 knowledge-miner 产出）：

1. 输入：故障复盘/缺陷单/triage 结论（含"为什么测试没拦住"的原始素材）。
2. 交 knowledge-miner 按模板写 `knowledge/incidents/<年>/<ID>.md`；
   frontmatter 必填 id/domain/root_cause_class/detection_gap/linked_cases/linked_rules。
3. 反哺三件套派单并登记状态：新用例（case-author，trace.incident 回链）、
   新规则（规则 Owner 评审后登记 index）、新门禁（钩子/门禁检查项 + 单测）。
4. 重建索引：`python tools/build_kb_index.py`。
5. 一致性校验：`python tools/check_kb_sync.py`——linked 目标必须真实存在，
   反哺项状态与实物核对；DRIFT 时原样输出并回到第 3 步补齐。

输入示例："/kb.mine INCIDENT-2026-0002 酒店价格文案改版致断言失效"。