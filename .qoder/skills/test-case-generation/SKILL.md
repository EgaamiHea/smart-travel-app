---
name: test-case-generation
layer: cross-cutting
keywords: [用例模板, 13列, 优先级, 测试场景, 生成用例]
budget: {max_context_tokens: 4000, max_files: 3}
description: 按项目固定 13 列用例模板生成接口与 UI 自动化测试用例，含优先级划分、前置条件、断言设计。当用户说"生成用例""写测试用例""补用例""按模板出用例""设计测试场景"时使用。
---

# 用例生成规范

## 固定 13 列
ID | 模块 | 优先级 | 用例名称 | 接口名称 | 前置条件 | 请求URL | 请求方法 | 请求头 | 请求参数类型 | 请求参数 | 预期结果 | 实际结果

## 优先级
P0 主流程 / P1 异常与边界 / P2 兼容与体验

## 命名
模块_场景_预期

## 数据来源约定
涉及机票/酒店/门票等业务流程时，先读 `docs/` 下的系分文档与接口契约文档；字段缺失先列清单向用户确认，不得臆造。

## 输出
Markdown 表格，13 列齐全，按优先级排序。模板见 `assets/case-template.md`。

## 落地元数据（与 13 列同时满足，R-CASE-001）
写成 pytest 用例时逐条带 `@pytest.mark.domain("travel")`、`tier("smoke|core")`、
`trace(contract="flight-v0.1", req="TC-000x")`；ID 列与 trace.req 一致，无来源不许合入。
