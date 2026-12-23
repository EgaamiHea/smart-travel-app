---
title: smart-travel 双端项目运行测试学习手册
owner: travel-qa
status: active
last_reviewed: 2026-12-24
scope: 双端（C/B）项目本地运行、三端启动顺序与接口/UI/小程序测试执行上手
---

# smart-travel 双端项目 · 运行 / 测试 / 学习手册

> 适用仓库：
> - C 端 `smart-travel-app`（模仿携程旅行：机票 / 酒店 / 门票 / AI 行程助手）
> - B 端 `smart-corporate-travel`（模仿携程商旅：申请 / 审批 / 预订 / 结算 / AI 差旅助手）
>
> 本手册按「先跑起来 → 再会测试 → 最后读懂架构」三阶段组织，每一条命令都可直接在 macOS 终端复制执行。

---

## 目录

- [第 1 章 项目全景（先建立心智模型）](#第-1-章-项目全景先建立心智模型)
- [第 2 章 环境准备（一次性）](#第-2-章-环境准备一次性)
- [第 3 章 把项目跑起来（手工体验业务链路）](#第-3-章-把项目跑起来手工体验业务链路)
- [第 4 章 跑自动化测试](#第-4-章-跑自动化测试)
- [第 5 章 看懂架构与代码（学习路径）](#第-5-章-看懂架构与代码学习路径)
- [第 6 章 日常开发闭环（本地 → CI → 报告）](#第-6-章-日常开发闭环本地--ci--报告)
- [第 7 章 常见问题速查](#第-7-章-常见问题速查)
- [第 8 章 练习任务（检验真的学会）](#第-8-章-练习任务检验真的学会)

---

## 第 1 章 项目全景（先建立心智模型）

### 1.1 两个仓库一张表

| 维度 | C 端 smart-travel-app | B 端 smart-corporate-travel |
|---|---|---|
| 模仿产品 | 携程旅行（消费者） | 携程商旅（企业） |
| 业务域 | 机票 / 酒店 / 门票 / AI 行程助手 | 出差申请 / 审批 / 差标预订 / 月结开票 / AI 差旅助手 |
| backend 端口 | 8000 | 8001 |
| Flutter Web 静态端口 | 8080 | 8090 |
| 接口用例 | 29 条（TC-1001 ~ TC-1402） | 21 条（TC-2001 ~ TC-2021） |
| UI 用例 | 10 条（TC-1501 ~ TC-1532） | 15 条（TC-2101 ~ TC-2115） |
| 全量结果（本地实测） | 39 passed | 36 passed |
| 契约版本 | travel-v0.1 | corporate-v0.1 |
| 业务域标记 | domain="travel-booking" | domain="corporate-travel" |
| CI / 报告 | GitHub Actions + Allure Pages | 同左 |

### 1.2 架构四层 + 两条链（最重要的一张图）

```
┌─────────────────────────── 用例层 tests/ ───────────────────────────┐
│  tests/test_*.py（接口用例）      tests/ui/test_ui_*.py（UI 用例）    │
│  · 只写业务步骤与断言，零 locator、零环境搭建                          │
└──────────────┬────────────────────────────────────────────────────┘
               │ 通过 pytest fixture 注入依赖（不 new、不 import 被测代码）
┌──────────────▼──────────── 装配层 conftest.py ───────────────────────┐
│  接口链：_playwright → api_context → api_client → flight_api / ...    │
│  UI 链： _playwright → browser(session) → page(function 级隔离)       │
│  公共钩子：--tier 过滤、UI 用例前幂等 reset                            │
└──────────────┬────────────────────────────────────────────────────┘
               │
┌──────────────▼──────────────── 能力层 ──────────────────────────────┐
│  apis/   ：接口封装（base_api 发请求；business_api 按业务语义封装）     │
│  pages/  ：Page Object（Flutter 语义树定位、页面动作、断言辅助）        │
│  config/ ：Settings 单例，一切地址/Token 从 .env 读取                  │
└──────────────┬────────────────────────────────────────────────────┘
               │ HTTP (JSON 信封)        │ Playwright 驱动 Chromium
┌──────────────▼──────────── 被测系统 ─────────────────────────────────┐
│  Flask Mock 后端（统一信封 {code,message,data}，CORS 放行）            │
│  Flutter Web（Wasm 渲染，ensureSemantics 开语义树，CORS 访问后端）     │
│  AI 助手：DeepSeek 代理 / mock 规则模板 双模式                         │
└─────────────────────────────────────────────────────────────────────┘
```

两条链：
- **执行链**：pytest 启动 → 收集用例 → 请求 fixture → 夹具组装 api/pages → 调后端 / 驱动浏览器 → 断言
- **质量链**：契约文档 docs/ → 用例 trace 标记（TC 编号）→ Allure 报告 → CI 门禁

### 1.3 技术栈

| 组件 | 版本 | 作用 |
|---|---|---|
| pytest | 8.3.4 | 测试运行器（markers / fixtures / --tier 插件钩子） |
| Playwright (Python sync) | 1.48.0 | 接口请求上下文 + 浏览器自动化 |
| allure-pytest | 2.13.5 | 报告数据生成（--alluredir） |
| Flask | 3.0.3 | Mock 后端 |
| Flutter | 3.50.2（锁定） | 被测客户端，构建 Web 端 |
| DeepSeek API | — | AI 真实模式（llm）；测试环境用 mock 模式 |

### 1.4 双端目录结构（对照看）

```
smart-travel-app/                      smart-corporate-travel/
├── app/                # Flutter 前端  ├── app/
│   └── lib/                           │   └── lib/
│       ├── main.dart（语义树开关）      │       ├── main.dart
│       ├── pages/*.dart（5 页）        │       ├── pages/*.dart（5 页）
│       └── services/api.dart          │       └── services/api.dart
├── apps/backend/            # Mock 后端    ├── apps/backend/
│   ├── app.py（入口/鉴权/CORS）        │   ├── app.py
│   └── store.py / 业务模块             │   └── store.py
├── config/settings.py  # 配置单例     ├── config/settings.py
├── apis/               # 接口封装     ├── apis/
├── pages/              # Page Object  ├── pages/
├── tests/              # 接口用例     ├── tests/
│   └── ui/             # UI 用例      │   └── ui/
├── docs/               # 接口契约     ├── docs/
├── conftest.py         # 夹具装配     ├── conftest.py
├── pytest.ini          # markers      ├── pytest.ini
├── .env / .env.example # 环境变量     ├── .env / .env.example
└── .github/workflows/ci.yml           └── .github/workflows/ci.yml
```

---

## 第 2 章 环境准备（一次性）

### 2.1 检查清单（逐项验证，全部通过才能进入下一章）

| # | 工具 | 验证命令 | 预期 |
|---|---|---|---|
| 1 | Python / venv | `cd <仓库> && .venv/bin/python -V` | `Python 3.9.x`（双端仓库各有独立 .venv） |
| 2 | 依赖 | `.venv/bin/python -m pytest --version` | `pytest 8.3.4` |
| 3 | Playwright 内核 | `ls ~/Library/Caches/ms-playwright/` | 存在 `chromium-1140` 目录 |
| 4 | Allure CLI | `allure --version` | `2.46.1`（依赖 Java） |
| 5 | Java | `echo $JAVA_HOME` | 指向 `/Applications/PyCharm.app/Contents/jbr/Contents/Home` |
| 6 | Flutter | `~/flutter/sdk/bin/flutter --version` | `3.50.2` |
| 7 | .env | `ls .env`（双端仓库根） | 文件存在（不入库） |

### 2.2 第一次装依赖（新机器才需要）

```bash
cd /Users/lv/ven_document/TestProject/smart-travel-app
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium

# B 端重复一遍（独立 venv、独立依赖）
cd /Users/lv/ven_document/TestProject/smart-corporate-travel
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
```

### 2.3 Allure 与 Java（本机已配置，记录原理）

Allure CLI 是 Java 程序。本机未装独立 JDK，复用 PyCharm 自带 JBR：

```bash
# 已写入 ~/.zshrc，新终端自动生效；临时生效：
export JAVA_HOME=/Applications/PyCharm.app/Contents/jbr/Contents/Home
export PATH="$JAVA_HOME/bin:$PATH"
allure --version
```

### 2.4 Flutter SDK

已安装在 `~/flutter/sdk`，`~/.zshrc` 已配置 PATH 与中国镜像。若命令找不到用全路径 `~/flutter/sdk/bin/flutter`。

### 2.5 .env 文件（双端各一份，不入库）

C 端 `smart-travel-app/.env`：

```ini
BASE_URL=http://127.0.0.1:8000
API_TOKEN=dev-token
UI_BASE_URL=http://127.0.0.1:8080
DEEPSEEK_API_KEY=            # 留空 = mock 模式（测试必须保持留空）
DEEPSEEK_BASE_URL=https://api.deepseek.com
```

B 端 `smart-corporate-travel/.env` 仅端口不同（8001 / 8090）。

> 规则：环境地址 / Token 一律从 .env 读，代码里出现硬编码就是违规（hard-limits 第 3 条）。

---

## 第 3 章 把项目跑起来（手工体验业务链路）

> 目的：先用双手把业务走一遍，建立"被测系统长什么样"的直觉，再谈自动化。
> 每端固定三件套：backend（API）→ flutter build web（前端产物）→ 静态服务器（托管前端）。

### 3.1 端口与服务对照

| 服务 | C 端 | B 端 |
|---|---|---|
| Flask Mock 后端 | 8000 | 8001 |
| Flutter Web 页面 | 8080 | 8090 |
| AI 模式 | mock（DEEPSEEK_API_KEY 留空） | 同左 |

### 3.2 启动 C 端（6 步）

```bash
# ① 进入仓库
cd /Users/lv/ven_document/TestProject/smart-travel-app

# ② 构建前端产物（首次或前端代码改动后执行，约 1 分钟）
cd apps/flutter && ~/flutter/sdk/bin/flutter build web --release && cd ..

# ③ 启动 Mock 后端（后台运行，日志在 /tmp/c-backend.log）
nohup .venv/bin/python -m apps.backend.app > /tmp/c-backend.log 2>&1 &

# ④ 验证后端存活（返回 {"code":0,...,"status":"UP"}）
curl -s http://127.0.0.1:8000/healthz

# ⑤ 启动静态服务器托管前端（8080）
nohup .venv/bin/python -m http.server 8080 --bind 127.0.0.1 \
  --directory apps/flutter/build/web > /tmp/c-web.log 2>&1 &

# ⑥ 打开页面（首次加载 wasm 约 5~15 秒，白屏属正常）
open http://127.0.0.1:8080
```

> 为什么是 `python -m apps.backend.app` 而不是 `python apps/backend/app.py`？
> backend 是包结构（用了相对导入 `from .store import ...`），必须以模块方式运行。

### 3.3 C 端手工体验脚本（照着点）

**机票链路（核心）**
1. 默认顶部 Tab「机票」，出发/到达默认「上海 → 北京」，点「搜索」
2. 列表显示「航班列表（2）」：MU5101 ¥680（可订）、CA1832 ¥590（余票 0，不可订）
3. 点 MU5101 的「订 ECONOMY ¥680」→ 填乘机人姓名 + 证件号（默认 310101199001011234）→「提交订单」
4. 出现订单号后点「支付」→ 状态 ISSUED → 点「退票」→ 状态 REFUNDED

**酒店链路**
1. 切「酒店」Tab，城市默认「上海」，点「搜索」→ 3 家酒店
2. 「外滩悦居」点「预订」→「支付」→ 状态 CONFIRMED
3. 点「入住」→ 状态 COMPLETED → 此时才能点「点评」（状态机：未完成不允许点评）

**门票链路**
1. 切「门票」Tab，城市「上海」，搜索 → 迪士尼 T001 ¥575 等
2. 点「购买」→「支付」→ 状态 ISSUED → 点「退款」→ REFUNDED

**AI 行程助手**
1. 切「AI 助手」Tab，默认需求「帮我规划上海3天亲子游」
2. 点「生成行程」→ 出现「第一天 / 第二天 / 第三天」卡片 + 「模式：mock」

### 3.4 启动并体验 B 端（5 步）

```bash
cd /Users/lv/ven_document/TestProject/smart-corporate-travel
cd apps/flutter && ~/flutter/sdk/bin/flutter build web --release && cd ..
nohup .venv/bin/python -m apps.backend.app > /tmp/b-backend.log 2>&1 &
curl -s http://127.0.0.1:8001/healthz
nohup .venv/bin/python -m http.server 8090 --bind 127.0.0.1 \
  --directory apps/flutter/build/web > /tmp/b-web.log 2>&1 &
open http://127.0.0.1:8090
```

**B 端手工体验脚本（一条完整业务链）**
1. 「申请」Tab：默认表单（张三 / 研发部 / 北京 / 2026-12-20~22 / 参加技术峰会）→「提交申请」
   → 提示「申请提交成功：AP0001，差标 2400 元，正常审批流」（北京差标 800 元/天 × 3 天）
2. 「审批」Tab：申请单号填 `AP0001` →「查询状态」→ 显示 PENDING →「通过」→ 提示「审批完成：APPROVED」
3. 「预订」Tab：申请单号 `AP0001`，默认金额 600 →「差标校验」→「差标校验通过（日限 800 元）」
   →「企业预订」→ 提示「预订成功：BKxxxx（COMPANY 支付）」
4. 「结算」Tab：月份填当前月（如 `2026-12`）→「查询账单」→ 显示「共 1 笔预订，总额 600 元」
   →「申请开票」→ 提示「开票成功：INV-2026-12-xxxx」
5. 「AI 助手」Tab：默认问题「我们公司的差标是多少？」→「提问」→ mock 答案 +「模式：mock」

**异常体验（理解拦截逻辑，这些就是自动化用例的来源）**
- 申请页预算填 `5000`（> 差标 2400）→ 提交 → 提示「预算超差标需升级审批」；此时审批不勾 force 直接通过会被拦截
- 审批页单号填 `AP-1000`（不存在）→ 查询 → 「申请单不存在」
- 预订页金额改 `2000` → 差标校验 → 「超出差标 1200 元（日限 800 元），无法预订」

### 3.5 mock 与 llm 双模式（AI 助手）

- `.env` 中 `DEEPSEEK_API_KEY` 为空 → **mock 模式**：内置规则模板回答，输出确定，**自动化测试唯一允许的模式**
- 填了真实 key → **llm 模式**：代理调用 DeepSeek，输出不确定，仅供人工演示
- 响应里 `data.mode` 字段会标明当前模式，用例断言 `mode == "mock"`

### 3.6 停止服务

```bash
# 按端口杀（把 8000 替换成 8001 / 8080 / 8090 可停其他服务）
lsof -iTCP:8000 -sTCP:LISTEN -t | xargs kill

# 查看谁占着端口
lsof -iTCP:8000 -sTCP:LISTEN
```

---

## 第 4 章 跑自动化测试

### 4.1 运行前必须确认（否则 UI 用例全挂）

1. backend 已启动且是 **mock 模式**（8000 / 8001 端口 UP）
2. 静态服务器已启动（8080 / 8090 端口 UP）
3. 当前目录是仓库根（有 conftest.py 和 pytest.ini 的那层）

```bash
# 一键体检（四个端口都应有输出）
for p in 8000 8001 8080 8090; do lsof -iTCP:$p -sTCP:LISTEN -t > /dev/null \
  && echo "$p UP" || echo "$p DOWN"; done
```

### 4.2 命令速查表（双端通用，在各自仓库根执行）

| 目的 | 命令 |
|---|---|
| 全量（接口 + UI） | `.venv/bin/python -m pytest tests -q` |
| 只跑冒烟（P0） | `.venv/bin/python -m pytest tests --tier smoke -q` |
| 只跑接口 | `.venv/bin/python -m pytest tests --ignore=tests/ui -q` |
| 只跑 UI | `.venv/bin/python -m pytest tests/ui -q` |
| 单文件 | `.venv/bin/python -m pytest tests/api/test_flight.py -q` |
| 单用例 | `.venv/bin/python -m pytest "tests/api/test_flight.py::test_flight_search_default_route" -q` |
| 名字过滤 | `.venv/bin/python -m pytest tests -k "hotel" -q` |
| 看用例清单不执行 | `.venv/bin/python -m pytest tests --collect-only -q`（实测不会触发自动清理，产物不会被误清） |
| 生成 Allure 数据 | 无需传参，`pytest.ini` 的 addopts 已带 `--alluredir=artifacts/allure-results --clean-alluredir` |
| 看报告 | `allure serve artifacts/allure-results` |

> 铁律：永远用 `.venv/bin/python -m pytest`，不要裸 `pytest`（否则本地模块 apis/pages/config 导入失败）。

实测参考：C 端全量 39 条约 90 秒；`--tier smoke` 筛出 18 条；B 端全量 36 条约 100 秒，smoke 17 条。

### 4.3 双端用例清单（编号即需求追溯 ID）

**C 端接口（29 条）**

| 文件 | 编号段 | 覆盖内容 |
|---|---|---|
| tests/api/test_auth.py | TC-1001 ~ TC-1011 | 登录/鉴权/账户余额/库存造数接口 |
| tests/api/test_flight.py | TC-1101 ~ TC-1107 | 机票搜索/下单/支付/退票/异常（无票、参数、状态机） |
| tests/api/test_hotel.py | TC-1201 ~ TC-1206 | 酒店搜索/预订/支付/入住/点评/异常 |
| tests/api/test_ai.py | TC-1301 ~ TC-1303 | AI 行程 mock 模式/参数校验/天数越界回落 |
| tests/api/test_ticket.py | TC-1401 ~ TC-1402 | 门票搜索+购买支付退款 |

**C 端 UI（10 条）**：test_ui_flight.py（TC-1501~1503）、test_ui_hotel.py（TC-1511~1513）、test_ui_ticket.py（TC-1521~1522）、test_ui_ai.py（TC-1531~1532）

**B 端接口（21 条）**：test_application.py / test_approval.py / test_booking.py / test_settlement.py / test_ai.py（TC-2001~2021，覆盖申请/审批/差标/预订/结算/开票/AI 全状态机）

**B 端 UI（15 条）**：test_ui_application.py（TC-2101~2103）、test_ui_approval.py（TC-2104~2107）、test_ui_booking.py（TC-2108~2110）、test_ui_settlement.py（TC-2111~2113）、test_ui_ai.py（TC-2114~2115）

### 4.4 拆解一条用例（13 列元数据怎么落在代码里）

打开 `smart-corporate-travel/tests/ui/test_ui_booking.py`，看 TC-2109：

```python
@pytest.mark.tier("core")                                  # ③ 优先级（13列"优先级"列）
@pytest.mark.trace(contract="corporate-v0.1", req="TC-2109")  # ④ 契约+需求追溯（13列"ID"列）
def test_booking_policy_check_over_daily_limit_rejected(page, approved_app):
    """TC-2109 P1 预订_差标校验_金额超日限拦截。          # ① 用例名+优先级

    步骤：金额填 2000（> 日限 800）→ 差标校验。
    预期：消息「超出差标 1200 元（日限 800 元），无法预订」。  # ② 前置/步骤/预期
    """
    booking = BookingPage(page)        # ⑤ 页面对象（用例里没有一行 locator）
    booking.open()                     # ⑥ 切到预订 Tab
    booking.fill_app_id(approved_app)  # ⑦ 夹具注入的造数：已审批申请 AP0001
    booking.fill_amount("2000")        # ⑧ 金额改 2000（键盘输入，PO 内封装）
    booking.check()
    booking.expect_message("超出差标 1200 元（日限 800 元），无法预订")  # ⑨ 断言带期望值
```

对照 13 列模板：ID→`req`、模块→文件名、优先级→`tier`、用例名称→函数 docstring 首行、前置条件→`approved_app` 夹具、请求 URL/方法/头/参数→`apis/` 封装（用例不关心）、预期结果→最后一行断言、实际结果→跑完自动进 Allure。

### 4.5 失败排查三步法

1. **看断言实际值**：失败信息里 `实际 xxx` 与期望对比（我们的断言都强制带实际值）
2. **单条复跑拿现场**：`.venv/bin/python -m pytest "<用例路径>" -q`，必要时加 `--tier` 无关，直接看 traceback 里等待的是什么语义文本
3. **分层定位**：
   - 接口用例挂 → 先 `curl` 目标接口（多半是 backend 没起 / 数据被上一轮污染，UI 用例自带 reset 但接口用例看具体文件）
   - UI 用例挂「waiting for get_by_text…」→ 页面没渲染 / 服务没起 / Playwright 定位器过时（打开 8080 手工看一眼）

### 4.6 Allure 报告

```bash
# 本地实时查看（自动开浏览器，Ctrl+C 停止）
allure serve artifacts/allure-results

# 或生成静态报告目录
allure generate artifacts/allure-results -o artifacts/allure-report --clean
```

- CI 每次跑完自动发布公网版：`https://egaamihea.github.io/smart-travel-app/`、`https://egaamihea.github.io/smart-corporate-travel/`（首次需在仓库 Settings → Pages 选 gh-pages 分支）
- 报告重点页：**Suites**（用例树）、**Behaviors**（按 domain/tier 分组）、**Trends**（CI 多轮后出现历史趋势）

---

## 第 5 章 看懂架构与代码（学习路径）

> 建议按下面顺序精读，每步都回答"看什么 / 学到什么"。C 端 B 端结构完全同构，读熟一端另一端是送分题。

### 5.1 依赖方向铁律（先背下来）

```
用例层 → conftest 夹具 → apis/ + pages/ → config
                   ↘ 不允许出现：用例直接 import 被测代码 / 用例里写 locator / 任何层写死地址
```

### 5.2 精读七步

**第 1 步 `README.md`**（5 分钟）
看什么：项目定位表、快速开始、工程状态勾选。学到：仓库是干什么的、怎么一键启动。

**第 2 步 `config/settings.py`**（10 分钟）
看什么：`load_dotenv()` + `Settings` 单例 + `ready / ui_ready` 属性。
学到：为什么用例跳过（skip）而不是报错——缺配置时夹具主动 `pytest.skip`。
对照点：`BASE_URL`（接口）与 `UI_BASE_URL`（页面）是两条链各自的入口。

**第 3 步 `apis/base_api.py`**（10 分钟）
看什么：`ApiClient.post/get` 如何在 headers 注入 Token、统一 decode。
学到：接口用例为什么不用自己拼 URL/鉴权——能力收敛层。

**第 4 步 `conftest.py`**（20 分钟，全项目最核心的装配文件）
C 端看四个要点：
- `pytest_addoption` + `pytest_collection_modifyitems`：`--tier smoke` 过滤的实现（约 20 行钩子）
- 接口链：`_playwright → api_context(带 Bearer 头) → api_client → flight_api…`
- UI 链：`browser(session 级复用进程) → page(function 级 new_context，用例间隔离)`
- 跳过策略：`settings.ready / settings.ui_ready` 不满足时 skip
学到：什么是"分层依赖注入"——用例要什么就声明什么，装配层负责怎么造。

**第 5 步 `pages/base_page.py`**（30 分钟，UI 自动化的灵魂，见 5.3 专题）

**第 6 步 `pages/flight_page.py`（C）或 `pages/application_page.py`（B）**（15 分钟）
看什么：类内私有 locator（`self._btn = page.get_by_role(...)`）、动词方法（`search()/submit()/fill_budget()`）。
学到：用例层零 locator 的落地方式；`_set_field` 键盘输入为什么是统一入口。

**第 7 步 `tests/api/test_flight.py` 与 `tests/ui/test_ui_flight.py`**（15 分钟）
看什么：`pytestmark` 域标记、`tier/trace` 元数据、fixture 参数注入（`flight_api` / `page`）。
学到：13 列模板如何映射成代码（4.4 节已拆解）。

**加分第 8 步 `docs/` 契约文档 + `.github/workflows/ci.yml`**
契约驱动：断言里的错误码/字段来自 `docs/api_*_contract.md`，改契约必须同步改用例（trace.req 追溯）。

### 5.3 Flutter 语义树专题（UI 自动化的四个关键认知）

Flutter Web 是 Canvas 渲染，DOM 里看不到控件——自动化能成立全靠语义树：

1. **语义树开启**：`apps/flutter/lib/main.dart` 中 `SemanticsBinding.instance.ensureSemantics()`，把控件语义输出成 `<flt-semantics>` DOM 节点（文本在内容或 aria-label）。
2. **等待就绪**：`goto` 后先等 `locator("flt-semantics").first` attached（嵌套节点必须 `.first` 防 strict 多重匹配），再等 Tab 可见 = 首帧渲染完成。首次加载含 wasm 下载需 10~20 秒，超时上限设 60 秒。
3. **双型节点定位**：文本可能藏在两类节点里——Text 型（`get_by_text` 能匹配的列表标题/提示）与组合型（文本在 `aria-label`，只能 `get_by_label`）。所以 `BasePage._sem()` 统一写成：

```python
self.page.get_by_text(re.compile(text)).or_(self.page.get_by_label(re.compile(text)))
```

> 细节：`get_by_text` 传字符串只做字面子串匹配、**不解析正则**，所以动态断言（单号 `BK\d+`）必须显式 `re.compile`（这就是曾经 4 条用例同时失败的根因）。

4. **输入框必须键盘输入**：实测 `fill()` 对语义输入框**完全无效**（fill 后 value 恒为 None、提交仍是旧值），唯一可靠方案是「click 聚焦 → 全选 → Backspace → `keyboard.type()`」：

```python
def _set_field(self, locator, value):
    locator.click()
    self.page.keyboard.press(self._SELECT_ALL)   # macOS: Meta+a / Linux CI: Control+a
    self.page.keyboard.press("Backspace")
    self.page.keyboard.type(value)
```

> `_SELECT_ALL` 按 `sys.platform` 自动切换，这是 CI（ubuntu）和本地（mac）都能跑通的关键。

### 5.4 四条硬约束（hard-limits）及其由来

| 约束 | 由来（踩过的坑） |
|---|---|
| 定位器只进 PO 类 | 页面改版时只改 PO 一处；用例里出现 locator 必然散落腐化 |
| 禁止 `time.sleep` | 固定等待既慢又不稳；一律 `expect(...)` / `wait_for_*` 条件等待 |
| 地址/账号/Token 只从配置读 | 硬编码导致换环境就要改代码；`.env` 不入库防密钥泄漏 |
| 造数必须幂等 | `reset` 后重建（单号 AP0001 可预期），否则断言不可复现 |

---

## 第 6 章 日常开发闭环（本地 → CI → 报告）

### 6.1 标准流程（改任何东西都走这套）

```bash
# ① 本地验证（先跑冒烟，快）
.venv/bin/python -m pytest tests --tier smoke -q

# ② 改完跑全量
.venv/bin/python -m pytest tests -q

# ③ 提交推送（push 会自动触发 CI）
git add -A && git commit -m "feat: xxx" && git push

# ④ 看 CI：仓库页 → Actions → 最新 run（全程约 10~15 分钟）
#    失败的步骤展开日志复制出来定位
```

### 6.2 CI 流水线逐步解读（.github/workflows/ci.yml）

| 步骤 | 在干什么 | 对应本地命令 |
|---|---|---|
| Setup Python 3.11 | CI 环境 Python + pip 缓存 | — |
| Install dependencies | pip install + playwright 内核 | 2.2 节 |
| Setup Flutter 3.50.2 | 锁定与本地同版本（防语义树行为漂移） | — |
| Build Flutter Web | 产出 apps/flutter/build/web | `flutter build web --release` |
| Start mock backend | 起 8000/8001 + healthz 探活循环 | 3.2 节③④ |
| Start static server | 起 8080/8090 | 3.2 节⑤ |
| Run API + UI tests | 全量 pytest + --alluredir | 4.2 节 |
| Build + Publish Allure | 生成报告发 gh-pages（历史趋势累积） | 4.6 节 |

> 两个易踩的 CI 工程细节（本仓库已内置修复）：
> 1. **`permissions: contents: write` 必须有**：新仓库的 `GITHUB_TOKEN` 默认只读，发布 gh-pages 会 403（首轮 CI 失败的根因）。
> 2. **`concurrency` 防并发**：连续两次 push 会产生两个 run 同时抢写 gh-pages 分支，用 `cancel-in-progress: true` 自动取消旧 run。

触发条件：push main / PR 到 main / 手动 Run workflow。

### 6.3 GitHub Pages 开启（首次一次性）

1. 仓库页 → Settings → 左侧 Pages
2. Source 选 **Deploy from a branch** → Branch 选 **gh-pages**、目录 **/ (root)** → Save
3. 等 1~2 分钟出现 "Your site is live"
4. 访问 `https://egaamihea.github.io/<仓库名>/`

### 6.4 手动触发 CI

Actions 页 → 左侧 CI → 右侧 **Run workflow** → 分支 main → Run。常用于：没改代码但想重跑 / 验证 Pages 更新。

---

## 第 7 章 常见问题速查

| 现象 | 原因 | 解决 |
|---|---|---|
| `unrecognized arguments: --tier` | 旧版 conftest 无该选项 | 已内置钩子（C 端/B 端 conftest.py），若报错确认拉的是最新代码 |
| `ModuleNotFoundError: apis / pages / config` | 裸 `pytest` 未把仓库根加入 sys.path | 改用 `.venv/bin/python -m pytest` |
| `allure: Unable to locate a Java Runtime` | JAVA_HOME 未生效 | `export JAVA_HOME=/Applications/PyCharm.app/Contents/jbr/Contents/Home` 后重试 |
| `flutter: command not found` | PATH 未加载 | 用全路径 `~/flutter/sdk/bin/flutter` 或 `source ~/.zshrc` |
| UI 用例全卡 `waiting for flt-semantics` | 静态服务器没起 / build 产物旧 | 检查 8080/8090 UP；重新 `flutter build web` |
| UI 用例过但页面数据乱 | 上轮运行残留数据 | UI 用例自带 autouse reset；接口用例受上个文件影响时先手动 `POST /api/admin/reset` |
| `curl` 返回 000、服务端口在但不应答 | Flask debug reloader 僵死 | 杀掉重启：`lsof -iTCP:8000 -sTCP:LISTEN -t \| xargs kill`（debug 默认已关闭，需热重载才 `FLASK_DEBUG=1`） |
| 输入框 fill 后提交还是旧值 | fill 对 Flutter 语义框无效 | PO 的 `_set_field` 已封装键盘方案，不要绕过 PO 直接用 fill |
| 断言动态单号（BK/INV）失败 | get_by_text 不解析字符串正则 | 断言文本里显式写正则（`r"预订成功：BK\d+"`），`_sem` 已统一 re.compile |
| Actions badge / 报告链接 404 | 仓库私有，匿名访问不可见 | 登录 GitHub 查看；Pages 开启后公网报告才可访问 |
| 私有仓库如何确认 CI 成功 | badge/API 匿名查不到（返回 404） | 探测报告分支：`git ls-remote origin gh-pages`，有输出=CI 已成功发布过报告；无输出=失败或未跑完 |
| CI 发布报 `src refspec gh-pages does not match any` | simple-elf action 在 allure-history 里留了 root 所属 `.git`，peaceiris 复制时分支被污染（commit 落 master） | 已弃用 peaceiris，改手写 git 发布脚本（先 `sudo rm -rf allure-history/.git` 再 clone/init gh-pages 后推送） |
| 报告里混入旧数据 | 多次运行产物累积 | addopts 已默认 `--clean-alluredir`，每次**真实运行**开始前清空 `artifacts/allure-results`；`--collect-only` 实测不触发清理，可放心用来数用例 |
| CI 在 ubuntu 上全选无效 | Meta+a 是 macOS 键 | `BasePage._SELECT_ALL` 已按平台切换 Control+a |

---

## 第 8 章 练习任务（检验真的学会）

按顺序做完这 6 个任务，你就具备"独立接手该项目"的水平：

| # | 任务 | 验收标准 |
|---|---|---|
| 1 | 启动双端（各 3 条命令）+ 手工走完 C 端机票链路 | 页面能下单→支付→退票；`/healthz` 返回 UP |
| 2 | 跑双端冒烟：`--tier smoke` | C 端 18 passed、B 端 17 passed |
| 3 | 打开 TC-1102 用例，说出它断言什么、用了哪些 fixture | 能口头复述断言三层：HTTP 码 + 业务码 + 关键字段 |
| 4 | 新增一条接口用例：差标边界（B 端金额恰好 800 元应通过） | 照 test_booking.py 模式新增、带 `tier/trace` 元数据、跑绿 |
| 5 | 新增一条 UI 用例：C 端酒店搜索"北京"无结果提示 | 先加 PO 方法（定位器只在 PO），用例层零 locator，跑绿 |
| 6 | 推送触发 CI，在 Pages 报告看到本次新 run + Trends 多一个点 | Actions 绿 + 报告链接可访问 |

完成 1~3 说明你会用；完成 4~5 说明你会改；完成 6 说明你懂交付闭环。

---

## 附：常用路径速查

| 资源 | 路径/地址 |
|---|---|
| C 端仓库 | /Users/lv/ven_document/TestProject/smart-travel-app |
| B 端仓库 | /Users/lv/ven_document/TestProject/smart-corporate-travel |
| Flutter SDK | ~/flutter/sdk |
| Allure CLI | /usr/local/bin/allure（JAVA_HOME→PyCharm JBR） |
| Playwright 内核 | ~/Library/Caches/ms-playwright/chromium-1140 |
| C 端报告 | https://egaamihea.github.io/smart-travel-app/ |
| B 端报告 | https://egaamihea.github.io/smart-corporate-travel/ |
| GitHub Actions | https://github.com/EgaamiHea/<仓库名>/actions |
