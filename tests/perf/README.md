# C 端性能压测（locust）

对 Mock 后端做接口级并发压测，模拟真实旅行业务的「轻写重读」流量模型，产出可复现的性能基线。

## 一、流量模型

| 任务 | 权重 | 内容 |
|---|---|---|
| 只读检索 | 5 | 机票 / 酒店 / 门票三域搜索轮询 |
| 只读查询 | 3 | 健康检查 + 账户余额 |
| 写闭环 | 2 | 机票 搜索→下单→支付→退票（退票归还库存，数据自洽可长跑） |
| 酒店写闭环 | 1 | 酒店 搜索→详情→下单→支付→退订（退订归还库存与金额，数据自洽可长跑） |

- 鉴权：`Authorization: Bearer dev-token`（可用 `API_TOKEN` 环境变量覆盖）
- 断言：HTTP 200 且业务信封 `code==0` 才算成功，否则计入 locust 失败率
- 造数：`test_start` 钩子自动 `admin/reset` + 余额抬高（幂等，可重复跑）
- 写闭环：下单 680 元、退票回收 80% 金额，初始余额足够长跑

## 二、运行方式

```bash
# 0. 启动 Mock 后端（8000 端口）
python -m apps.backend.app

# 1. GUI 调试（浏览器打开 http://localhost:8089 手调并发）
.venv/bin/locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000

# 2. 无头压测（20 用户 / 60 秒，CSV 落盘）
.venv/bin/locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 \
    --headless -u 20 -r 5 -t 60s --csv tests/perf/baseline
```

CI 中通过 `perf.yml` 手动触发（workflow_dispatch），不阻塞主流水线。

## 三、基线数据（本地 Intel Mac，共享开发环境）

> ⚠️ 声明：本机同时运行 IDE、双端 backend 等进程，**CPU 资源竞争导致采样波动较大，数值仅供趋势参考**；正式容量评估需在隔离环境执行。所有采样**失败率均为 0%**。

| 采样 | 并发 | 时长 | 总请求 | RPS | p50 | p95 | p99 | 最大 |
|---|---|---|---|---|---|---|---|---|
| smoke | 10 | 30s | 1,528 | ≈51 | 3ms | 6ms | 8ms | 22ms |
| 稳态基线 | 20 | 60s | 6,088 | ≈101 | 4ms | 8ms | 13ms | 96ms |
| 拐点探测 | 50 | 60s | 1,686 | ≈28 | 320ms | 450ms | 550ms | 2.1s |

原始数据：`tests/perf/baseline20_stats.csv`（20u）、`tests/perf/baseline_stats.csv`（50u）。

## 四、结论与观察

1. **20 → 50 并发出现明显拐点**：吞吐从 ≈101 RPS 跌至 ≈28 RPS，p50 从 4ms 涨至 320ms。搜索接口每次请求需生成榜单明细（CPU 密集），Flask 单进程 dev server 容量在 20~50 并发之间见顶。
2. **所有采样 0 失败**：功能正确性在高并发下保持稳定（含写闭环的下单-支付-退票一致性）。
3. **工程建议**（超出 Mock 范围，仅作观察）：生产化需换 gunicorn 多 worker + 缓存热榜数据；搜索列表响应体（平均 ~370B/条）可加分页。
4. 性能用例与功能用例互补：pytest 保证**对不对**，locust 回答**扛不扛得住**。
