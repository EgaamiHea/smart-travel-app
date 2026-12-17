# miniapp/ —— 智能旅行小程序端（被测工程）

> 用途：给测试同学一个**可以被测**的微信小程序工程，用来跑通"需求 → 用例 → 执行 → 分诊 → 提单 → 复盘"的完整流程。
> 后端：直连本仓库 `backend/`（Flask Mock，端口 8000），契约见 [../docs/api_flight_contract.md](../docs/api_flight_contract.md)。
> 配套用例清单：[../docs/用例草稿-小程序机票主链路.md](../docs/用例草稿-小程序机票主链路.md)；测试方案：[../docs/小程序自动化测试方案.md](../docs/小程序自动化测试方案.md)。

## 一、跑起来

### 1. 启后端（本仓库根执行）

```bash
cd /Users/lv/ven_document/TestProject/smart-travel-app
nohup .venv/bin/python -u -m backend.app > /tmp/c-backend.log 2>&1 &
curl -s http://127.0.0.1:8000/healthz     # 期望 {"code":0,...,"status":"UP"}
```

### 2. 导入小程序工程

1. 装「微信开发者工具」（Stable 版），登录一个有开发者权限的微信号；
2. 导入项目 → 目录选 `miniapp/` → AppID 选**测试号**（工程内已填 `touristappid`）；
3. 详情 → 本地设置 → 勾选 **「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」**
   （否则请求 `http://127.0.0.1:8000` 会被拦，这是小程序联调第一大坑）；
4. 详情 → 本地设置 → 调试基础库 ≥ 2.19.4；
5. 编译，模拟器出现机票页即成功。

### 3. 手工体验路径（先建立被测直觉）

| 路径 | 操作 | 期望 |
|---|---|---|
| 搜索 | 机票页 → 默认「上海→北京」→ 点「搜索」 | 列表 2 条：MU5101 ¥680、CA1832 ¥590 |
| 下单 | 点 MU5101 的「订 ECONOMY ¥680」→「提交订单」 | 跳订单详情，状态「待支付」 |
| 支付 | 点「去支付」→ 选「余额支付」 | 状态「已出票」，出现票号 |
| 退票 | 点「申请退票」 | 状态「已退款」，提示实际退款金额 |
| 改签 | 已出票订单 →「去改签」→ 提交 | 提示改签成功与差价 |
| 造数 | 「我的」页 →「重置基线数据」/「设置余额」 | 余额、库存回到基线 |

## 二、目录结构

```
miniapp/
├── app.js / app.json / app.wxss     # 全局：环境装载、路由、tabBar、分包、共享样式
├── config/env.js                    # 环境真相源：envVersion → baseUrl/token（对标 config/settings.py）
├── api/flight.js                    # 接口层：字段与契约一一对应（对标 apis/flight_api.py）
├── utils/
│   ├── request.js                   # wx.request 封装：鉴权注入、信封解包、错误分类、请求流水
│   ├── format.js                    # 展示层纯函数（无 wx 依赖 → 可单测）
│   ├── validate.js                  # 表单校验纯函数
│   └── storage.js                   # 本地存储出口（订单索引、乘机人、环境覆盖）
├── pages/
│   ├── flight/                      # Tab 机票：搜索、列表、canvas 价格图、定位授权
│   ├── order-create/                # 填写订单
│   ├── order-detail/                # 详情：支付 / 退票 / 改签入口
│   ├── order-list/                  # Tab 订单（本地索引聚合，支持下拉刷新）
│   └── mine/                        # Tab 我的：环境自检、Token 注入、造数入口
└── packageFlight/                   # 分包：change（改签）、rules（退改规则）
```

## 三、为测试专门留的钩子（不是业务需求，是可控性设计）

| 钩子 | 位置 | 怎么用 |
|---|---|---|
| 请求流水 | `getApp().globalData.reqLog`，`utils/request.js` 的 `getReqLog(path)` / `clearReqLog()` | 断言"某接口被调了几次"，用于「端上拦截不该发请求」类用例 |
| 元素 id | 每个页面元素都带语义化 `id`（`#btn-search` / `#flight-card-MU5101` / `#od-status`） | 自动化优先按 id 定位，符合"定位器优先级 test-id > data-* > 文本 > CSS" |
| 页面数据 | `Page.data` 全量可读（minium 可直接取） | 语义层断言取 data，像素层断言取截图，两者可交叉验证 |
| Token 覆盖 | 「我的」页 `#input-token` + `#btn-save-token`，落 storage | 注入无效 token 验 401，不改代码不重编译 |
| baseUrl 覆盖 | 「我的」页 `#input-base-url` + `#btn-save-base-url` | 把端上指向另一套 Mock 后端 |
| 造数入口 | 「我的」页 `#btn-reset-data` / `#btn-set-balance`，仅 `envVersion === 'develop'` 可见 | 环境隔离：体验版自动隐藏，本身就是个测点 |
| 深链入口 | `project.config.json` 的 `condition.miniprogram.list` 已配 4 条编译模式 | 直达下单页 / 分包页，做跳页与分包用例 |

## 四、刻意保留的工程"不完美"（供练习，非 bug 答案）

1. **没有订单列表接口**：订单页靠本地单号索引逐个查详情，重置数据后必然出现"查不到"的降级态。
2. **canvas 价格图**：里面的文字无法用 selector 定位，只能靠像素层断言。
3. **规则页文案 / 端上展示值 / 后端返回值三者不一定同源**——请自己验证它们是否一致。
4. **业务口径类字段（手续费比例、支付渠道范围）在文档里标了 ❓ 待确认**，实现按某一口径落地。
5. **同一份校验规则在端上与后端各写一遍**（证件号、手机号）——请确认两边是否等价。

> 上面每一条都是可测的。具体哪些已经埋成缺陷，见练习卷与答案卷，别提前翻答案卷。

## 五、练习入口

- 任务卷（不含答案）：[../docs/小程序缺陷提报练习-任务卷.md](../docs/小程序缺陷提报练习-任务卷.md)
- 答案卷（复盘时用）：[../docs/小程序已知缺陷-答案卷.md](../docs/小程序已知缺陷-答案卷.md)
