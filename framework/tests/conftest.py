"""framework 自测装配：启用 pytester（tier 过滤需要在子运行中验证）。"""

import os
from pathlib import Path

import pytest

pytest_plugins = ["pytester"]

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def _subprocess_pythonpath(monkeypatch):
    """runpytest_subprocess 不继承父进程 sys.path，显式注入仓库根。"""
    existing = os.environ.get("PYTHONPATH", "")
    monkeypatch.setenv("PYTHONPATH",
                       str(REPO_ROOT) + (os.pathsep + existing if existing else ""))