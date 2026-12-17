# 规则索引

> 加载顺序：common/* → {domain}/*（当前旅行域待建）→ docs/*。冲突时**域名规范优先**，但必须显式声明豁免。
> 与既有 always_on 规则（hard-limits / skill-routing / py-test-style）并行生效；
> skill-routing 与 domain-router 冲突时取更严格的一条（13 列模板 + PO 分层硬约束优先）。

| ID | 规则文件 | 适用范围 | 强制 | 校验器 | Owner | 最后复核 |
|---|---|---|---|---|---|---|
| R-ENG-001 | common/engineering.md#依赖 | 全仓 | 是 | `qa_hooks/deps_guard.py` | platform | 2026-12-01 |
| R-ENG-003 | common/engineering.md#可解析 | tests/** | 是 | `qa_hooks/case_meta.py` | platform | 2026-12-01 |
| R-ENG-005 | common/engineering.md#钩子契约 | .qoder/hooks/** | 是 | `hooks/tests/contract/test_hook_protocol.py` | platform | 2026-12-01 |
| R-ENG-006 | common/engineering.md#post永不阻断 | .qoder/hooks/** | 是 | `hooks/tests/unit/test_post_format.py` | platform | 2026-12-01 |
| R-ENG-007 | common/engineering.md#保护路径 | rules/framework/gates | 是 | `qa_hooks/guard_paths.py` | platform | 2026-12-01 |
| R-ENG-008 | common/engineering.md#保护路径 | .qoder/skills/domain-router | 是 | `qa_hooks/guard_paths.py` | platform | 2026-12-01 |
| R-ENG-009 | common/engineering.md#保护路径 | ci/** | 是 | `qa_hooks/guard_paths.py` | platform | 2026-12-01 |
| R-ENG-010 | common/safety.md#凭据与生产 | 全仓 | 是 | `qa_hooks/guard_env.py` + `qa_hooks/secret_scan.py` | sec-qa | 2026-12-01 |
| R-ENG-011 | common/safety.md#危险命令 | Bash 事件 | 是 | `qa_hooks/guard_env.py` | sec-qa | 2026-12-01 |
| R-ENG-012 | common/engineering.md#保护路径 | 根 conftest.py | 是 | `qa_hooks/guard_paths.py` | platform | 2026-12-01 |
| R-ENG-014 | common/engineering.md#agent-回归判据 | .qoder/evals/** | 是 | `tools/check_evals.py` | platform | 2026-12-01 |
| R-ENG-015 | common/engineering.md#skills-可路由 | .qoder/skills/** | 是 | `tools/lint_skills.py` + `tools/build_skill_index.py` | platform | 2026-12-01 |
| R-CASE-001 | common/case-quality.md#trace | tests/** | 是 | `qa_hooks/case_meta.py` | platform | 2026-12-01 |
| R-CASE-002 | common/case-quality.md#断言密度 | tests/** | 是 | `framework/gates/quality.py` | platform | 2026-12-01 |
| R-CASE-003 | common/case-quality.md#可识别 | tests/** | 是 | `qa_hooks/case_meta.py` | platform | 2026-12-01 |
| R-CASE-004 | common/case-quality.md#稳定断言 | tests/** + pages/** | 是 | `qa_hooks/hard_limits.py` | travel-qa | 2026-12-01 |
| R-CASE-005 | common/case-quality.md#通过率度量 | tests/** | 是 | `framework/gates/pass_rate.py` | travel-qa | 2026-12-17 |
| R-HL-001 | hard-limits.md（第 1 条） | tests/** | 是 | `qa_hooks/hard_limits.py` | platform | 2026-12-01 |
| R-HL-002 | hard-limits.md（第 2 条） | tests/** + pages/** | 是 | `qa_hooks/hard_limits.py` | platform | 2026-12-01 |
| R-HL-003 | hard-limits.md（第 3 条） | tests/** | 是 | `qa_hooks/hard_limits.py` | platform | 2026-12-01 |
| R-HL-004 | hard-limits.md（第 4 条） | 造数脚本 | 是 | 不可自动校验（幂等需运行两次比对数据，人工评审 + /test.run 复跑） | travel-qa | 2026-12-01 |
| R-HL-005 | hard-limits.md（第 5 条） | tests/** + pages/** | 是 | `framework/gates/visual_timing.py` | travel-qa | 2026-12-17 |
| R-DOC-001 | docs/documentation.md#frontmatter | docs/** | 是 | `tools/docs_lint.py` | devrel | 2026-12-01 |
| R-KB-001 | common/knowledge.md#条目可判定 | knowledge/** | 是 | `tools/build_kb_index.py` | travel-qa | 2026-12-01 |
| R-KB-002 | common/knowledge.md#反哺闭环 | knowledge/** | 是 | `tools/check_kb_sync.py` | travel-qa | 2026-12-01 |

## 编号约定
R-<域/类别>-<三位序号>，一经发布不复用、不重排；废弃规则标记 `deprecated` 并保留 90 天。

## 新增规则流程
1. 先写校验器（或说明为何不可自动校验）
2. 补本 index 行
3. 关联来源（故障号/评审记录，见 knowledge/）
4. 试跑一周 → 转阻断

## 来源登记
- R-CASE-004 ← 历史故障复盘（example.com 改版致 h1 断言失效，源自旧订单项目 ORDER-2026-0001）
- R-HL-001~004 ← 既有 always_on 规则 hard-limits.md 的进程级落地
- R-CASE-005 ← 用户诉求：标准化测试执行度量（对齐团队级看板“执行数/通过率/达标线”口径，2026-12-17；属能力新增，无关联故障）