# -*- coding: utf-8 -*-
"""Settings 单例：统一从环境变量/.env 读取，禁止硬编码。"""
import os

from dotenv import load_dotenv

load_dotenv()


class Settings(object):
    BASE_URL = os.environ.get("BASE_URL", "")
    API_TOKEN = os.environ.get("API_TOKEN", "")
    # UI 被测对象地址（flutter build web 静态产物）
    UI_BASE_URL = os.environ.get("UI_BASE_URL", "")

    # ── VLM 视觉断言配置 ──────────────────────────────────
    # 后端类型：ollama | openai（留空则 visual 用例自动 skip）
    VLM_BACKEND = os.environ.get("VLM_BACKEND", "")
    # Ollama: http://127.0.0.1:11434; OpenAI: https://api.openai.com/v1
    VLM_BASE_URL = os.environ.get("VLM_BASE_URL", "http://127.0.0.1:11434")
    # 模型名：ollama 填 qwen2.5vl:3b（纯 CPU 机器）或 :7b；openai 填 gpt-4o
    VLM_MODEL = os.environ.get("VLM_MODEL", "qwen2.5vl:3b")
    # API Key（OpenAI 必填，Ollama 可留空）
    VLM_API_KEY = os.environ.get("VLM_API_KEY", "")

    # ── 小程序端（minium）配置 ────────────────────────────
    # 小程序源码绝对路径（含 project.config.json），留空则 mini 用例 skip
    WEAPP_PROJECT_PATH = os.environ.get("WEAPP_PROJECT_PATH", "")
    # 微信开发者工具 CLI 路径（macOS: .../Contents/MacOS/cli）
    WEAPP_CLI_PATH = os.environ.get("WEAPP_CLI_PATH", "")
    # 自动化端口（独立于「服务端口」，固定 9420）
    WEAPP_AUTO_PORT = os.environ.get("WEAPP_AUTO_PORT", "9420")
    # 运行平台：ide / android / ios
    WEAPP_PLATFORM = os.environ.get("WEAPP_PLATFORM", "ide")
    # 自动化登录账号（测试号标识，不填真实个人微信号）
    WEAPP_ACCOUNT = os.environ.get("WEAPP_ACCOUNT", "")
    # 元素等待上限（毫秒）
    WEAPP_TIMEOUT_MS = int(os.environ.get("WEAPP_TIMEOUT_MS", "30000"))

    @property
    def ready(self):
        """环境配置齐全才允许接口用例执行，否则夹具层 skip。"""
        return bool(self.BASE_URL and self.API_TOKEN)

    @property
    def ui_ready(self):
        """UI 被测对象地址配置齐全才允许 UI 用例执行。"""
        return bool(self.UI_BASE_URL)

    @property
    def visual_ready(self):
        """VLM 后端配置齐全才允许视觉断言用例执行。"""
        return bool(self.VLM_BACKEND and self.VLM_BASE_URL and self.VLM_MODEL)

    @property
    def mini_ready(self):
        """小程序端配置齐全才允许 mini 用例执行，否则夹具层 skip。"""
        return bool(self.WEAPP_PROJECT_PATH and self.WEAPP_CLI_PATH)


settings = Settings()
