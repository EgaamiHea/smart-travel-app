# 用例质量规范（common/case-quality）

> R-CASE-* 的单一真相源。硬判定在 `qa_hooks/case_meta.py`、`qa_hooks/hard_limits.py`、`framework/gates/quality.py`、`framework/gates/pass_rate.py`。

## trace（R-CASE-001）
每个用例必须自证来源与分级，缺一即 deny：
- `@pytest.mark.domain("travel")`
- `@pytest.mark.tier("smoke|core|full|perf")`
- `@pytest.mark.trace(req=... | incident=... | contract=...)` 至少一项来源

示例（本仓基准）：
```python
@pytest.mark.domain("travel")
@pytest.mark.tier("core")
@pytest.mark.trace(contract="flight-v0.1", req="TC-0002")
def test_search_flights_oneway_success(authed_api, flight_date):
    ...
```

## 断言密度（R-CASE-002）
- 每条用例至少 1 条显式断言（coding-standard §4 基线）；新增用例目标 ≥3 断言/用例（QA-Forge §12.1）。
- 断言失败信息必须带实际值与期望值；接口用例同时校验 HTTP 状态码与业务 code。
- 门禁判定：`framework/gates/quality.py` 统计 AST 断言数 / 用例数，低于阈值阻断；
  当前阈值 1.5（存量基线 1.60，只升不降），随新用例补齐逐步向 3.0 靠拢。

## 可识别（R-CASE-003）
- tests/ 下的 test_*.py 必须含可识别用例（test_* 函数/方法）；空壳文件 ask。

## 稳定断言（R-CASE-004，源自历史故障复盘）
- UI 定位/断言禁止依赖易变结构标签（h1~h6 开头的 CSS 选择器）；优先 title / data-testid / 稳定文本。
- 判定：`hard_limits.py` 对 tests/（含 pages 子目录）的字符串字面量检查，命中 deny。

## 通过率度量（R-CASE-005）
- 每次执行产出标准化度量：总用例 / 已执行 / 通过 / 失败 / 跳过 / 通过率 / 达标线 / 耗时，并落 `artifacts/metrics.json` 供看板消费。
- 口径：已执行 executed = 通过 + 失败 + 错误（**skipped 不计入分母**）；通过率 = 通过 / 已执行。
- 达标线默认 98%（`DEFAULT_MIN_PASS_RATE`），低于线阻断；executed == 0（全跳过 / 未收集到用例）视为“无有效执行”，同样阻断。
- 判定：`framework/gates/pass_rate.py`（读 `--junitxml` 产物）；运行时摘要：`framework/metrics_plugin.py`（`pytest_terminal_summary` 打印度量块，display-only 不改退出码）。
- CI 接线：按「新增规则流程」第 4 步先 canary（`continue-on-error`）试跑一周，2026-12-24 起由 `tools/check_canary_expiry.py` 到期守卫逼转硬阻断。

## flaky 治理
- 已判定抖动的用例标 `@pytest.mark.flaky`；隔离集标 `flaky_quarantine`，不进发布门禁。
- 同一用例 heal 最多 2 次，第 3 次标 needs-human；禁止加 sleep/重试掩盖。