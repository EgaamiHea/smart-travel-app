#!/usr/bin/env python3
"""测试替身：模拟 Agent 一轮的真实副作用（离线、确定性）。

用于验证 Ralph 主循环、状态落盘、续跑与止损逻辑不依赖 LLM。
产物写 RALPH_RUN_DIR 沙箱（loop 注入），不碰真实仓库。

环境变量注入异常场景：
  RALPH_FAKE_FAIL=1        本轮失败（退出码 1）
  RALPH_FAKE_DUPE=1        只重复不推进 → 触发 no_new_cover 止损
  RALPH_FAKE_HANG=1        卡死 → 触发 round_timeout
  RALPH_FAKE_BAD=1         产出违规探针（time.sleep + 缺 trace）→ 校验拒绝 + 隔离
  RALPH_FAKE_ROUND_DELAY_S 单轮工作时长（制造 kill→resume 窗口；进程编排，非用例等待）
"""

import json
import os
import sys
import time
from pathlib import Path

prompt = sys.argv[1] if len(sys.argv) > 1 else ""
run_dir = Path(os.environ.get("RALPH_RUN_DIR", "."))
artifacts = run_dir / "artifacts"
artifacts.mkdir(parents=True, exist_ok=True)
covered = artifacts / "covered.txt"

existing = []
if covered.exists():
    existing = [l.strip() for l in covered.read_text(encoding="utf-8").splitlines() if l.strip()]

if os.environ.get("RALPH_FAKE_FAIL") == "1":
    print("fake agent failed on purpose", file=sys.stderr)
    sys.exit(1)

delay = float(os.environ.get("RALPH_FAKE_ROUND_DELAY_S", "0") or 0)
if delay > 0:
    time.sleep(delay)  # 模拟单轮工作时长（测试基础设施的进程编排）

if os.environ.get("RALPH_FAKE_HANG") == "1":
    time.sleep(60)  # 模拟卡死，由 loop 的 round_timeout_s 收口

# 协议自检：Ralph 的 prompt 必须带上目标、验收与产出约定
for token in ("## 目标", "## 验收标准", "artifacts/covered.txt", "只允许修改"):
    if token not in prompt:
        print(f"prompt 缺少约定: {token}", file=sys.stderr)
        sys.exit(3)

inbox = artifacts / "inbox"
inbox.mkdir(exist_ok=True)
if os.environ.get("RALPH_FAKE_BAD") == "1":
    # 违规探针：缺 domain/tier/trace + time.sleep，必须被沙箱校验拒绝
    (inbox / "test_fake_probe.py").write_text(
        "import time\n\n\ndef test_bad_probe():\n    time.sleep(1)\n    assert True\n",
        encoding="utf-8")
else:
    (inbox / "test_fake_probe.py").write_text(
        '"""fake 探针。"""\n\nimport pytest\n\n'
        'pytestmark = [pytest.mark.domain("order-fulfilment"), pytest.mark.tier("core")]\n\n\n'
        '@pytest.mark.trace(req="REQ-FAKE")\n'
        'def test_fake_probe():\n    assert True\n',
        encoding="utf-8")

if os.environ.get("RALPH_FAKE_DUPE") != "1":
    with covered.open("a", encoding="utf-8") as fh:
        fh.write(f"POINT-{len(existing) + 1:03d}\n")

print(json.dumps({"done": ["A1"] if len(existing) >= 2 else [], "blocker": ""}, ensure_ascii=False))