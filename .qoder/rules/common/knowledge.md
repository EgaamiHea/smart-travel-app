# 知识库规范（common/knowledge）

> R-KB-* 的单一真相源。判定在 `tools/build_kb_index.py` 与 `tools/check_kb_sync.py`。

## 条目可判定（R-KB-001）
- frontmatter 必填：id/type/title/domain/owner/status/occurred/detected_by/root_cause_class/detection_gap/feedback；
  incident 另需 severity/due。
- detection_gap（"为什么测试没拦住"）≥40 字符且非占位空话；root_cause_class 限五分类。
- id 全库唯一且与文件名一致；index.md/index.json 由生成器维护，禁手改。

## 反哺闭环（R-KB-002）
- feedback.rules/cases/gates 必须指向仓库实物；规则正文须就近（±12 行）回指故障号。
- 故障后 7 天内至少落地一条反哺项；closed 条目必须有反哺项，不得凭空关闭。
- status=open 超 due 7 天必须转 action 或说明阻塞。