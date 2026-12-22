"""E3b：E3「逐位相等」判据失败后的诊断（事后诊断，见 PREREG_v2.md §E3b）。

两部分：

- **E3b-1 策略等价性单元检验**（确定性，不发起任何运行）：直接调用
  `aios/scheduler/policies.py` 的选择函数，比较 `make_hrrn` 与
  `make_ratio_threshold(k=0.0)`、`make_shortest_first` 与
  `make_ratio_threshold(k=1e9)` 在随机等待队列上的 argmax。
- **E3b-2 墙钟重复运行噪声**（12 次运行，独立输出目录，不触碰 E3 归档）：同一
  (种子, 条件) 重复 3 次，量化 run-to-run 极差。

E3b 的结果只用于诊断 E3 的判据是否可达，不得用于加强任何验证性结论。
"""

from __future__ import annotations

import csv
import json
import random
import shutil
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aios.scheduler.policies import (
    make_hrrn,
    make_ratio_threshold,
    make_shortest_first,
)

from .experiments_aging import (
    CALIBRATION_SEED_OFFSET,
    CONDITIONS,
    CONFIG_DIR,
    RUN_COLUMNS,
    _extract_row,
    _run_job,
)
from .predictors import fit_calibration
from .scenario import generate, load_config

OUT_ROOT = Path("docs-4v4/results-v2/aging-repeat")
TMP_ROOT = Path(".v3_tmp_aging_repeat")
SCENARIO = "v2_continuous_overload"
SEEDS = (0, 1)
LABELS = ("shortest", "ratio_inf")
REPEATS = 3

UNIT_QUEUES = 2000
UNIT_MAX_LEN = 8
UNIT_MAX_WAIT = 8.0
UNIT_PRED_RANGE = (20.0, 800.0)
UNIT_SUB_ONE_RANGE = (0.05, 1.0)
UNIT_SUB_ONE_SHARE = 0.3
UNIT_SEED = 20261223


class _Item:
    __slots__ = ("pred", "_scheduler_enqueue_monotonic")

    def __init__(self, pred: float, entered: float) -> None:
        self.pred = pred
        self._scheduler_enqueue_monotonic = entered


class _StubPredictor:
    def predict(self, syscall: Any) -> float:
        return syscall.pred


def _random_queue(rng: random.Random, length: int, with_sub_one: bool) -> Tuple[List[_Item], float]:
    now = 100.0
    items: List[_Item] = []
    for _ in range(length):
        wait = rng.uniform(0.0, UNIT_MAX_WAIT)
        if with_sub_one and rng.random() < UNIT_SUB_ONE_SHARE:
            pred = rng.uniform(*UNIT_SUB_ONE_RANGE)
        else:
            pred = rng.uniform(*UNIT_PRED_RANGE)
        items.append(_Item(pred, now - wait))
    return items, now


def _argmax_mismatch(
    left, right, rng: random.Random, with_sub_one: bool
) -> Dict[str, Any]:
    mismatches = 0
    example: Optional[Dict[str, Any]] = None
    for _ in range(UNIT_QUEUES):
        length = rng.randint(1, UNIT_MAX_LEN)
        items, now = _random_queue(rng, length, with_sub_one)
        left_index = left(items, now)
        right_index = right(items, now)
        if left_index != right_index:
            mismatches += 1
            if example is None:
                example = {
                    "length": length,
                    "now": now,
                    "preds": [round(item.pred, 6) for item in items],
                    "waits": [round(now - item._scheduler_enqueue_monotonic, 6)
                              for item in items],
                    "left_index": left_index,
                    "right_index": right_index,
                }
    return {"queues": UNIT_QUEUES, "mismatches": mismatches, "first_example": example}


def run_unit_check() -> Dict[str, Any]:
    predictor = _StubPredictor()
    hrrn = make_hrrn(predictor)
    ratio_zero = make_ratio_threshold(predictor, 0.0)
    shortest = make_shortest_first(predictor)
    ratio_inf = make_ratio_threshold(predictor, 1e9)

    results: Dict[str, Any] = {}
    for name, with_sub_one in (("measured", False), ("stress", True)):
        rng_a = random.Random(UNIT_SEED)
        rng_b = random.Random(UNIT_SEED)
        results[f"{name}/hrrn_vs_ratio0"] = _argmax_mismatch(hrrn, ratio_zero, rng_a,
                                                             with_sub_one)
        results[f"{name}/shortest_vs_ratio_inf"] = _argmax_mismatch(shortest, ratio_inf,
                                                                    rng_b, with_sub_one)
    return results


def run_repeats() -> List[Dict[str, Any]]:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    raw_csv = OUT_ROOT / "raw_runs.csv"
    if raw_csv.exists():
        raw_csv.unlink()

    conditions = {label: (policy, params) for label, policy, params in CONDITIONS}
    base_config = load_config(str(CONFIG_DIR / f"{SCENARIO}.yaml"))
    rows: List[Dict[str, Any]] = []

    for seed in SEEDS:
        config = dict(base_config)
        config["seed"] = seed
        scenario_rows = generate(config)
        calibration_config = dict(base_config)
        calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
        calibration = fit_calibration(generate(calibration_config))

        # 交错执行（rep 在外、label 在内）并记录全局顺序号：E3 的 12 个条件是同进程内按
        # 固定顺序串行跑的，若存在进程状态累积或漂移，按 label 分组执行会把顺序效应误读成
        # 条件效应。
        for rep in range(REPEATS):
            for label in LABELS:
                policy, params = conditions[label]
                key = f"{SCENARIO}/{label}/seed{seed}/rep{rep}"
                job_dir = TMP_ROOT / SCENARIO / f"{label}_seed{seed}_rep{rep}"
                result = _run_job(job_dir, scenario_rows, config, policy, params, calibration)
                row = _extract_row(key, SCENARIO, seed, label, policy, params, result)
                row["rep"] = rep
                row["order"] = len(rows)
                rows.append(row)
                with raw_csv.open("a", encoding="utf-8", newline="") as fh:
                    writer = csv.DictWriter(fh, fieldnames=["order", "rep"] + RUN_COLUMNS,
                                            extrasaction="ignore")
                    if fh.tell() == 0:
                        writer.writeheader()
                    writer.writerow(row)
                print(f"[repeat] order={row['order']} {key} "
                      f"response_mean={row['response_mean']} "
                      f"p95={row['response_p95']} long_p99_queue={row['long_p99_queue_wait_ms']} "
                      f"queue_max={row['queue_max']} overtake_pairs={row['overtake_pairs']}",
                      flush=True)
                shutil.rmtree(job_dir, ignore_errors=True)
    return rows


def _numeric_columns(rows: Sequence[Dict[str, Any]]) -> List[str]:
    columns: List[str] = []
    for name in RUN_COLUMNS:
        if name in ("key", "scenario", "label", "policy", "selection_params", "predictor"):
            continue
        if all(row.get(name) not in (None, "") for row in rows):
            columns.append(name)
    return columns


def summarize(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    columns = _numeric_columns(rows)
    groups: Dict[Tuple[int, str], List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault((int(row["seed"]), row["label"]), []).append(row)

    per_group: List[Dict[str, Any]] = []
    for (seed, label), items in sorted(groups.items()):
        spread: Dict[str, Any] = {}
        identical_columns = 0
        for column in columns:
            values = [float(item[column]) for item in items]
            low, high = min(values), max(values)
            mean = fmean(values)
            spread[column] = {
                "min": low,
                "max": high,
                "range": high - low,
                "rel_range": (high - low) / mean if mean else None,
                "identical": high == low,
            }
            if high == low:
                identical_columns += 1
        per_group.append({
            "seed": seed,
            "label": label,
            "repeats": len(items),
            "columns": len(columns),
            "identical_columns": identical_columns,
            "spread": spread,
        })

    cross: List[Dict[str, Any]] = []
    for seed in SEEDS:
        left = [row for row in rows if int(row["seed"]) == seed and row["label"] == "shortest"]
        right = [row for row in rows if int(row["seed"]) == seed and row["label"] == "ratio_inf"]
        for rep, (a, b) in enumerate(zip(left, right)):
            differing = [column for column in columns if a[column] != b[column]]
            cross.append({
                "seed": seed,
                "rep": rep,
                "differing_columns": len(differing),
                "columns": len(columns),
                "examples": differing[:6],
            })

    sequence = [
        {
            "order": int(row["order"]),
            "seed": int(row["seed"]),
            "label": row["label"],
            "rep": int(row["rep"]),
            "response_mean": float(row["response_mean"]),
            "queue_max": float(row["queue_max"]),
        }
        for row in sorted(rows, key=lambda item: int(item["order"]))
    ]
    drift: List[Dict[str, Any]] = []
    for seed in SEEDS:
        for label in LABELS:
            items = [row for row in sequence
                     if row["seed"] == seed and row["label"] == label]
            if len(items) < 2:
                continue
            drift.append({
                "seed": seed,
                "label": label,
                "first_order": items[0]["order"],
                "last_order": items[-1]["order"],
                "first_response_mean": items[0]["response_mean"],
                "last_response_mean": items[-1]["response_mean"],
                "delta": items[-1]["response_mean"] - items[0]["response_mean"],
            })
    return {"columns": columns, "per_group": per_group, "cross_label": cross,
            "sequence": sequence, "drift": drift}


def _fmt(value: Optional[float], digits: int = 3) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def main() -> int:
    unit = run_unit_check()
    print("[repeat] E3b-1 单元检验完成", flush=True)

    rows = run_repeats()
    if len(rows) != len(SEEDS) * len(LABELS) * REPEATS:
        raise SystemExit(f"[repeat] 运行数 {len(rows)} != {len(SEEDS) * len(LABELS) * REPEATS}")

    summary = summarize(rows)
    payload = {
        "scenario": SCENARIO,
        "seeds": list(SEEDS),
        "labels": list(LABELS),
        "repeats": REPEATS,
        "runs": len(rows),
        "unit_check": unit,
        "repeat_summary": summary,
    }
    (OUT_ROOT / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3b 诊断结果（2026-12-23）")
    lines.append("")
    lines.append("预注册见 `PREREG_v2.md` §E3b；脚本 `benchmark/experiments_aging_repeat.py`。")
    lines.append("E3b 是事后诊断，不得用于加强任何验证性结论。")
    lines.append("")
    lines.append("## 一、E3b-1 策略等价性单元检验（确定性）")
    lines.append("")
    lines.append("| 预测区间 | 比较 | 队列数 | argmax 不一致 |")
    lines.append("| --- | --- | --- | --- |")
    for key, item in unit.items():
        name, comparison = key.split("/", 1)
        lines.append(f"| {name} | {comparison} | {item['queues']} | {item['mismatches']} |")
    lines.append("")
    for key, item in unit.items():
        if item["first_example"] is not None:
            lines.append(f"- `{key}` 首个不一致样例：`{json.dumps(item['first_example'], ensure_ascii=False)}`")
    lines.append("")
    lines.append("## 二、E3b-2 墙钟重复运行噪声")
    lines.append("")
    lines.append(f"- 场景 `{SCENARIO}`、种子 {list(SEEDS)}、条件 {list(LABELS)}、"
                 f"每个 (种子, 条件) 重复 {REPEATS} 次，共 {len(rows)} 次运行。")
    lines.append("")
    lines.append("### 同条件重复的一致性")
    lines.append("")
    lines.append("| 种子 | 条件 | 重复数 | 数值列 | 完全相同的列 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for item in summary["per_group"]:
        lines.append(f"| {item['seed']} | {item['label']} | {item['repeats']} | "
                     f"{item['columns']} | {item['identical_columns']} |")
    lines.append("")
    lines.append("### 关键指标的 run-to-run 极差")
    lines.append("")
    key_metrics = ["response_mean", "response_p95", "queue_mean", "queue_max",
                   "long_p99_queue_wait_ms", "jain_slowdown", "goodput_rps",
                   "pred_mae", "overtake_pairs"]
    lines.append("| 种子 | 条件 | 指标 | min | max | 极差 | 相对极差 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in summary["per_group"]:
        for column in key_metrics:
            if column not in item["spread"]:
                continue
            spread = item["spread"][column]
            lines.append(f"| {item['seed']} | {item['label']} | {column} | "
                         f"{_fmt(spread['min'])} | {_fmt(spread['max'])} | "
                         f"{_fmt(spread['range'])} | {_fmt(spread['rel_range'], 4)} |")
    lines.append("")
    lines.append("### `shortest` 与 `ratio_inf` 逐次对比")
    lines.append("")
    lines.append("| 种子 | 重复序号 | 不同的列 | 总列数 | 示例 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for item in summary["cross_label"]:
        lines.append(f"| {item['seed']} | {item['rep']} | {item['differing_columns']} | "
                     f"{item['columns']} | {', '.join(item['examples'])} |")
    lines.append("")
    lines.append("### 执行顺序（交错）与漂移")
    lines.append("")
    lines.append("| 全局序号 | 种子 | 条件 | 重复 | response_mean | queue_max |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in summary["sequence"]:
        lines.append(f"| {item['order']} | {item['seed']} | {item['label']} | {item['rep']} | "
                     f"{_fmt(item['response_mean'])} | {_fmt(item['queue_max'], 1)} |")
    lines.append("")
    lines.append("| 种子 | 条件 | 首次序号 | 末次序号 | 首次 response_mean | 末次 | 差 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in summary["drift"]:
        lines.append(f"| {item['seed']} | {item['label']} | {item['first_order']} | "
                     f"{item['last_order']} | {_fmt(item['first_response_mean'])} | "
                     f"{_fmt(item['last_response_mean'])} | {_fmt(item['delta'])} |")
    lines.append("")
    (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    for key, item in unit.items():
        print(f"[repeat] unit {key}: mismatches={item['mismatches']}/{item['queues']}")
    for item in summary["per_group"]:
        print(f"[repeat] seed{item['seed']} {item['label']}: "
              f"identical_columns={item['identical_columns']}/{item['columns']}")
    print(f"[repeat] wrote {OUT_ROOT / 'summary.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
