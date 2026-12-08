---
name: domain-router
layer: entry
description: 业务域测试的唯一入口。任何"写用例/查失败/补覆盖/分析需求"的任务都必须先经过本技能判定归属域，再分派到域入口技能。
keywords: [测试, 用例, 需求, 回归, 失败, 覆盖]
sub_skills: [coding-standard, test-case-generation]
rules: [rules/index.md, rules/common/case-quality.md]
budget: {max_context_tokens: 8000, max_files: 5}
---

# 域路由（唯一入口，禁止跳过）

## 路由表状态

`sub_skills` 只登记**已落地**的技能。当前已落地业务域：无（travel 旅行域待建）。
判定命中未落地的域时，不得凭空生成该域用例，必须显式输出
"该域尚无技能，本次按 `common/*` 规范执行并标注风险"。
（`tools/lint_skills.py` 校验 sub_skills 指向的目录必须存在。）

## 路由算法（按顺序执行，命中即停）

1. **有单号先查知识库**：输入含 `TC-*/故障号` → 读 `knowledge/index.json`；
   命中条目的 `domain` 字段即为归属域，不再猜。
2. **接口前缀匹配**：`/api/flight/*`、`/api/hotel/*`、`/api/ticket/*`、`/api/auth/*` → `travel`（待建）。
3. **关键词匹配**：机票/酒店/门票/行程/预订/登录态 → `travel`（待建）。
4. **任务类型是横切关注点**（编码规范、13 列用例模板）→ 加载对应 cross-cutting 技能
   （coding-standard / test-case-generation），与业务域技能**叠加**生效；
   冲突时取更严格的一条（skill-routing 规则：13 列模板 + PO 分层硬约束优先）。
5. **无法判定 → 必须反问**，不允许猜域。猜错域 = 生成一批无用例，代价远高于一次提问。

## 输出协议（先清单，后代码）

```
【归属判定】domain=travel  依据=接口前缀 /api/flight + 关键词"机票"  置信=高
【相似故障】Top3：<id> <title> 已覆盖? 是/否（无命中时显式写"无历史故障参考"）
【存量用例】tests/ 现有用例命中 N 条 → 建议增强/新建（附用例文件名）
【测试点清单】| # | 测试点 | 判定依据 | tier | 来源 |
———以上确认后才开始写代码———
```

## 域内分派

travel 域技能未落地，无 L1/L2 路由表。
命中 travel 时按输出协议声明"该域尚无技能"，
本次按 `common/*` + coding-standard / test-case-generation 横切规范执行并标注风险。

## 预算纪律

- 本技能只做路由与清单，不展开域细节；域细节懒加载对应 L1/L2。
- references/ 与 docs/ 按需读取，禁止一次全量读入（budget.max_files=5）。