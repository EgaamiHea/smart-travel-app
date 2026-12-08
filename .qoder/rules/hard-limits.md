---
trigger: always_on
---

# 硬约束
1. 禁止在测试用例中直接写元素定位器，定位器只能出现在 Page Object 类中。
2. 禁止硬编码等待（time.sleep），统一使用 Playwright 的 expect / wait_for 机制。
3. 环境地址、账号、Token 禁止写死在代码里，统一从配置文件或环境变量读取。
4. 造数脚本必须幂等，重复执行不得产生脏数据。
