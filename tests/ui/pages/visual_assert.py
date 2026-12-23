# -*- coding: utf-8 -*-
"""VLM 视觉断言：截图 → 让大模型只做 OCR 转写 → 代码与语义层文本比对裁决。

支持两种后端（通过 VLM_BACKEND 环境变量切换）：
- ollama：本地部署 Qwen2.5-VL（免费、快速、隐私友好）
- openai：调用 GPT-4o API（准确率更高、需网络）

三条设计约束（均由 TESTUI-2026-0001 复盘得出，改动前请先读）：
1. 模型只当观察器，不当法官。实测同一批图：让模型直接给 passed 的复合规则提问
   准确率 4/6（缺陷图也答 PASS）；让它答 has_tofu 布尔项的准确率 3/6
   （干净图也答 true）；让它只做逐字转写、由代码比对语义层文本，6/6。
2. 期望值来自 Flutter 语义树（flt-semantics 的 aria-label），不来自模型，
   这样断言有确定性 oracle，模型 OCR 抖动不会把缺陷说成正常。
3. 先固化证据，再发起判定。VLM 调用耗时数秒到数十秒，事后重新截图会得到另一帧
   （本项目里字体刚好落地，脏图变净图），导致"判 FAIL 但留档正常"的证据链断裂。

使用方式：
    from tests.ui.pages.visual_assert import VisualAssert
    va = VisualAssert(page)
    va.assert_region(flight_page.get_mu5101_card(), "卡片文字应完整可见")

定位器（locator）仍由 Page Object 管理，本模块只做"截图→送 VLM→裁决"，
不替代 DOM 定位，符合硬约束规则。
"""
import base64
import json
import pathlib
import re
import time

import requests
from playwright.sync_api import Locator, Page

from config.settings import settings
from tests.ui.pages.base_page import wait_canvas_fonts_settled

# 截图保存目录（artifacts 下，供 Allure 附件或失败排查）
_SCREENSHOT_DIR = pathlib.Path("artifacts/vlm-screenshots")

# 像素稳定上限帧数：连续两帧字节一致即认为渲染完成
_FRAME_STABLE_MAX = 30
_NEXT_FRAME_JS = "() => new Promise(r => requestAnimationFrame(() => r(1)))"

# 字体子集可能分批落地，静默窗口只能降低概率不能消除；因此判定为失败时
# 重拍重试，只有最后一帧仍然缺字才真的判红。
_RENDER_ATTEMPTS = 3
_RENDER_RETRY_MS = 5_000
_RETRY_DELAY_JS = "() => new Promise(r => setTimeout(r, %d))" % _RENDER_RETRY_MS

# 转写式提问：只要求复述所见，不要求下结论
_TRANSCRIBE_PROMPT = (
    "逐字转写图片中所有可见文字，保持原有换行与顺序。\n"
    "规则：看不清、显示为空心方块、或被边界裁切掉的部分，必须用 ▯ 占位；"
    "严禁根据常识或上下文补全你并没有看到的字。\n"
    '仅输出 JSON：{"transcription": "..."}'
)

# 模型用来占位的字符，出现即说明像素层有缺字
_PLACEHOLDERS = "▯□▢◻◽❓？"
# 比对时忽略排版差异（空白、换行、常见分隔符）
_IGNORE_CHARS = re.compile(r"[\s·、,，.。:：\-—~/|]+")


class VisualAssertError(AssertionError):
    """视觉断言失败时抛出的专用异常，携带截图路径便于排查。"""

    def __init__(self, message: str, screenshot_path: str):
        self.screenshot_path = screenshot_path
        super().__init__(f"{message}\n[送模型的截图已留存] {screenshot_path}")


class VisualAssert:
    """封装"截图→VLM 转写→代码比对"三步流程。"""

    def __init__(self, page: Page):
        self.page = page
        self.backend = settings.VLM_BACKEND.lower()  # ollama | openai
        self.base_url = settings.VLM_BASE_URL.rstrip("/")
        self.model = settings.VLM_MODEL
        self.api_key = settings.VLM_API_KEY
        _SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    # ── 公共断言接口 ──────────────────────────────────────────

    def assert_region(self, locator: Locator, prompt: str,
                      timeout_ms: int = 10_000,
                      expected: str = None) -> pathlib.Path:
        """对 locator 区域截图，断言像素层渲染出的文字与语义层一致。

        Args:
            locator: Playwright Locator（由 Page Object 提供）
            prompt: 检查意图，仅用于失败信息展示；不参与模型提问，
                    避免调用方把 PASS/FAIL 规则塞给模型重新引入恒真判定
            timeout_ms: locator 等待可见的超时
            expected: 期望文本，默认取该元素的语义层文本（aria-label）
        Returns:
            送模型那份截图的落盘路径
        Raises:
            VisualAssertError: 像素层缺字、出现占位符，或与语义层文本不符
        """
        raw = self._capture(locator, timeout_ms)
        if expected is None:
            expected = self._semantic_text(locator)
        return self._judge(lambda: raw, prompt, expected,
                           recapture=lambda: self._capture(locator, timeout_ms))

    def assert_page(self, prompt: str, expected: str = "") -> pathlib.Path:
        """对整个页面截图做视觉断言（适合验证全局布局）。"""
        return self._judge(
            lambda: self.page.screenshot(type="png", full_page=True),
            prompt, expected)

    # ── 截图与取证 ────────────────────────────────────────────

    def _capture(self, locator: Locator, timeout_ms: int) -> bytes:
        """等语义节点可见 + 字体回退落地 + 连续两帧一致，返回 PNG 字节。

        仅等 locator 可见会拍到 CJK 豆腐块；只等"画面稳定"也不够——
        豆腐块状态本身就是稳定的，必须叠加字体资源判据。
        """
        locator.wait_for(state="visible", timeout=timeout_ms)
        wait_canvas_fonts_settled(self.page)
        prev = locator.screenshot(type="png")
        for _ in range(_FRAME_STABLE_MAX):
            self.page.evaluate(_NEXT_FRAME_JS)
            cur = locator.screenshot(type="png")
            if cur == prev:
                return cur
            prev = cur
        return prev

    def _semantic_text(self, locator: Locator) -> str:
        """取语义层文本作为期望值（Flutter 把整块文本放在 aria-label 上）。"""
        target = locator.first if locator.count() > 1 else locator
        label = target.get_attribute("aria-label") or ""
        return label if label.strip() else target.inner_text()

    def _persist(self, raw: bytes) -> pathlib.Path:
        path = _SCREENSHOT_DIR / "judged_{}_{}.png".format(
            time.strftime("%H%M%S"), self.model.replace(":", "_"))
        path.write_bytes(raw)
        return path

    # ── 判定 ─────────────────────────────────────────────────

    def _judge(self, capture, prompt: str, expected: str,
               recapture=None) -> pathlib.Path:
        """先转写比对，缺字时重拍重试；落盘的一定是最后一次送模型的字节。

        Args:
            capture: 返回 PNG 字节的可调用对象（首次取证）
            recapture: 重试时的重新截图回调，None 表示不重试
        """
        attempts = _RENDER_ATTEMPTS if recapture else 1
        for attempt in range(attempts):
            raw = capture() if attempt == 0 else recapture()
            transcription = self._transcribe(base64.b64encode(raw).decode())
            passed, reason = self._verdict(transcription, expected)
            if passed or attempt == attempts - 1:
                path = self._persist(raw)
                if not passed:
                    raise VisualAssertError(
                        f"视觉断言失败: {prompt}\n"
                        f"语义层期望: {expected[:120]}\n"
                        f"像素层转写: {reason}", str(path))
                return path
            self.page.wait_for_function(_RETRY_DELAY_JS,
                                        timeout=_RENDER_RETRY_MS + 5_000)
        return None  # 不可达

    @staticmethod
    def _verdict(transcription: str, expected: str) -> tuple:
        """比对像素层转写与语义层文本。拿不到可靠转写即判失败。"""
        if not transcription:
            return False, "VLM 未返回可解析的转写结果"

        tofu = sorted({ch for ch in transcription if ch in _PLACEHOLDERS})
        if tofu:
            return False, f"像素层出现占位符 {tofu}（字体缺失或字符被裁切）；转写: {transcription[:160]}"

        if not expected.strip():
            # 没有期望值时只能依赖占位符判据，明确告知调用方覆盖变弱
            return True, f"无语义层期望值，仅校验占位符；转写: {transcription[:160]}"

        want = set(_IGNORE_CHARS.sub("", expected))
        got = set(_IGNORE_CHARS.sub("", transcription))
        missing = sorted(want - got)
        if missing:
            return False, f"像素层缺失字符 {''.join(missing)}；转写: {transcription[:160]}"
        return True, f"像素层与语义层一致（{len(want)} 个字符全部命中）"

    # ── VLM 调用 ─────────────────────────────────────────────

    def _transcribe(self, image_b64: str) -> str:
        if self.backend == "ollama":
            raw = self._call_ollama(image_b64)
        elif self.backend == "openai":
            raw = self._call_openai(image_b64)
        else:
            raise ValueError(
                f"不支持的 VLM_BACKEND: '{self.backend}'，"
                "可选: ollama / openai"
            )
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return (raw or "").strip()
        return str(data.get("transcription", "")).strip() if isinstance(data, dict) else ""

    def _call_ollama(self, image_b64: str) -> str:
        """Ollama /api/generate（Qwen2.5-VL 支持 images 字段）。"""
        url = f"{self.base_url}/api/generate"
        payload = {
            "model": self.model,
            "prompt": _TRANSCRIBE_PROMPT,
            "images": [image_b64],
            "stream": False,
            "format": "json",
        }
        resp = requests.post(url, json=payload, timeout=180)
        resp.raise_for_status()
        return resp.json().get("response", "")

    def _call_openai(self, image_b64: str) -> str:
        """OpenAI /v1/chat/completions（GPT-4o vision）。"""
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": _TRANSCRIBE_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_b64}"
                            },
                        },
                    ],
                }
            ],
            "max_tokens": 300,
            "temperature": 0,
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=180)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
