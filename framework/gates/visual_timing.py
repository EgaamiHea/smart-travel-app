"""视觉断言时序门禁：tests/ 禁止裸 screenshot，必须走 VisualAssert。规则：R-VISUAL-001

背景（TESTUI-2026-0001）：Flutter Web CanvasKit 的 CJK 字体由 canvaskit.wasm 内部
向 fonts.gstatic.com 异步拉取，不注册 CSS Font Loading API——document.fonts.ready
恒立即 resolve（size=0），探测不到字体回退。裸 page.screenshot()/locator.screenshot()
会拍到豆腐块，造成 VLM 假阳性。像素就绪判据（gstatic 资源条目稳定 + 连续两帧字节一致）
已收敛进 pages/visual_assert.py 的 VisualAssert，用例必须经它截图，不得绕过。

判定逻辑只在此实现一次，CI / Makefile 调用本模块：
    python -m framework.gates.visual_timing --tests-dir tests

- 命中 tests/**/test_*.py 里任何 `.screenshot(` 调用 → 阻断
- 提示改用 VisualAssert.assert_region / assert_page
"""

from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path
from typing import List, Tuple


def _call_attr(node: ast.AST) -> bool:
    """是否为 `xxx.screenshot(...)` 形式的调用（属性名 == screenshot）。"""
    return (isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "screenshot")


def find_raw_screenshots(tests_dir: Path) -> List[str]:
    """返回 tests_dir 下所有裸调 screenshot 的位置：`文件::函数=行号`。

    只扫 test_*.py；VisualAssert 自身在 pages/ 下，不在扫描范围。
    """
    hits: List[str] = []
    for file in sorted(tests_dir.rglob("test_*.py")):
        tree = ast.parse(file.read_text(encoding="utf-8"))
        # 定位每个 screenshot 调用所属的最内层 test_ 函数名（便于报错定位）
        for func in [n for n in ast.walk(tree)
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
            for node in ast.walk(func):
                if _call_attr(node):
                    hits.append(f"{file.name}::{func.name}=L{node.lineno}")
    return hits


def evaluate(tests_dir: Path) -> Tuple[bool, List[str]]:
    """返回 (是否通过, 阻断原因列表)。"""
    hits = find_raw_screenshots(tests_dir)
    if hits:
        return False, [
            "tests/ 存在裸 screenshot 调用，绕过 VisualAssert 的 CanvasKit 像素就绪"
            "判据（R-VISUAL-001 / TESTUI-2026-0001），会重现字体豆腐块假阳性：",
            "  " + ", ".join(hits),
            "  改用 pages/visual_assert.py 的 VisualAssert.assert_region/assert_page。",
        ]
    return True, []


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="visual-timing-gate",
        description="视觉断言时序门禁：禁止用例裸 screenshot")
    parser.add_argument("--tests-dir", default="tests")
    args = parser.parse_args(argv)

    ok, problems = evaluate(Path(args.tests_dir))
    if ok:
        print("[visual-timing-gate] PASS")
        return 0
    for p in problems:
        print(f"[visual-timing-gate] BLOCK: {p}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
