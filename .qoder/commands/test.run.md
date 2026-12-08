---
description: 按 tier 选择执行集运行 pytest 并跑质量门禁（smoke/core/full，可选连跑判 flaky）
---

按参数选择执行集并运行（venv 内，仓库根）：

1. 解析参数：tier（默认 smoke；可选 smoke/core/full 或逗号组合）、repeat（可选，默认 1）。
2. 运行：`python -m pytest tests --tier <tier> -q --junitxml=artifacts/run.xml`
   （无 --tier 参数则全量）。UI/接口用例需 mock 后端与 .env 就绪，缺失时安全 skip。
3. 门禁：`python -m framework.gates.quality --junit artifacts/run.xml`；
   BLOCK 时原样输出阻断原因，不许"基本通过"。
4. repeat ≥2 时逐次产出 `artifacts/run-N.xml`，最后
   `python -m framework.gates.flaky --reports "artifacts/run-*.xml"` 判抖动；
   抖动用例建议标 flaky 并交 triage，禁止加 sleep 掩盖。
5. 输出：通过/失败/skip 计数 + 门禁结论 + 失败用例建议（交 /test.triage）。

输入示例："/test.run smoke"、"/test.run core repeat=20"。