"""AST 工具：从测试文件里提取用例项与其 pytest 标记。"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Set, Tuple


@dataclass
class TestItem:
    """一个可执行用例（模块级 test_* 函数，或 Test* 类里的 test_* 方法）。"""

    name: str
    lineno: int
    #: 用例自身 + 所属类上的标记名
    marks: Set[str] = field(default_factory=set)
    #: mark 名 → kwargs（用于校验 trace 是否带来源）
    mark_kwargs: Dict[str, Dict[str, str]] = field(default_factory=dict)


def collect_test_items(tree: ast.AST) -> Iterator[TestItem]:
    """识别模块级 test_* 函数与 Test* 类里的方法，并合并三层标记。

    优先级：函数 > 类 > 模块级 pytestmark（与 pytest 语义一致）。
    注意不能 ast.walk：否则类内方法会被当成"另一个无标记用例"重复检出。
    """
    base_marks, base_kwargs = module_marks(tree)
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.ClassDef):
            if not node.name.startswith("Test"):
                continue
            class_marks, class_kwargs = _marks_of(node.decorator_list)
            for sub in node.body:
                if _is_test_fn(sub):
                    fn_marks, fn_kwargs = _marks_of(sub.decorator_list)
                    yield TestItem(
                        f"{node.name}.{sub.name}", sub.lineno,
                        base_marks | class_marks | fn_marks,
                        _merge_kwargs(base_kwargs, class_kwargs, fn_kwargs))
        elif _is_test_fn(node):
            fn_marks, fn_kwargs = _marks_of(node.decorator_list)
            yield TestItem(node.name, node.lineno, base_marks | fn_marks,
                           _merge_kwargs(base_kwargs, fn_kwargs))


def module_marks(tree: ast.AST) -> Tuple[Set[str], Dict[str, Dict[str, str]]]:
    """解析模块级 `pytestmark = ...`（单个或多个 mark 的列表/元组）。

    不支持它 = 误报：pytest 官方推荐的域级统一标记会被判成"缺 domain"。
    """
    exprs: List[ast.expr] = []
    for node in ast.iter_child_nodes(tree):
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if not any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in targets):
            continue
        value = node.value
        if isinstance(value, (ast.List, ast.Tuple)):
            exprs.extend(value.elts)
        elif value is not None:
            exprs.append(value)
    return _marks_of(exprs)


def _merge_kwargs(*layers: Dict[str, Dict[str, str]]) -> Dict[str, Dict[str, str]]:
    out: Dict[str, Dict[str, str]] = {}
    for layer in layers:
        for key, vals in layer.items():
            out[key] = {**out.get(key, {}), **vals}
    return out


def _is_test_fn(node: ast.AST) -> bool:
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_")


def _marks_of(decorators: List[ast.expr]) -> Tuple[Set[str], Dict[str, Dict[str, str]]]:
    """识别 @pytest.mark.<name> 与 @pytest.mark.<name>(...) / @mark.<name>。"""
    marks: Set[str] = set()
    kwargs: Dict[str, Dict[str, str]] = {}
    for dec in decorators:
        target = dec
        call_args: Optional[ast.Call] = None
        if isinstance(dec, ast.Call):
            target, call_args = dec.func, dec
        name = _mark_name(target)
        if not name:
            continue
        marks.add(name)
        if call_args is not None:
            entry = {kw.arg: _literal(kw.value) for kw in call_args.keywords if kw.arg}
            entry["*args"] = ", ".join(_literal(a) for a in call_args.args)
            kwargs[name] = entry
    return marks, kwargs


def _mark_name(node: ast.AST) -> str:
    """pytest.mark.<name> / py.mark.<name> / mark.<name> → <name>，其余返回空串。"""
    if isinstance(node, ast.Attribute):
        inner = node.value
        if (isinstance(inner, ast.Attribute) and inner.attr == "mark"
                and isinstance(inner.value, ast.Name) and inner.value.id in {"pytest", "py"}):
            return node.attr
        if isinstance(inner, ast.Name) and inner.id == "mark":
            return node.attr
    return ""


def _literal(node: ast.AST) -> str:
    try:
        return str(ast.literal_eval(node))
    except Exception:  # noqa: BLE001 - 变量传参无法静态求值，保留源码片段即可
        return ast.unparse(node) if hasattr(ast, "unparse") else "<expr>"


def imported_modules(tree: ast.AST) -> Iterator[str]:
    """列出所有被导入的顶层/二级模块名，供依赖护栏使用。"""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                yield node.module
            elif node.level:  # 相对导入交给调用方判断
                yield f".{node.module or ''}"