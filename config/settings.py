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

    @property
    def ready(self):
        """环境配置齐全才允许接口用例执行，否则夹具层 skip。"""
        return bool(self.BASE_URL and self.API_TOKEN)

    @property
    def ui_ready(self):
        """UI 被测对象地址配置齐全才允许 UI 用例执行。"""
        return bool(self.UI_BASE_URL)


settings = Settings()
