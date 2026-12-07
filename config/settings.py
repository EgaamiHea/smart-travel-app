# -*- coding: utf-8 -*-
"""Settings 单例：统一从环境变量/.env 读取，禁止硬编码。"""
import os

from dotenv import load_dotenv

load_dotenv()


class Settings(object):
    BASE_URL = os.environ.get("BASE_URL", "")
    API_TOKEN = os.environ.get("API_TOKEN", "")

    @property
    def ready(self):
        """环境配置齐全才允许接口用例执行，否则夹具层 skip。"""
        return bool(self.BASE_URL and self.API_TOKEN)


settings = Settings()
