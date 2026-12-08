"""Ralph 运行态：唯一续跑依据。状态必须落盘、原子写、可重建。

约定：
- state.json 用临时文件 + os.replace 原子写，kill -9 也拿不到半个 JSON；
- history / ledger.jsonl 只追加，永不改写 —— 事后能定位是哪一轮引入的问题；
- 恢复前校验 schema，损坏时拒绝猜测（宁可报错也不带病续跑）。
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "ralph/v1"
STATUSES = {"pending", "running", "blocked", "succeeded", "failed", "aborted"}


@dataclass
class RalphState:
    run_dir: Path
    plan_id: str = ""
    schema: str = SCHEMA
    status: str = "pending"
    iteration: int = 0
    budget: Dict[str, Any] = field(default_factory=lambda: {
        "max_iterations": 12, "wall_clock_min": 40, "started_at": ""})
    objective: Dict[str, Any] = field(default_factory=lambda: {"acceptance": [], "done": {}})
    progress: Dict[str, Any] = field(default_factory=lambda: {
        "covered_points": [], "produced_files": [], "no_new_cover": 0, "timeouts": 0, "heal": 0})
    blockers: List[Dict[str, Any]] = field(default_factory=list)
    history: List[Dict[str, Any]] = field(default_factory=list)
    note: str = ""

    # ---------- 读写 ----------
    @property
    def state_file(self) -> Path:
        return self.run_dir / "state.json"

    @classmethod
    def load_or_init(cls, run_dir: Path, *, plan_id: str = "",
                     acceptance: Optional[List[str]] = None,
                     max_iterations: int = 12, wall_clock_min: int = 40) -> "RalphState":
        """存在即恢复，不存在即初始化。恢复前必须校验 schema，损坏时拒绝猜测。"""
        run_dir = Path(run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "logs").mkdir(exist_ok=True)
        (run_dir / "artifacts").mkdir(exist_ok=True)
        f = run_dir / "state.json"
        if f.is_file():
            data = json.loads(f.read_text(encoding="utf-8"))
            if data.get("schema") != SCHEMA:
                raise ValueError(f"state.json schema 不匹配: {data.get('schema')} != {SCHEMA}")
            data.pop("run_dir", None)
            st = cls(run_dir=run_dir, **data)
            st.status = "running" if st.status in {"pending", "running"} else st.status
            return st
        st = cls(
            run_dir=run_dir,
            plan_id=plan_id or run_dir.name,
            status="pending",
            budget={"max_iterations": max_iterations, "wall_clock_min": wall_clock_min,
                    "started_at": _now()},
            objective={"acceptance": list(acceptance or []), "done": {}},
        )
        # 初始化即落盘：首轮之前就崩掉也要留下可续跑的凭据
        atomic_save(st, run_dir)
        return st

    def save(self) -> None:
        atomic_save(self)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d.pop("run_dir")
        d["run_dir"] = str(self.run_dir)
        return d

    # ---------- 演进 ----------
    def record_round(self, iteration: int, *, action: str, result: str,
                     metrics: Optional[Dict[str, Any]] = None,
                     new_cover: Optional[List[str]] = None) -> None:
        new_cover = list(new_cover or [])
        known = set(self.progress["covered_points"])
        added = [c for c in new_cover if c not in known]
        self.progress["covered_points"] = sorted(known | set(new_cover))
        self.progress["no_new_cover"] = 0 if added else int(self.progress.get("no_new_cover", 0)) + 1
        self.history.append({"iter": iteration, "action": action, "result": result,
                             "at": _now(), "metrics": metrics or {}, "new_cover": added})
        self.iteration = iteration

    def mark_acceptance(self, key: str, done: bool = True) -> None:
        self.objective["done"][key] = bool(done)

    def add_blocker(self, kind: str, detail: str) -> None:
        self.blockers.append({"kind": kind, "detail": detail, "since_iter": self.iteration})

    def record_timeout(self, iteration: int) -> None:
        self.progress["timeouts"] = int(self.progress.get("timeouts", 0) + 1)
        self.history.append({"iter": iteration, "action": "agent", "result": "timeout", "at": _now()})

    def finish(self, status: str, reason: str) -> None:
        assert status in STATUSES, status
        self.status = status
        self.note = reason

    # ---------- 查询 ----------
    def all_acceptance_done(self) -> bool:
        acc = self.objective.get("acceptance") or []
        return bool(acc) and all(self.objective["done"].get(k) for k in acc)

    def started_ts(self) -> float:
        try:
            return time.mktime(time.strptime(self.budget.get("started_at", _now()),
                                             "%Y-%m-%dT%H:%M:%S"))
        except (ValueError, TypeError):
            return time.time()

    def elapsed_min(self) -> float:
        return round((time.time() - self.started_ts()) / 60.0, 3)

    def same_blocker_rounds(self) -> int:
        if not self.blockers:
            return 0
        last = self.blockers[-1]["detail"]
        run = 0
        for b in reversed(self.blockers):
            if b["detail"] != last:
                break
            run += 1
        return run

    def rounds_since(self, result: str) -> int:
        run = 0
        for h in reversed(self.history):
            if h.get("result") != result:
                break
            run += 1
        return run


def atomic_save(state: RalphState, run_dir: Optional[Path] = None) -> None:
    """写临时文件 + os.replace：kill -9 也拿不到半个 JSON。"""
    target = (run_dir or state.run_dir) / "state.json"
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, target)


def append_ledger(run_dir: Path, state: RalphState) -> None:
    """ledger.jsonl 只追加，永不改写 —— 用于事后定位是哪一轮引入的问题。"""
    last = state.history[-1] if state.history else {}
    row = {"iter": last.get("iter"), "action": last.get("action"), "result": last.get("result"),
           "cover": len(state.progress["covered_points"]),
           "new": last.get("new_cover", []), "at": last.get("at"), "status": state.status}
    with (run_dir / "ledger.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")