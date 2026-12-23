# smart-travel-app

[![CI](https://github.com/EgaamiHea/smart-travel-app/actions/workflows/ci.yml/badge.svg)](https://github.com/EgaamiHea/smart-travel-app/actions)
[![Allure Report](https://img.shields.io/badge/Allure-Report-brightgreen)](https://egaamihea.github.io/smart-travel-app/)

一站式旅行平台（学习项目）：参考主流 OTA（在线旅行平台）的公开业务模式，覆盖机票、酒店、门票玩乐三大业务域，并内置 AI 行程助手智能体。项目包含 Flutter 客户端（Web + Android 双端）、Flask 契约化 Mock 后端与 pytest + Playwright 自动化测试工程。

## 一、项目定位

| 角色 | 说明 |
|---|---|
| 被测系统 | Flutter App（Web 端 + Android 模拟器端）+ Flask Mock 后端 + AI 智能体服务 |
| 测试工程 | pytest + Playwright：接口自动化（契约驱动）+ Web UI 自动化（Page Object） |
| 学习目标 | 自动化测试开发工程师方向的面试项目：契约测试、Mock 策略、分层架构、CI 流水线 |

## 二、架构总览

```
┌─────────────────────────────────────────────┐
│  测试工程（pytest + Playwright + Allure）      │
│  tests/ 用例层 → apis/ + pages/ 封装层        │
└───────────────┬─────────────────────────────┘
                │ HTTP
┌───────────────▼─────────────────────────────┐
│  backend/  Flask 契约化 Mock 后端（127.0.0.1:8000）│
│  ├── 机票 / 酒店 / 门票玩乐 业务接口             │
│  └── ai_agent/ AI 行程助手（代理 DeepSeek）     │
└───────────────┬─────────────────────────────┘
                │ HTTP
┌───────────────▼─────────────────────────────┐
│  app/  Flutter 客户端（Web + Android）        │
│  lib/pages/ 首页/机票/酒店/门票/AI 助手        │
│  lib/services/ API 调用层                     │
└─────────────────────────────────────────────┘
```

## 三、业务域（一期）

1. **机票链**：搜索航班 → 比价 → 选舱位 → 乘机人 → 支付 → 出票 → 退改签
2. **酒店链**：搜索 → 筛选比价 → 房型 → 下单支付 → 点评
3. **门票玩乐链**：景区门票 → 一日游 → 下单出票
4. **AI 智能体链**：自然语言行程规划 → 生成行程 → 关联商品一键下单

接口契约基线见 `docs/`（未确认项以 ❓ 标注）。

## 四、目录结构

```
smart-travel-app/
├── apps/                # ① 被测系统（SUT，各端产品代码）
│   ├── backend/         #    Flask Mock 后端 + AI 智能体
│   ├── flutter/         #    Flutter 客户端（flutter create 生成）
│   └── miniapp/         #    微信小程序（WXML+JS，直连 backend:8000）
├── tests/               # ② 测试工程（pytest 的 testpaths，按分层镜像）
│   ├── conftest.py      #    全局夹具装配
│   ├── api/             #    接口层
│   │   └── clients/     #      接口封装（URL 拼接与请求只允许出现在这里）
│   ├── ui/              #    Web/Flutter UI 层
│   │   └── pages/       #      Page Object（定位器只允许出现在类内）
│   ├── mini/            #    小程序 minium E2E 层
│   │   └── pages/       #      小程序 Page Object
│   └── perf/            #    性能压测（locust 场景 + 基线报告）
├── config/              # ③ 治理/共享：Settings 单例（环境变量读取，禁止硬编码）
├── framework/           #    自研 pytest 插件 + 四道质量门禁
├── tools/               #    治理脚本（索引/门禁校验）
├── docs/                #    系分 + 接口契约基线 + 带练手册
├── knowledge/           #    故障与经验知识条目
├── artifacts/           #    测试产物（gitignore，不入库）
├── pytest.ini           #    收集范围、markers、Allure 落盘
├── requirements.txt     #    唯一依赖入口
└── .env.example         #    环境变量模板（.env 不入库）
```

## 五、快速开始

```bash
# 1. 后端 Mock
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 手动填写 DEEPSEEK_API_KEY
python -m apps.backend.app    # 默认 127.0.0.1:8000

# 2. 接口测试
python -m pytest tests/api/ --tier smoke

# 3. Flutter 客户端（Web 端）
cd apps/flutter && flutter run -d chrome   # 需 Flutter SDK

# 4. Web UI 自动化（前置：构建并静态托管前端产物）
cd apps/flutter && flutter build web \
  --dart-define=API_BASE_URL=http://127.0.0.1:8000 \
  --dart-define=API_TOKEN=dev-token
cd build/web && python3 -m http.server 8080 &
cd ../../.. && python -m pytest tests/ui/ -v

# 5. 性能压测（前置：后端已启动；场景模型见 tests/perf/README.md）
.venv/bin/locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000 \
    --headless -u 20 -r 5 -t 60s --csv tests/perf/baseline
```

UI 自动化说明：被测对象为 Flutter Web 语义树（SemanticsBinding.ensureSemantics），
Playwright 通过 get_by_role / get_by_label 定位；语义节点分两类——Text 型（文本在
元素内容）与组合型（文本在 aria-label），PO 基类 `_sem()` 统一兼容。AI 用例约定
backend 以 mock 模式启动（不注入 DEEPSEEK_API_KEY）以保证断言确定性。

## 六、工程状态

- [x] M0 环境搭建（Flutter SDK + Android SDK + 模拟器）
- [x] M1 契约基线 + Mock 后端 + 接口自动化
- [x] M2 Flutter 客户端核心页面
- [x] M3 AI 智能体（行程助手 + AI 辅助测试）
- [x] M4 自动化测试（接口 29 用例 + Web UI 10 用例全绿）
- [x] M5 CI 流水线接入（GitHub Actions：构建 + 全量测试 + Allure 报告发布 Pages）
- [x] M6 性能测试（locust 轻写重读模型：20 并发 ≈101 RPS / 0 失败，详见 perf/README.md）

> Allure 测试报告：https://egaamihea.github.io/smart-travel-app/
> （首次启用需在仓库 Settings → Pages → Source 选择 `gh-pages` 分支；
> 本地查看：`allure serve artifacts/allure-results`）

## 七、声明（Disclaimer）

- 本项目为**个人学习与技术练习项目**，用于练习全栈开发与测试工程化（pytest / Playwright / Allure / CI/CD），**不用于任何商业用途**。
- 产品形态**参考主流 OTA（在线旅行平台）的公开业务模式**；本项目为 EgaamiHea 独立开发的学习作品，与任何商业旅行平台及其关联公司**无任何关联**，非其官方产品，也未获任何授权、赞助或认可。
- 本项目**不包含**上述平台的任何代码、数据、图片、素材或商标，所有界面均由自行编写代码实现。
- 项目内所有数据（航班、酒店、景点、订单、用户等）均为 **Mock 虚构数据**，与任何真实企业、个人及业务无关。
