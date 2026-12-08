# 知识库（knowledge/）

故障复盘 → 规则 → 用例 → 门禁的单一真相源。条目由 knowledge-miner 产出，`/kb.mine` 编排。

## 目录

- `incidents/<年>/`：真实故障复盘（id 形如 ORDER-2026-0001）
- `patterns/`：共性缺口模式（同 root_cause_class ≥2 次升级）
- `adr/`：测试架构决策记录
- `playbooks/`：可复用的排查/补覆盖手册
- `templates/`：条目模板（README.md 形式存放，不被索引扫描）

## 纪律

- frontmatter 必填见 templates/README.md；"为什么测试没拦住"（detection_gap）必填且 ≥40 字符，禁占位空话。
- 反哺三件套（feedback.rules/cases/gates）必须指向仓库实物；规则正文必须就近回指故障号。
- 索引由生成器维护：`python tools/build_kb_index.py`（index.md/index.json 禁手改）。
- 闭环核对：`python tools/check_kb_sync.py`（进 make doctor 与 CI）。