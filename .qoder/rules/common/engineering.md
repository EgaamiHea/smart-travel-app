---
trigger: always_on
---
# 通用工程规范（common/engineering）

> 本文件是 R-ENG-* 规则的单一真相源；判定逻辑在 `.qoder/hooks/` 与 `framework/gates/`，此处只写可判定条款。

## 依赖（R-ENG-001）
- 全仓唯一依赖清单 `requirements.txt`，`==` 精确版本 + 注释用途；变更触发 `deps_guard` ask。
- 用例层（tests/）禁止 import requests/httpx/urllib.request/aiohttp；HTTP 调用一律走 `tests/api/clients/` 封装层（复用 Playwright APIRequestContext）。

## 分层（R-ENG-007 / R-ENG-008 / R-ENG-009 / R-ENG-012）
- 保护路径：`.qoder/rules/**`、`framework/gates/**`、`.qoder/skills/domain-router/**`、`ci/**`、全局 `tests/conftest.py`、`.env*` —— 写入触发 ask，需对应 Owner 确认。
- 跨层复用下沉 `framework/`；用例不得 import 另一域的内部模块（当前单域，预留约束）。

## 可解析（R-ENG-003）
- 提交的用例文件必须能通过 `ast.parse`；语法错误 deny。

## 钩子契约（R-ENG-005）
- 每个钩子暴露 `run(payload) -> HookResult`；非 allow 判定必须带 rule_id（回链本索引）与 hint（可执行修复指引）。
- 钩子自身异常转 ask，不允许静默放行；宿主事件非法 JSON 一律 deny。
- 本地 git hook、CI、Agent PreToolUse 复用同一入口 `qa_hooks.runner`。

## post 永不阻断（R-ENG-006）
- PostToolUse 钩子只做埋点/格式化，decision 恒为 allow。

## Skills 可路由（R-ENG-015）
- 每个 SKILL.md 必须有 frontmatter：name（与目录名一致）/description（≤200 字符）/layer/budget。
- 层只允许 entry / domain-entry / sub / cross-cutting；域入口绑定 suite（本仓为 tests）；L2 声明 inherits。
- sub_skills 指向必须存在；sub/cross-cutting 必须被上游登记（无孤儿）；正文 12~150 非空行，长内容拆 references/。
- 判定：`tools/lint_skills.py`；索引新鲜度：`tools/build_skill_index.py --check`。

## Agent 回归判据（R-ENG-014）
- 每个 `.qoder/agents/*.md` 至少 1 条 `.qoder/evals/` 黄金任务；判据（expect.rules/skills/exists/target）必须指向仓库实物。
- 验收只信硬产物（pytest 退出码/覆盖点数/钩子判定），不信 Agent 自然语言总结。判定：`tools/check_evals.py`。

## 用例独立性
- 单用例可独立运行（`python -m pytest path::id` 必过）；禁止跨用例共享可变状态与执行顺序依赖。

## 失败可诊断
- 断言必须带上下文（实际值 + 期望值）；异常路径必须能定位到 trace（用例 trace marker 回链需求/故障/契约）。