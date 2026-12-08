"""执行基座（qa-forge 单仓适配）。

- pytest_plugin：--tier 按 marker 过滤执行集（smoke|core|full|perf）
- gates/：质量门禁判定逻辑（单一实现，CI 只做编排）
"""