---
title: Flutter Web CanvasKit CJK 渲染时序缺陷复盘（两轮）
owner: travel-qa
status: active
last_reviewed: 2026-12-16
scope: 视觉/截图类断言的就绪判据、prompt 设计与取证链完整性
related_rules: [R-HL-002]
---

# [Triage] VLM 视觉断言假阳性诊断：Flutter Web 双通道渲染时序

**编号**：TESTUI-2026-0001
**发现方式**：TC-1505 VLM 视觉断言（`tests/ui/test_ui_flight.py::test_flight_card_no_text_truncation`）
**最终定性**：**测试框架缺陷**——一层是渲染时序，一层是取证时序（非产品 bug）
**严重程度**：P1（影响所有 VLM/截图类断言的可信度）
**闭环状态**：第二轮已修复并验证（`pages/base_page.py:wait_canvas_fonts_settled()` + `pages/visual_assert.py` 转写比对与同字节取证）

> ⚠️ 本文第一版（2026-12-16 上午）的结论有错误，当天中午换模型复跑时被证伪。
> 原文保留在「第二轮复盘」之前并标注作废，便于追溯是**哪一步推错**的。

---

## 一、现象（What）

TC-1505 首次运行时 VLM 返回 `{"passed": false, "reason": "卡片中部分文字被截断或重叠"}`，保存的截图 `artifacts/vlm-screenshots/fail_4428072656.png` 显示：

```
MU5101 ▯▯T2 ▯ 首都T2
08:00-10:20 东方航空 空▯A320
```

对照 `apps/backend/store.py:14-18` 造数：
```
"dep_airport": "虹桥T2", "arr_airport": "首都T2", "aircraft": "空客A320"
```

**疑似缺陷**：CJK 字符"虹桥""客"渲染为豆腐块，"→"箭头符号丢失。

---

## 二、Triage：三步排除法

### 步骤 1：核对数据源
`grep -A5 "MU5101" apps/backend/store.py` → 后端返回的 JSON 字符串完全正确。

### 步骤 2：核对 DOM 语义层
Playwright 打开页面后：
```python
page.get_by_role("group", name=re.compile("MU5101")).inner_text()
# → "MU5101 虹桥T2→首都T2\n08:00-10:20 东方航空 空客A320"
```
DOM 层文本完整，aria-label 正常。

### 步骤 3：真实浏览器复现
`open http://127.0.0.1:8080` 手动访问，肉眼看到**完全正常的中文**，无豆腐块。

**当时的结论**：产品代码没问题，VLM 判定也没问题（它确实看到了方块），问题在**测试环境本身**。
→ 这部分结论**至今成立**，后续仅推翻了「已修复」与「另 3 张图是模型误报」。

---

## 三、根因：Flutter Web 双通道渲染架构

Flutter Web（CanvasKit 模式）有两条**异步且不同步**的输出通道：

```
Dart 代码 → Flutter Engine (Skia WASM)
              ├─ 通道 A：<canvas> 像素绘制（用户看到的）
              │           ↑ 依赖字体文件异步下载 + Skia 光栅化
              │
              └─ 通道 B：<flt-semantics> DOM 节点（辅助功能/自动化用）
                          ↑ 引擎启动即同步挂载
```

**关键时序**（第一轮估计值）：
```
t=0ms     引擎启动
t=500ms   语义树挂载完成 → Playwright expect.visible 通过 ✓
t=800ms   Playwright 截图 → Canvas 字体未加载完 → 拍到豆腐块 ✗
t=1500ms  CanvasKit 从 CDN 加载完 Noto Sans SC 分片
t=1600ms  Canvas 重绘 → 用户/Chrome 看到正常中文
```

第二轮实测的时间轴比这更长（见第八节），但结论方向不变。

**Headless Chromium 更容易触发**：无 GPU 加速、字体缓存路径不同、网络请求可能被限流。

---

## 四、第一轮修复方案（**已证伪**）

### 一层：时序修复（无效）

在 `pages/base_page.py:goto()` 里增加：

```python
# 作废：实测 document.fonts.size 恒为 0，这个 Promise 立即 resolve，等于没等
self.page.evaluate("() => document.fonts.ready")
```

`document.fonts.ready` 是浏览器原生 Promise，`evaluate()` 会等它 resolve，属于机制等待而非
`time.sleep`——**等待方式合规，但等待对象错了**。CanvasKit 的字体回退不走 CSS Font Loading API。

证伪过程见第八节。该行已于第二轮删除。

### 二层：prompt 精度修复（无效，方向反了）

修完时序后 VLM 仍报 FAIL，而新留档图 `fail_4438590272.png` 里文字**已正常**，当时判定为
"小参数模型对开放式 prompt 的误判"，于是把 prompt 改成枚举式 PASS/FAIL 规则：

```
PASS：文字都能辨认（字小、间距紧、宽度大都不算 FAIL）
FAIL：仅当 1) 字符被裁切看不清 2) 乱码/tofu 3) 两段文字重叠
```

改完 TC-1505 PASSED（23.53s），表面闭环。

**两层错误**：
1. `fail_4438590272.png` 是**判定完成后重新截图**得到的，不是模型看到的那一帧（第七节）；
2. 枚举式规则让模型自己给 `passed`，在小模型上退化成**恒真断言**——它不是把误判修好了，
   而是把检测能力修没了（第九节 6 样本实测 4/6，两例漏判均为"缺陷图判绿"）。

---

## 五、触发第二轮复盘的疑点

本机从 `qwen2.5vl:7b` 切到 `qwen2.5vl:3b` 后重跑 TC-1505：

| 证据 | 值 |
|---|---|
| allure 本次结果 | `status=passed`，22149ms |
| allure 7b 时代结果 | `status=failed`，120576ms |
| `artifacts/vlm-screenshots/` 产物 | **零新增** |

零新增的原因很直白：旧 `assert_region` 只在 `if not verdict:` 分支调 `_save_screenshot`，
模型判 PASS 就什么都不留。**假绿连证据都不产生**，负对照只能靠手动补图。

---

## 六、第二轮取证：同一帧到底长什么样

用真实 `VisualAssert` 走完整路径，把 `_screenshot_base64` 返回的字节原样落盘：

```python
img_b64 = va._screenshot_base64(fp.get_mu5101_card().first, 10_000)
raw = base64.b64decode(img_b64)
(OUT / f"judged_{ts}.png").write_bytes(raw)      # 送模型那份
verdict, reason = va._query_vlm(img_b64, PROMPT)
fp.get_mu5101_card().first.screenshot(...)       # 复现框架的取证方式
```

结果：

| 产物 | 字节 | md5 | 人眼所见 | 3b 判定 |
|---|---|---|---|---|
| `judged_111006.png` | 8662 | `bd68a3b0` | 满屏豆腐块 | `passed=True` ← 漏判 |
| `reshot_111006.png` | 10815 | `75f043f2` | 中文正常 | — |
| 历史 `fail_4366700160.png` | 10815 | `75f043f2` | 中文正常 | — |

`reshot` 与历史 fail 图**逐字节相同** → 历史那批"干净却叫 fail"的截图全部来自判定后重截。
证据链断裂坐实，第一轮的"模型误报"结论作废；7b 当时判 FAIL 是**正确**的。

---

## 七、证据链修复

`pages/visual_assert.py` 改为**先固化证据，再发起判定**：

- 判定入口即拿到 PNG 字节，落盘发生在模型调用之前/同帧，不再事后重截
- 命名 `judged_{HHMMSS}_{model}.png`，**PASS 也留档**（正负对照都有产物）
- 重拍重试时，落盘的仍是**最后一次真正送模型**的那份

验收判据：同一次运行里留档图 md5 == 送模型字节 md5。

---

## 八、像素层就绪判据：为什么必须看资源条目

实测被证伪的候选判据（都拍得到 8662B 的豆腐块）：

| 候选 | 结果 |
|---|---|
| `document.fonts.ready` | `document.fonts.size === 0`，立即 resolve |
| `wait_for_load_state("networkidle")` | 仍豆腐块 |
| 视口抖动强制重绘 | 重绘前后两张都是 8662B |

`document.fonts.check()` 未单独实测，但与 `fonts.ready` 同属 CSS Font Loading API，
`size === 0` 已说明这些字体根本不在该 API 的视野内。

有效信号：`performance.getEntriesByType('resource')` 里 `fonts.gstatic.com/s/` 的条目。
秒级时间线（卡片可见后）：

```
t≈0s    canvaskit.wasm / roboto          → 豆腐块
t≈1.3s  notosanssc 子集 ×3 落地           → 画面变化
t≈3.3s  notosanskr 落地                   → 中文完整
t≈6~20s 画面稳定（正确渲染，10815B）
```

因此 `wait_canvas_fonts_settled()` 的判据是「远程字体条目连续 **5s** 无新增」，上限 25s。
5s 来自批次间最大空档 3.3s 加余量；首版用 1s 正好落在两批之间，拍到缺"虹桥/→"的中间态，
用例红一次——这反过来验证了窗口取值必须覆盖批次间隔。

两道兜底：
- **连续两帧字节一致**（≤30 帧）才认为像素稳定；但注意 tofu 态本身也是稳定的，
  所以单靠帧一致不够，必须与字体资源判据叠加
- **判红后重拍**，最多 3 帧、间隔 5s，只有最后一帧仍缺字才真的 FAIL

超时不抛异常：离线 CI 或内置 CJK 字体的构建根本不发这些请求，此时拿当前帧即可，
把环境问题伪装成用例失败更糟。

---

## 九、判定链路重写：模型只当观察器

同一个 6 样本矩阵（3 张历史 fail 图 + `fail_4428072656.png` + 豆腐块图 + 干净图，
ground truth 由人眼核验）下对比三代方案，模型固定 `qwen2.5vl:3b`：

| 方案 | 准确率 | 失败形态 |
|---|---|---|
| 复合规则 + 模型直接给 `passed` | 4/6 | 缺陷图也答 PASS（恒真） |
| 布尔项 `has_tofu` + 代码判定 | 3/6 | 干净图也答 `true`，自相矛盾——转写明明全对 |
| **逐字转写 + 语义层比对** | **6/6** | 失败信息可直接读：`像素层缺失字符 →桥虹` |

最终实现：

```python
# 提问：逐字转写，看不清/方块/被裁的部分必须用 ▯ 占位，禁止按常识补全
# 期望：locator 的 aria-label（Flutter 语义树里那份权威文本），不来自模型
# 裁决（代码侧）：转写含占位符 → 红；语义层字符在转写中缺失 → 红
```

关键洞察：3b 的**视觉感知没有问题**（6/6 原子问答全对，无迎合偏置），
坏在**复合规则裁决**这一步。把裁决搬到代码层，小模型即可用于生产断言。

---

## 十、验收

```bash
# 视觉用例（含 6 样本矩阵脚本）
.venv/bin/python -m pytest tests/ui/test_ui_flight.py::test_flight_card_no_text_truncation -m visual --tier full
md5 -r artifacts/vlm-screenshots/judged_*.png    # 期望：全部 75f043f2（= 已核验的正确渲染）

# 全量 + 门禁
.venv/bin/python -m pytest tests/ --junitxml=artifacts/logs/junit.xml
.venv/bin/python -m framework.gates.quality --junit artifacts/logs/junit.xml
```

实测结果：

```
TC-1505 单独连跑 3 次        → 3/3 passed（22.7s / 40.4s / 42.7s）
pytest tests/（含 visual）    → 48 passed in 171.74s
非视觉回归                    → 47 passed in 117.80s
framework.gates.quality       → PASS
6 样本人眼标注矩阵            → 6/6
留档图 md5                    → 全部 75f043f2（同一次运行内留档 == 送模型）
```

---

## 十一、为什么测试没拦住（detection_gap）

- **用例层缺口**：TC-1501~1504 全部基于 `expect(...).to_be_visible()` 断言语义树，未覆盖 Canvas 像素层。
- **断言层缺口**：`to_be_visible()` 只判 DOM 元素有尺寸且非 `display:none`；而 VLM 复合规则 prompt 恒真，等于没有断言。
- **数据层缺口**：`goto()` 只等了 `flt-semantics` 挂载；补上的 `document.fonts.ready` 对 CanvasKit 是空等。
- **取证层缺口**（本轮新增）：失败留档重截，把排查方向引向"模型误报"，多花一整轮复盘。

---

## 十二、反哺三件套

| 类型 | 落地物 | 状态 |
|------|--------|------|
| **规则** | 视觉/截图断言前必须等像素层就绪；禁止把 PASS/FAIL 规则交给模型裁决 | 待补——`.qoder/rules/` 属 R-ENG-007 保护路径，需单独评审 |
| **用例** | `tests/ui/test_ui_flight.py::test_flight_card_no_text_truncation` (TC-1505) | 已加，判定改由代码裁决 |
| **框架** | `pages/base_page.py:wait_canvas_fonts_settled()`；`pages/visual_assert.py` 转写比对 + 同字节取证 | 已合 |
| **门禁** | `framework/gates/visual_timing.py`：扫描视觉断言前是否有像素层就绪等待 | 待补 |

---

## 十三、可复用的经验教训

1. **VLM 报 FAIL ≠ 产品有 bug，VLM 报 PASS ≠ 用例有效**。任何"改 prompt 后变绿"都要问一句：
   是修好了判定，还是删掉了检出能力。
2. **DOM 语义树挂载 ≠ Canvas 像素渲染完成**，且 `document.fonts.ready` 对 CanvasKit 字体回退无效——
   跨框架的"标准等待 API"必须先验证它是否真的观测得到目标行为。
3. **失败留档必须是判定输入本身**。事后重截的截图不是证据，是误导；PASS 分支同样要留档，
   否则假绿连可追溯的物证都没有。
4. **换模型/换环境后重跑不等于重跑成功**——产物目录没变化，本身就是"路径没走到"的信号。
5. **等待窗口取值要有实测依据**。字体子集分批落地（最大空档 3.3s），1s 静默窗口会把中间态当就绪态。
6. **Headless 是字体加载慢的重灾区**，CI 上跑视觉断言前建议加会话级预热 fixture。
7. **本地模型耗时取决于驻留**：`OLLAMA_KEEP_ALIVE` 默认 5 分钟，全量套件后半程模型已卸载，
   TC-1505 从 ~23s 涨到 105s（冷启动 + 重拍叠加）。

---

## 关联文件

- 就绪判据：`pages/base_page.py:wait_canvas_fonts_settled()`
- 判定与取证：`pages/visual_assert.py`
- 用例：`tests/ui/test_ui_flight.py::test_flight_card_no_text_truncation`
- 缺陷证据（真豆腐块）：`artifacts/vlm-screenshots/fail_4428072656.png`
- 取证断裂证据（重截干净图）：`artifacts/vlm-screenshots/fail_4366700160.png`
- 修复后留档：`artifacts/vlm-screenshots/judged_*_qwen2.5vl_3b.png`
- 知识条目：`knowledge/incidents/2026/TESTUI-2026-0001.md`
- 面试素材：`docs/面试素材-VLM假阳性诊断.md`（"1 行代码修复"等表述已过期，待同步更正）
