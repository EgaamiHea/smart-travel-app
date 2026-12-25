---
title: docs/ 文档目录索引
owner: qa
status: active
last_reviewed: 2026-12-25
scope: docs/README.md
---

# docs/ 文档目录

存放接口契约基线、用例草稿、操作手册与复盘记录。**契约文档是测试断言的唯一基准**，其他文档不得与契约冲突。

## 契约基线（断言唯一基准）

| 文件 | 职责 |
|---|---|
| [api_flight_contract.md](api_flight_contract.md) | 机票接口契约 v0.2（未确认项以 ❓ 标注） |
| [api_hotel_contract.md](api_hotel_contract.md) | 酒店接口契约草案 |
| [api_ticket_contract.md](api_ticket_contract.md) | 门票玩乐接口契约草案 |

## 用例草稿（13 列模板，落地前状态）

| 文件 | 覆盖范围 | ID 段 |
|---|---|---|
| [用例草稿-机票改签.md](用例草稿-机票改签.md) | 机票改签（Web 端） | TC-1521~1532 |
| [用例草稿-小程序机票主链路.md](用例草稿-小程序机票主链路.md) | 小程序端机票搜索→下单→支付 + 平台特性 | TC-1601~1612、TC-1631~1634 |

## 小程序端（minium + 原生 WXML/JS 工程）

| 文件 | 职责 |
|---|---|
| [小程序自动化测试方案.md](小程序自动化测试方案.md) | 分层选型、环境 SOP、目录与 PO 骨架、CI 决策、里程碑 |
| [小程序缺陷提报练习-任务卷.md](小程序缺陷提报练习-任务卷.md) | T1~T6 练习任务卷，**不含答案** |
| [探索记录-小程序机票主链路-阶段3.md](探索记录-小程序机票主链路-阶段3.md) | T2 手工探索实测记录：现象 / reqLog / AppData / 后端证据 / 初步分诊，作阶段 4 输入 |
| [三端交叉分诊-机票主链路-阶段4.md](三端交叉分诊-机票主链路-阶段4.md) | 同一场景 L1/L2/L3 三端对照：以契约为基准判定缺陷共性/独有、定位归属、反哺用例 |
| [需求确认单-机票主链路契约待回填项.md](需求确认单-机票主链路契约待回填项.md) | 契约 ❓/缺口项（退票费率分档、订单号唯一性、聚合支付范围）的封闭问法与回填影响 |
| [缺陷单集-机票主链路前端缺陷.md](缺陷单集-机票主链路前端缺陷.md) | D-01/02/04/06 四条前端缺陷的复现/实测/契约期望/关联回归用例，可直接逐条提 GitHub issue |
| [小程序已知缺陷-答案卷.md](小程序已知缺陷-答案卷.md) | 6 真 + 2 假缺陷的位置、根因、捕获矩阵、反向验证实验 |

被测工程本体在仓库根的 [../apps/miniapp/README.md](../apps/miniapp/README.md)，不在 docs/ 下。

## 手册、复盘与专题

| 文件 | 职责 |
|---|---|
| [smart-travel-双端项目运行测试学习手册.md](smart-travel-双端项目运行测试学习手册.md) | 双端工程运行与测试全流程手册 |
| [多端链路带练-机票主链路.md](多端链路带练-机票主链路.md) | 一条机票链路在后端/Flutter Web/小程序三端的测试冲刺 SOP，含角色分工 |
| [双工作区操作手册-电脑端与手机端.md](双工作区操作手册-电脑端与手机端.md) | 电脑端与手机端双工作区操作 |
| [复盘-库存扣减.md](复盘-库存扣减.md) | 库存扣减并发问题复盘 |
| [bug-flutter-web-cjk-render-truncation.md](bug-flutter-web-cjk-render-truncation.md) | Flutter Web 中文渲染截断缺陷分析 |
| [面试素材-VLM假阳性诊断.md](面试素材-VLM假阳性诊断.md) | VLM 视觉断言假阳性诊断的 STAR 叙事 |
| [架构对标-业内规范体检与持久层演进.md](架构对标-业内规范体检与持久层演进.md) | 项目逐条对标业内 OTA 工程规范/中间件的 gap 体检（A 类）+ 持久层→缓存→消息的渐进演进路线（B 类），每步标注新增测试点 |
| [generated/rules.md](generated/rules.md) | 规则清单（生成物，改动请跑 `python -m tools.build_rules_manifest`） |

## 维护约定

1. **契约先行**：先写契约 → 按契约实现 Mock 后端 → 按契约写用例断言。契约未覆盖的口径标 ❓，走需求确认，不直接当缺陷。
2. **frontmatter 必填**：`title / owner / status / last_reviewed / scope` 五项，由 `python tools/docs_lint.py` 校验（R-DOC-001）。
3. **新增文档必须登记到本索引**，索引与磁盘不一致即漂移。docs_lint 目前只校验单篇合规与链接可达，**不校验索引完整性**，登记靠人工。
4. **status 语义**：`active` 正文不得少于 30 行（R-DOC-002 占位拦截）；草稿用 `draft`；废弃用 `deprecated` 并保留原文。
5. **last_reviewed 超过 180 天**会被判过期，owner 需复审或标 deprecated。
