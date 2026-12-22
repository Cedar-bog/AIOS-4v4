"""E3b 补充诊断：`aging_shortest(θ)` 与 `shortest` 的确定性等价边界（不发起任何运行）。

**这是事后补充诊断，不是预注册内容**（`PREREG_v2.md` §E3b 的 E3b-1 只覆盖 H3.4 的两对
策略，没有覆盖 H3.1 的 `aging_5.0` vs `shortest`）。它只用于解释 E3b-D3 重判中 H3.1 的结果，
不得用于加强任何验证性结论。

两部分：

- **A（确定性单元检验）**：随机等待队列上比较 `make_aging_shortest(θ)` 与
  `make_shortest_first` 的 argmax。`sub` 区间（所有等待 < θ）应完全一致；`super` 区间
  （至少一个等待 ≥ θ）统计不一致数与老化分支触发率。
- **B（只读 E3 归档）**：对每个 (场景, 条件) 统计 `queue_max ≥ θ` 的运行数——老化分支只有在
  存在等待 ≥ θ 的请求时才可能与 `shortest` 不同，因此这个数就是「该条件下两者可能不等价」的
  运行数上界。

产物：`docs-4v4/results-v2/aging-repeat/aging_unit.{json,md}`。
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from aios.scheduler.policies import make_aging_shortest, make_shortest_first

ROOT = Path(__file__).resolve().parents[1]
REPEAT = ROOT / "docs-4v4" / "results-v2" / "aging-repeat"
RAW = ROOT / "docs-4v4" / "results-v2" / "aging" / "raw_runs.csv"

THETAS = (0.25, 1.0, 5.0)
QUEUES = 2000
MAX_LEN = 8
PRED_RANGE = (20.0, 800.0)
SEED = 20261224


class _Item:
    __slots__ = ("pred", "_scheduler_enqueue_monotonic")

    def __init__(self, pred: float, entered: float) -> None:
        self.pred = pred
        self._scheduler_enqueue_monotonic = entered


class _StubPredictor:
    def predict(self, syscall: Any) -> float:
        return syscall.pred


def _queue(rng: random.Random, length: int, theta: float, regime: str) -> Tuple[List[_Item], float]:
    now = 100.0
    items: List[_Item] = []
    for _ in range(length):
        pred = rng.uniform(*PRED_RANGE)
        if regime == "sub":
            wait = rng.uniform(0.0, theta * 0.999)
        else:
            wait = rng.uniform(0.0, theta * 2.0)
        items.append(_Item(pred, now - wait))
    return items, now


def _argmax_mismatch(theta: float, regime: str) -> Dict[str, Any]:
    predictor = _StubPredictor()
    aging = make_aging_shortest(predictor, theta)
    shortest = make_shortest_first(predictor)
    rng = random.Random(SEED)
    mismatches = 0
    triggered = 0
    example: Optional[Dict[str, Any]] = None
    for _ in range(QUEUES):
        length = rng.randint(1, MAX_LEN)
        items, now = _queue(rng, length, theta, regime)
        if max(now - item._scheduler_enqueue_monotonic for item in items) >= theta:
            triggered += 1
        left = aging(items, now)
        right = shortest(items, now)
        if left != right:
            mismatches += 1
            if example is None:
                example = {
                    "length": length,
                    "preds": [round(item.pred, 6) for item in items],
                    "waits": [round(now - item._scheduler_enqueue_monotonic, 6)
                              for item in items],
                    "aging_index": left,
                    "shortest_index": right,
                }
    return {
        "theta": theta,
        "regime": regime,
        "queues": QUEUES,
        "aging_branch_triggered": triggered,
        "mismatches": mismatches,
        "first_example": example,
    }


def _run_counts() -> List[Dict[str, Any]]:
    with RAW.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    groups: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    for row in rows:
        groups.setdefault((row["scenario"], row["label"]), []).append(row)
    out: List[Dict[str, Any]] = []
    for (scenario, label), items in sorted(groups.items()):
        entry: Dict[str, Any] = {"scenario": scenario, "label": label, "runs": len(items),
                                 "queue_max_ms": max(float(item["queue_max"]) for item in items)}
        for theta in THETAS:
            entry[f"runs_queue_max_ge_{theta}"] = sum(
                1 for item in items if float(item["queue_max"]) >= theta * 1000.0)
        out.append(entry)
    return out


def main() -> int:
    unit: List[Dict[str, Any]] = []
    for theta in THETAS:
        for regime in ("sub", "super"):
            unit.append(_argmax_mismatch(theta, regime))
    counts = _run_counts()

    payload = {"thetas": list(THETAS), "unit": unit, "e3_run_counts": counts}
    REPEAT.mkdir(parents=True, exist_ok=True)
    (REPEAT / "aging_unit.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3b 补充诊断：`aging_shortest(θ)` 与 `shortest` 的等价边界（2026-12-23）")
    lines.append("")
    lines.append("**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_unit.py`。"
                 "只用于解释 E3b-D3 重判里 H3.1 的结果，不发起任何运行，不修改 E3 归档。")
    lines.append("")
    lines.append("## 一、确定性单元检验")
    lines.append("")
    lines.append("| θ (s) | 区间 | 队列数 | 老化分支触发 | argmax 不一致 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for item in unit:
        lines.append(f"| {item['theta']} | {item['regime']} | {item['queues']} | "
                     f"{item['aging_branch_triggered']} | {item['mismatches']} |")
    lines.append("")
    for item in unit:
        if item["first_example"] is not None:
            lines.append(f"- θ={item['theta']} `{item['regime']}` 首个不一致样例："
                         f"`{json.dumps(item['first_example'], ensure_ascii=False)}`")
    lines.append("")
    lines.append("## 二、E3 归档中老化分支可能生效的运行数（只读）")
    lines.append("")
    lines.append("老化分支只有在存在等待 ≥ θ 的请求时才可能与 `shortest` 不同，"
                 "因此 `queue_max ≥ θ` 的运行数是「该条件下两者可能不等价」的运行数上界。")
    lines.append("")
    header = " | ".join(f"queue_max ≥ {theta}s" for theta in THETAS)
    lines.append(f"| 场景 | 条件 | 运行数 | queue_max (ms) | {header} |")
    lines.append("| --- | --- | --- | --- | " + " | ".join("---" for _ in THETAS) + " |")
    for entry in counts:
        cells = " | ".join(str(entry[f"runs_queue_max_ge_{theta}"]) for theta in THETAS)
        lines.append(f"| {entry['scenario']} | {entry['label']} | {entry['runs']} | "
                     f"{entry['queue_max_ms']:.1f} | {cells} |")
    lines.append("")
    (REPEAT / "aging_unit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for item in unit:
        print(f"[aging-unit] theta={item['theta']} {item['regime']}: "
              f"triggered={item['aging_branch_triggered']}/{item['queues']} "
              f"mismatches={item['mismatches']}")
    print(f"[aging-unit] wrote {REPEAT / 'aging_unit.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
