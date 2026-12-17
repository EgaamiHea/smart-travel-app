<!-- 本文件由 `python -m tools.build_rules_manifest` 生成，禁止手工编辑。 -->

# 规则清单（按域分组）

> 数据源：`.qoder/rules/index.md`。改规则请改索引再重新生成本文件，直接改本文件会被 CI 打回。


共 25 条规则，其中 25 条由脚本强制阻断。

| 域 | 条数 | 强制 |
|---|---|---|
| 用例质量 | 5 | 5 |
| 知识库 | 2 | 2 |
| 硬约束 | 5 | 5 |
| 通用工程 | 13 | 13 |

## 用例质量

### R-CASE-001　common/case-quality.md#trace

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/case_meta.py`
- Owner：platform　最后复核：2026-12-01

### R-CASE-002　common/case-quality.md#断言密度

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`framework/gates/quality.py`
- Owner：platform　最后复核：2026-12-01

### R-CASE-003　common/case-quality.md#可识别

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/case_meta.py`
- Owner：platform　最后复核：2026-12-01

### R-CASE-004　common/case-quality.md#稳定断言

- 适用范围：`tests/** + pages/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/hard_limits.py`
- Owner：travel-qa　最后复核：2026-12-01

### R-CASE-005　common/case-quality.md#通过率度量

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`framework/gates/pass_rate.py`
- Owner：travel-qa　最后复核：2026-12-17

## 知识库

### R-KB-001　common/knowledge.md#条目可判定

- 适用范围：`knowledge/**`
- 强度：🔒 强制
- 校验器：`tools/build_kb_index.py`
- Owner：travel-qa　最后复核：2026-12-01

### R-KB-002　common/knowledge.md#反哺闭环

- 适用范围：`knowledge/**`
- 强度：🔒 强制
- 校验器：`tools/check_kb_sync.py`
- Owner：travel-qa　最后复核：2026-12-01

## 硬约束

### R-HL-001　hard-limits.md（第 1 条）

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/hard_limits.py`
- Owner：platform　最后复核：2026-12-01

### R-HL-002　hard-limits.md（第 2 条）

- 适用范围：`tests/** + pages/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/hard_limits.py`
- Owner：platform　最后复核：2026-12-01

### R-HL-003　hard-limits.md（第 3 条）

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/hard_limits.py`
- Owner：platform　最后复核：2026-12-01

### R-HL-004　hard-limits.md（第 4 条）

- 适用范围：`造数脚本`
- 强度：🔒 强制
- 校验器：不可自动校验（幂等需运行两次比对数据，人工评审 + /test.run 复跑）
- Owner：travel-qa　最后复核：2026-12-01

### R-HL-005　hard-limits.md（第 5 条）

- 适用范围：`tests/** + pages/**`
- 强度：🔒 强制
- 校验器：`framework/gates/visual_timing.py`
- Owner：travel-qa　最后复核：2026-12-17

## 通用工程

### R-DOC-001　docs/documentation.md#frontmatter

- 适用范围：`docs/**`
- 强度：🔒 强制
- 校验器：`tools/docs_lint.py`
- Owner：devrel　最后复核：2026-12-01

### R-ENG-001　common/engineering.md#依赖

- 适用范围：`全仓`
- 强度：🔒 强制
- 校验器：`qa_hooks/deps_guard.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-003　common/engineering.md#可解析

- 适用范围：`tests/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/case_meta.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-005　common/engineering.md#钩子契约

- 适用范围：`.qoder/hooks/**`
- 强度：🔒 强制
- 校验器：`hooks/tests/contract/test_hook_protocol.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-006　common/engineering.md#post永不阻断

- 适用范围：`.qoder/hooks/**`
- 强度：🔒 强制
- 校验器：`hooks/tests/unit/test_post_format.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-007　common/engineering.md#保护路径

- 适用范围：`rules/framework/gates`
- 强度：🔒 强制
- 校验器：`qa_hooks/guard_paths.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-008　common/engineering.md#保护路径

- 适用范围：`.qoder/skills/domain-router`
- 强度：🔒 强制
- 校验器：`qa_hooks/guard_paths.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-009　common/engineering.md#保护路径

- 适用范围：`ci/**`
- 强度：🔒 强制
- 校验器：`qa_hooks/guard_paths.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-010　common/safety.md#凭据与生产

- 适用范围：`全仓`
- 强度：🔒 强制
- 校验器：`qa_hooks/guard_env.py` + `qa_hooks/secret_scan.py`
- Owner：sec-qa　最后复核：2026-12-01

### R-ENG-011　common/safety.md#危险命令

- 适用范围：`Bash 事件`
- 强度：🔒 强制
- 校验器：`qa_hooks/guard_env.py`
- Owner：sec-qa　最后复核：2026-12-01

### R-ENG-012　common/engineering.md#保护路径

- 适用范围：`根 conftest.py`
- 强度：🔒 强制
- 校验器：`qa_hooks/guard_paths.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-014　common/engineering.md#agent-回归判据

- 适用范围：`.qoder/evals/**`
- 强度：🔒 强制
- 校验器：`tools/check_evals.py`
- Owner：platform　最后复核：2026-12-01

### R-ENG-015　common/engineering.md#skills-可路由

- 适用范围：`.qoder/skills/**`
- 强度：🔒 强制
- 校验器：`tools/lint_skills.py` + `tools/build_skill_index.py`
- Owner：platform　最后复核：2026-12-01
