---
description: 为选中页面/功能生成 Page Object 风格的 UI 自动化测试
---

为选中的页面或功能生成 UI 自动化测试代码。
要求：pytest + Playwright，Page Object 模式，页面类继承 BasePage；
覆盖正常/边界/异常路径；元素定位优先级 test-id > data-* > 文本 > CSS，禁止绝对 XPath；
禁止 time.sleep，统一显式等待；环境地址/账号从配置读取，禁止硬编码。
最后给出运行命令 pytest -v --alluredir=artifacts/allure-results。
（如需完整用例模板与优先级规则，请同时加载 test-case-generation Skill。）
