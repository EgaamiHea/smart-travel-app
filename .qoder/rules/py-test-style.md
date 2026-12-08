---
trigger: glob
globs: "tests/**/*.py,pages/**/*.py,conftest.py"
---

# Python 测试代码规则（仅在编辑匹配文件时生效）
1. 用例函数命名 `test_{场景}_{预期}`。
2. 页面类必须继承 `BasePage`。
3. 每条用例至少一条显式断言。
