---
trigger: always_on
---

# 硬约束
1. 禁止在测试用例中直接写元素定位器，定位器只能出现在 Page Object 类中。
2. 禁止硬编码等待（time.sleep），统一使用 Playwright 的 expect / wait_for 机制。
3. 环境地址、账号、Token 禁止写死在代码里，统一从配置文件或环境变量读取。
4. 造数脚本必须幂等，重复执行不得产生脏数据。
5. 视觉/截图断言必须走 `tests/ui/pages/visual_assert.py` 的 VisualAssert（内含 CanvasKit 像素就绪判据），用例层禁止裸调 `page.screenshot()` / `locator.screenshot()`；`document.fonts.ready` 对 CanvasKit 字体回退无效（实测 size 恒为 0），不得作为唯一就绪判据。门禁 R-HL-005，背景见 TESTUI-2026-0001。
