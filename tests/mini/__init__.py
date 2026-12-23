# -*- coding: utf-8 -*-
"""小程序端 minium E2E 用例包。

依赖微信开发者工具 + 已开启的自动化端口。CI 的 Linux 环境无此依赖，
conftest 会在连接失败时 pytest.skip，绝不 fail（环境问题不得伪装成用例失败）。
"""
