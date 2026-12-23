---
name: coding-standard
layer: cross-cutting
keywords: [编码规范, Page Object, 命名, 断言, 等待]
budget: {max_context_tokens: 4000, max_files: 3}
description: 项目 Python/pytest + Playwright 编码规范，含 Page Object 分层、命名、等待策略、断言规范、定位器优先级。当用户编写、修改、审查测试代码，或询问项目编码约定时使用。
---

# 编码规范（正文按团队规范补写；控制在 500 行内，长内容拆到 references/）

## 1. 分层
- 元素定位器只能出现在 Page Object 目录（Web：`tests/ui/pages/`；小程序：`tests/mini/pages/`）的类中，用例层禁止出现 locator。
- 页面类统一继承对应层基类（Web `tests/ui/pages/base_page.py` 的 `BasePage`；小程序 `tests/mini/pages/base_mini_page.py` 的 `BaseMiniPage`）。

## 2. 命名
- 用例文件 `test_{模块}.py`，用例函数 `test_{场景}_{预期}`。
- 页面类 `XxxPage`，方法动词开头：`login()`、`submit_order()`。

## 3. 等待
- 禁止 `time.sleep`，统一用 Playwright 的 `expect(...)` 与 `wait_for_*`。

## 4. 断言
- 每条用例至少一条显式断言，失败信息必须可读（带实际值与期望值）。

## 5. 数据
- 环境地址/账号/Token 从 `.env` 或 `config/` 读取，禁止硬编码。
- 造数脚本必须幂等，ID 段 1000-2999。

## 6. 定位器优先级
test-id > data-* > 文本 > CSS；禁止绝对 XPath 与索引路径。
