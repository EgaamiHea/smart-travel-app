"""e2e：真实 git 仓库触发 pre-commit，验证退出码与 stderr（骨架四层要求之 e2e 层）。

临时仓库目录名带 smart-travel-app 标记，保证路径归一后命中 tests/ 锚定正则。
git 身份用 -c 参数注入，不写任何 git config。
"""

import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
HOOK = REPO_ROOT / ".githooks" / "pre-commit"

GOOD_CASE = '''import pytest

@pytest.mark.domain("travel")
@pytest.mark.tier("smoke")
@pytest.mark.trace(req="TC-9999")
def test_e2e_ok():
    assert True
'''

BAD_CASE = "def test_e2e_no_trace():\n    assert True\n"


def _git(repo, *args):
    return subprocess.run(
        ["git", "-c", "user.name=e2e", "-c", "user.email=e2e@example.com",
         "-c", "core.hooksPath=" + str(HOOK.parent), *args],
        cwd=repo, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
    )


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "smart-travel-app"
    r.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=r, check=True, capture_output=True)
    (r / "tests").mkdir()
    return r


def test_违规用例提交被阻断(repo):
    (repo / "tests" / "test_bad.py").write_text(BAD_CASE, encoding="utf-8")
    _git(repo, "add", "tests/test_bad.py")
    proc = _git(repo, "commit", "-m", "bad case")
    assert proc.returncode != 0, "缺 trace 的用例必须被 pre-commit 阻断"
    assert "R-CASE-001" in proc.stderr
    assert "qa-hooks" in proc.stderr


def test_合规用例提交放行(repo):
    (repo / "tests" / "test_ok.py").write_text(GOOD_CASE, encoding="utf-8")
    _git(repo, "add", "tests/test_ok.py")
    proc = _git(repo, "commit", "-m", "good case")
    assert proc.returncode == 0, f"合规用例必须放行: {proc.stderr}"


def test_硬等待提交被阻断(repo):
    content = GOOD_CASE.replace("import pytest", "import pytest\nimport time").replace(
        "    assert True", "    time.sleep(1)")
    (repo / "tests" / "test_sleep.py").write_text(content, encoding="utf-8")
    _git(repo, "add", "tests/test_sleep.py")
    proc = _git(repo, "commit", "-m", "sleep case")
    assert proc.returncode != 0
    assert "R-HL-002" in proc.stderr