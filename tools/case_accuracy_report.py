"""用例准确性证据报告（只读）：把 docstring 承诺与实际断言并列，标出疑似假绿。

动机——TC-1502 那类假绿：docstring 承诺「支付成功 ISSUED → 退票成功（退款 544）」，
函数体却只断言 `flight_count_text() == "航班列表（2）"`；退款率 0.8 改 0.9 仍 PASS。

为什么是"报告"不是"门禁"：这类语义假绿（承诺的对象 ≠ 断言的对象）纯 AST 判不准——
① 断言里可能有个无关数字（如 "2"），数字匹配分不清对错；② docstring 里的 MU5101 等
标识符会误报；③ UI 断言按规范封装在 PO 方法（expect_*）里，函数体无裸 assert，
"零断言"检测会误伤正确分层用例。所以本工具只做证据抽取 + 高精确度启发式标注，
判定权交人工/case-reviewer。纯 stdlib。

启发式（高精确度，宁可漏报不误报）：
① 只认「断言：/验证：/预期：/期望：」开头的承诺行——排除 API 用例里“缺陷动机：
   只断言「支付返回200」抓不到…”这类描述性反例（它们引用的恰是不该断言的东西）。
② 从承诺行抽三类可核验结果 token：状态词（ISSUED/CONFIRMED/…）、金额关键词
   （退款/余额/…，中英文同义，退款↔refund）、引号文案「…」；再看是否出现在断言
   清单（assert + expect() + PO 的 expect_*/assert_*/check_*/should_* 调用）里。
③ 动作类调用（order/pay/refund/checkout_without_pay）不计入断言。
④ 函数体零断言的用例直接跳过——本项目 PO 惯例把断言封装在动作方法内（如
   checkout_without_pay 内部 expect_message），静态看不出，交断言密度门禁/评审判定，
   本报告不猜（否则误伤正确分层用例）。

用法：
    python tools/case_accuracy_report.py --tests-dir tests          # 只报告
    python tools/case_accuracy_report.py --tests-dir tests --strict # 有 ⚠ 则 exit 1
    python tools/case_accuracy_report.py --tests-dir tests --all    # 连已核对的一起打印

退出码：0 正常报告 / 1 --strict 且存在 ⚠ / 2 目录不存在
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

# 领域状态词（白名单，避免 HTTP/JSON 等大写词误报）
STATUS_TOKENS = {
    "ISSUED", "CONFIRMED", "COMPLETED", "REFUNDED", "PENDING",
    "CANCELLED", "CANCELED", "PAID", "FAILED", "REJECTED", "SOLD_OUT",
}
MONEY_KEYWORDS = ("退款", "金额", "余额", "总价", "票价", "费用", "价格", "单价", "扣款")
# 金额关键词中英文同义：承诺写“退款”、代码断言 refund_amount 时应算已覆盖
MONEY_SYNONYMS = {
    "退款": ("退款", "refund"),
    "金额": ("金额", "amount"),
    "余额": ("余额", "balance"),
    "总价": ("总价", "total"),
    "票价": ("票价", "fare", "price"),
    "费用": ("费用", "fee", "cost"),
    "价格": ("价格", "price"),
    "单价": ("单价", "price", "unit"),
    "扣款": ("扣款", "deduct", "charge", "balance"),
}
# 承诺行：必须以「断言/验证/预期/期望 + 冒号」开头，排除描述性反例行
_PROMISE_RE = re.compile(r"^(断言|验证|预期|期望)\s*[:：]")
# PO 断言方法名前缀：这些调用算"验了结果"，其余（order/pay/search）算动作
_PO_ASSERT_PREFIX = ("expect_", "assert_", "check_", "should_")


@dataclass
class CaseEvidence:
    """一条用例的准确性证据：承诺 vs 实际断言 vs 未覆盖 token。"""

    file: str
    func: str
    req: str = ""
    tier: str = ""
    promise: str = ""
    assertions: List[str] = field(default_factory=list)
    uncovered: List[str] = field(default_factory=list)

    @property
    def suspicious(self) -> bool:
        return bool(self.uncovered)


def _norm(s: str) -> str:
    """去空白，便于文案子串匹配。"""
    return re.sub(r"\s+", "", s or "")


def _markers(func: ast.AST) -> Dict[str, str]:
    """从 @pytest.mark.trace(req=.../contract=...) 与 @pytest.mark.tier(...) 取标识。"""
    out: Dict[str, str] = {}
    for dec in getattr(func, "decorator_list", []):
        if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
            continue
        for kw in dec.keywords:
            if kw.arg in ("req", "contract", "incident", "tier") \
                    and isinstance(kw.value, ast.Constant):
                out.setdefault(kw.arg, str(kw.value.value))
        if dec.func.attr == "tier" and dec.args and isinstance(dec.args[0], ast.Constant):
            out.setdefault("tier", str(dec.args[0].value))
    return out


def _promise_lines(docstring: str) -> List[str]:
    """docstring 里「断言：/验证：/预期：/期望：」开头的承诺行（去空白）。"""
    if not docstring:
        return []
    return [ln.strip() for ln in docstring.splitlines()
            if _PROMISE_RE.match(ln.strip())]


def _promise_tokens(lines: List[str]) -> Tuple[Set[str], List[str], Set[str]]:
    """从承诺行抽 (状态词, 引号文案, 金额关键词)。"""
    joined = " ".join(lines)
    statuses = {t for t in re.findall(r"[A-Z][A-Z_]{2,}", joined) if t in STATUS_TOKENS}
    texts = re.findall(r"「([^」]+)」", joined) + re.findall(r'"([^"]+)"', joined)
    money = {k for k in MONEY_KEYWORDS if k in joined}
    return statuses, texts, money


def _assertion_inventory(func: ast.AST, src: str) -> Tuple[List[str], str]:
    """返回 (断言片段清单, 可搜索的合并文本)。PO 动作调用不计入。"""
    snippets: List[str] = []
    for node in ast.walk(func):
        if isinstance(node, ast.Assert):
            seg = ast.get_source_segment(src, node.test) or "<assert>"
            snippets.append("assert {}".format(seg))
        elif isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Name) and f.id == "expect":
                snippets.append(ast.get_source_segment(src, node) or "expect(...)")
            elif isinstance(f, ast.Attribute) and f.attr.startswith(_PO_ASSERT_PREFIX):
                snippets.append(ast.get_source_segment(src, node) or f.attr)
    return snippets, " ".join(snippets)


def _uncovered(statuses: Set[str], texts: List[str], money: Set[str],
               blob_raw: str, blob_norm: str) -> List[str]:
    """承诺 token 未出现在断言清单里的，返回可读描述列表。"""
    miss: List[str] = []
    for s in sorted(statuses):
        if s not in blob_raw:
            miss.append("状态 {}".format(s))
    blob_lower = blob_raw.lower()
    for k in sorted(money):
        syns = MONEY_SYNONYMS.get(k, (k,))
        if not any(s.lower() in blob_lower for s in syns):
            miss.append("金额 {}".format(k))
    for t in texts:
        tn = _norm(t)
        key = tn[:8] if len(tn) > 8 else tn
        if key and key not in blob_norm:
            miss.append("文案「{}」".format(t))
    return miss


def analyze_file(path: Path) -> List[CaseEvidence]:
    """扫描单个测试文件，返回含可核验承诺的用例证据（无承诺 token 的跳过）。"""
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    out: List[CaseEvidence] = []
    for func in [n for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name.startswith("test_")]:
        doc = ast.get_docstring(func) or ""
        plines = _promise_lines(doc)
        if not plines:
            continue
        statuses, texts, money = _promise_tokens(plines)
        if not (statuses or texts or money):
            continue  # 承诺里没有可静态核验的结果 token，不在本报告范围
        snippets, blob_raw = _assertion_inventory(func, src)
        if not snippets:
            # 零断言：本项目 PO 惯例把断言封装在动作方法内（静态看不出），
            # 交断言密度门禁/评审判定，本报告不猜，避免误伤正确分层用例
            continue
        markers = _markers(func)
        out.append(CaseEvidence(
            file=path.name,
            func=func.name,
            req=markers.get("req") or markers.get("contract") or "",
            tier=markers.get("tier", ""),
            promise=" / ".join(plines),
            assertions=snippets,
            uncovered=_uncovered(statuses, texts, money, blob_raw, _norm(blob_raw)),
        ))
    return out


def collect(tests_dir: Path) -> List[CaseEvidence]:
    evidences: List[CaseEvidence] = []
    for f in sorted(tests_dir.rglob("test_*.py")):
        evidences.extend(analyze_file(f))
    return evidences


def _print_case(e: CaseEvidence) -> None:
    flag = "⚠" if e.suspicious else "✓"
    tag = e.req + ("，" + e.tier if e.tier else "")
    print("\n{} {}::{} [{}]".format(flag, e.file, e.func, tag))
    print("   承诺: {}".format(e.promise))
    if e.assertions:
        for a in e.assertions:
            print("   断言: {}".format(a))
    else:
        print("   断言: (无 assert / expect() / PO 校验调用)")
    if e.suspicious:
        print("   ⚠ 承诺未被断言覆盖: {} → 疑似假绿，需人工/评审核对".format(
            "、".join(e.uncovered)))


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="用例准确性证据报告（只读，不阻断）")
    ap.add_argument("--tests-dir", default="tests", help="测试根目录（默认 tests）")
    ap.add_argument("--strict", action="store_true",
                    help="存在 ⚠ 疑似假绿时 exit 1（默认只报告 exit 0）")
    ap.add_argument("--all", action="store_true",
                    help="连已核对（✓）的用例一起打印明细")
    args = ap.parse_args(argv)

    root = Path(args.tests_dir)
    if not root.is_dir():
        print("[case-accuracy] ERROR: 目录不存在 {}".format(root), file=sys.stderr)
        return 2

    evidences = collect(root)
    suspicious = [e for e in evidences if e.suspicious]
    print("[case-accuracy] 扫描 {} 条含 docstring 断言承诺的用例，"
          "标出 {} 条 ⚠ 疑似假绿待确认".format(len(evidences), len(suspicious)))

    shown = evidences if args.all else suspicious
    for e in shown:
        _print_case(e)
    if not args.all:
        print("\n（仅打印 ⚠；加 --all 查看全部 {} 条已核对用例）".format(len(evidences)))

    if args.strict and suspicious:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
