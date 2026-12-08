# 文档规则（docs/documentation）

> R-DOC-001 的单一真相源。判定在 `tools/docs_lint.py`。

## frontmatter（R-DOC-001）
docs/ 下每篇 MD 必须有 frontmatter：
```yaml
---
title: 文档标题
owner: platform | travel-qa | devrel
status: draft | active | deprecated
last_reviewed: YYYY-MM-DD
scope: 适用范围一句话
related_rules: [R-xxx-000]   # 可选
---
```

## 占位文档
- `status: active` 且正文 < 30 行 → docs-lint 阻断（骨架占位文档请标 draft）。

## 链接
- 一律相对路径；链接目标必须可达（docs_lint 校验）。

## 单一真相源
- 接口字段、错误码、环境地址只允许存在一处（契约在 docs/api_order_contract.md，环境在 .env.example），其余引用不复制。

## 过期治理
- `last_reviewed` 超 180 天 → 标记 stale 并通知 owner（不阻断，进周报）。
- `docs/generated/` 为 CI 产物，禁止手改。