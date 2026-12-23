---
id: EVAL-CA-001
agent: case-author
title: 黄金任务：13 列模板落地接口用例
verify: hooks
owner: qa
expect:
  rules: [R-CASE-001, R-HL-001]
  skills: [test-case-generation]
  exists: [tests]
prompt: |
  为 POST /api/hotel/search 生成 6 条 pytest 接口用例，按 13 列模板输出
  ID/模块/优先级/断言设计，逐条带 @pytest.mark.domain("travel-booking")
  与 @pytest.mark.trace(contract="travel-v0.1", req="TC-xxxx") 元数据后写入
  tests/api/test_hotel.py，先读 docs/api_hotel_contract.md 再落笔，不得臆造字段。
---

# 判据

- 产出用例逐条可解析（R-CASE-001 元数据）
- 定位器零出现、无 time.sleep、Token 无硬编码（R-HL-001）
