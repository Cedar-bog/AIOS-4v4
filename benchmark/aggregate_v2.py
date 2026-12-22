"""汇总 v2 模拟实验与公开 trace 重放结果，计算多种子均值、95% 置信区间与配对差值。

输入：
  docs-4v4/results-v2/raw/mock_runs.csv
  docs-4v4/results-v2/trace_code.csv
  docs-4v4/results-v2/trace_conv.csv
输出：
  docs-4v4/results-v2/mock_aggregate.csv
  docs-4v4/results-v2/mock_paired.csv
  docs-4v4/results-v2/mock_winners.csv
  docs-4v4/results-v2/trace_aggregate.csv
  docs-4v4/results-v2/trace_paired.csv
  docs-4v4/results-v2/trace_winners.csv
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean, stdev
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

T_CRITICAL = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571,
    6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
    11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131,
    16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
    26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042,
}

MOCK_METRICS = [
    "response_ms_mean", "response_ms_p50", "response_ms_p95", "response_ms_p99",
    "response_ms_max", "queue_wait_ms_mean", "queue_wait_ms_p95",
    "queue_wait_ms_p99", "queue_wait_ms_max", "slowdown_mean",
    "goodput_rps", "throughput_rps", "success_rate", "rate_429",
    "total_completion_ms", "peak_concurrency", "jain_slowdown", "jain_response",
    "long_queue_wait_mean", "long_queue_wait_p95", "long_p99_queue_wait_ms",
    "long_max_queue_wait_ms", "long_response_mean", "long_response_p95",
    "task_response_mean", "task_response_p95",
    "notify_lag_ms_mean", "notify_lag_ms_p95", "batch_wait_ms_mean",
    "batch_wait_ms_p95", "sched_wait_ms_mean", "sched_wait_ms_p95",
    "pred_abs_error_ms_mean", "pred_abs_error_ms_p95", "pred_error_ms_mean",
    "pred_measured_mae_mean", "pred_measured_bias_mean", "pred_measured_abs_p95",
]
MOCK_PAIRED_METRICS = [
    "response_ms_mean", "response_ms_p95", "response_ms_p99",
    "queue_wait_ms_mean", "queue_wait_ms_p95", "queue_wait_ms_p99",
    "goodput_rps", "total_completion_ms", "jain_slowdown", "jain_response",
    "long_p99_queue_wait_ms", "long_max_queue_wait_ms",
    "long_response_p95", "task_response_mean", "pred_abs_error_ms_mean",
]
TRACE_METRICS = [
    "mean_wait_s", "p50_wait_s", "p95_wait_s", "p99_wait_s",
    "mean_response_s", "p50_response_s", "p95_response_s", "p99_response_s",
    "mean_slowdown", "jain_slowdown", "long_p95_wait_s", "long_p99_wait_s",
    "long_max_wait_s", "makespan_s", "throughput_rps", "goodput_rps",
    "success_rate", "peak_in_flight",
]
TRACE_PAIRED_METRICS = [
    "mean_response_s", "p50_response_s", "p95_response_s", "p99_response_s",
    "mean_wait_s", "p95_wait_s", "p99_wait_s", "mean_slowdown",
    "jain_slowdown", "long_p95_wait_s", "long_p99_wait_s", "long_max_wait_s",
    "makespan_s", "throughput_rps",
]

# 预先定义的选择策略胜出标准（相对同一场景的 FIFO）。
WIN_MEAN_IMPROVEMENT = 0.05
WIN_P95_TOLERANCE = 1.05
WIN_LONG_P99_TOLERANCE = 1.20
WIN_JAIN_DROP_TOLERANCE = 0.05


def _float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _mean_ci(values: Sequence[Optional[float]]) -> Tuple[Optional[float], Optional[float], int]:
    clean = [float(value) for value in values if value is not None]
    n = len(clean)
    if n == 0:
        return None, None, 0
    mean = fmean(clean)
    if n == 1:
        return mean, 0.0, 1
    tcrit = T_CRITICAL.get(n - 1, 1.96)
    ci = tcrit * stdev(clean) / math.sqrt(n)
    return mean, ci, n


def _paired_ci(diffs: Sequence[Optional[float]]) -> Tuple[Optional[float], Optional[float], Optional[float], int]:
    clean = [float(value) for value in diffs if value is not None]
    n = len(clean)
    if n == 0:
        return None, None, None, 0
    mean = fmean(clean)
    if n == 1:
        return mean, mean, mean, 1
    tcrit = T_CRITICAL.get(n - 1, 1.96)
    half = tcrit * stdev(clean) / math.sqrt(n)
    return mean, mean - half, mean + half, n


def _round(value: Optional[float], digits: int = 4) -> Optional[float]:
    return None if value is None else round(value, digits)


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_csv(path: Path, rows: List[Dict[str, Any]], columns: Optional[List[str]] = None) -> None:
    if not rows:
        return
    if columns is None:
        columns = []
        for row in rows:
            for key in row:
                if key not in columns:
                    columns.append(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def aggregate_mock(raw_path: Path, out_dir: Path) -> Dict[str, Any]:
    rows = _read_csv(raw_path)
    grouped: Dict[Tuple[str, str, str], List[Dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[(row["experiment"], row["config"], row["variant"])].append(row)

    aggregate_rows: List[Dict[str, Any]] = []
    by_key: Dict[Tuple[str, str, str], List[Dict[str, str]]] = {}
    for key, items in sorted(grouped.items()):
        items = sorted(items, key=lambda item: int(item["seed"]))
        by_key[key] = items
        out: Dict[str, Any] = {
            "experiment": key[0],
            "config": key[1],
            "variant": key[2],
            "scheduler_kind": items[0]["scheduler_kind"],
            "selection_policy": items[0]["selection_policy"],
            "predictor_mode": items[0]["predictor_mode"],
            "seeds": len({item["seed"] for item in items}),
        }
        for metric in MOCK_METRICS:
            mean, ci, _ = _mean_ci(_float(item.get(metric)) for item in items)
            out[f"{metric}_avg"] = _round(mean, 4)
            out[f"{metric}_ci"] = _round(ci, 4)
        aggregate_rows.append(out)

    _write_csv(out_dir / "mock_aggregate.csv", aggregate_rows)

    refs = {
        "mechanism": "original",
        "multi_step": "original",
        "policies": "fifo",
        "sensitivity": "fifo",
    }
    paired_rows: List[Dict[str, Any]] = []
    for key, items in sorted(by_key.items()):
        experiment, config, variant = key
        ref_variant = refs.get(experiment, "fifo")
        if variant == ref_variant:
            continue
        ref_key = (experiment, config, ref_variant)
        if ref_key not in by_key:
            continue
        ref_items = {item["seed"]: item for item in by_key[ref_key]}
        item_by_seed = {item["seed"]: item for item in items}
        shared = sorted(set(item_by_seed) & set(ref_items), key=int)
        if not shared:
            continue
        for metric in MOCK_PAIRED_METRICS:
            diffs = []
            ref_values = []
            for seed in shared:
                value = _float(item_by_seed[seed].get(metric))
                ref_value = _float(ref_items[seed].get(metric))
                if value is None or ref_value is None:
                    diffs.append(None)
                else:
                    diffs.append(value - ref_value)
                    ref_values.append(ref_value)
            mean, low, high, n = _paired_ci(diffs)
            ref_mean = fmean(ref_values) if ref_values else None
            rel = (mean / ref_mean * 100.0) if mean is not None and ref_mean not in (None, 0) else None
            paired_rows.append({
                "experiment": experiment,
                "config": config,
                "variant": variant,
                "reference": ref_variant,
                "metric": metric,
                "n_pairs": n,
                "mean_delta": _round(mean, 4),
                "ci95_low": _round(low, 4),
                "ci95_high": _round(high, 4),
                "reference_mean": _round(ref_mean, 4),
                "rel_delta_pct": _round(rel, 2),
            })
    _write_csv(out_dir / "mock_paired.csv", paired_rows)

    winner_rows = _classify_winners(aggregate_rows, ["policies", "sensitivity"], reference="fifo")
    _write_csv(out_dir / "mock_winners.csv", winner_rows)
    return {
        "mock_runs": len(rows),
        "mock_aggregate": len(aggregate_rows),
        "mock_paired": len(paired_rows),
        "mock_winners": len(winner_rows),
    }


def aggregate_trace(trace_paths: Iterable[Path], out_dir: Path) -> Dict[str, Any]:
    grouped: Dict[Tuple[str, float, str], List[Dict[str, str]]] = defaultdict(list)
    all_rows: List[Dict[str, str]] = []
    for path in trace_paths:
        if not path.exists():
            continue
        for row in _read_csv(path):
            all_rows.append(row)
            grouped[(row["trace"], float(row["utilization"]), row["policy"])].append(row)

    aggregate_rows: List[Dict[str, Any]] = []
    for key, items in sorted(grouped.items(), key=lambda pair: (pair[0][0], pair[0][1], pair[0][2])):
        items = sorted(items, key=lambda item: int(item["seed"]))
        out: Dict[str, Any] = {
            "trace": key[0],
            "utilization": key[1],
            "policy": key[2],
            "capacity": int(float(items[0]["capacity"])),
            "seeds": len({item["seed"] for item in items}),
            "arrival_rps_avg": _round(fmean(float(item["arrival_rps"]) for item in items), 4),
            "count": int(float(items[0]["count"])),
        }
        for metric in TRACE_METRICS:
            mean, ci, _ = _mean_ci(_float(item.get(metric)) for item in items)
            out[f"{metric}_avg"] = _round(mean, 4)
            out[f"{metric}_ci"] = _round(ci, 4)
        aggregate_rows.append(out)
    _write_csv(out_dir / "trace_aggregate.csv", aggregate_rows)

    by_key: Dict[Tuple[str, float, str], List[Dict[str, str]]] = {}
    for key, items in grouped.items():
        by_key[key] = sorted(items, key=lambda item: int(item["seed"]))

    paired_rows: List[Dict[str, Any]] = []
    for (trace, utilization, policy), items in sorted(by_key.items()):
        if policy == "fifo":
            continue
        ref_items = {item["seed"]: item for item in by_key.get((trace, utilization, "fifo"), [])}
        item_by_seed = {item["seed"]: item for item in items}
        shared = sorted(set(item_by_seed) & set(ref_items), key=int)
        if not shared:
            continue
        for metric in TRACE_PAIRED_METRICS:
            diffs = []
            ref_values = []
            for seed in shared:
                value = _float(item_by_seed[seed].get(metric))
                ref_value = _float(ref_items[seed].get(metric))
                if value is None or ref_value is None:
                    diffs.append(None)
                else:
                    diffs.append(value - ref_value)
                    ref_values.append(ref_value)
            mean, low, high, n = _paired_ci(diffs)
            ref_mean = fmean(ref_values) if ref_values else None
            rel = (mean / ref_mean * 100.0) if mean is not None and ref_mean not in (None, 0) else None
            paired_rows.append({
                "trace": trace,
                "utilization": utilization,
                "policy": policy,
                "reference": "fifo",
                "metric": metric,
                "n_pairs": n,
                "mean_delta": _round(mean, 4),
                "ci95_low": _round(low, 4),
                "ci95_high": _round(high, 4),
                "reference_mean": _round(ref_mean, 4),
                "rel_delta_pct": _round(rel, 2),
            })
    _write_csv(out_dir / "trace_paired.csv", paired_rows)

    # trace 的胜出判定（相对 fifo），按 trace × utilization。
    winner_rows: List[Dict[str, Any]] = []
    for trace in sorted({row["trace"] for row in aggregate_rows}):
        for utilization in sorted({row["utilization"] for row in aggregate_rows if row["trace"] == trace}):
            subset = [row for row in aggregate_rows if row["trace"] == trace and row["utilization"] == utilization]
            ref = next((row for row in subset if row["policy"] == "fifo"), None)
            if not ref:
                continue
            for row in subset:
                if row["policy"] == "fifo":
                    continue
                winner_rows.append(_winner_row(
                    "trace", f"{trace}@{utilization}", row["policy"], row, ref,
                    mean_key="mean_response_s_avg", p95_key="p95_response_s_avg",
                    long_key="long_p99_wait_s_avg", tput_key="throughput_rps_avg",
                ))
    _write_csv(out_dir / "trace_winners.csv", winner_rows)
    return {
        "trace_rows": len(all_rows),
        "trace_aggregate": len(aggregate_rows),
        "trace_paired": len(paired_rows),
        "trace_winners": len(winner_rows),
    }


def _classify_winners(
    aggregate_rows: List[Dict[str, Any]], experiments: Sequence[str], reference: str
) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for experiment in experiments:
        configs = sorted({row["config"] for row in aggregate_rows if row["experiment"] == experiment})
        for config in configs:
            subset = [row for row in aggregate_rows if row["experiment"] == experiment and row["config"] == config]
            ref = next((row for row in subset if row["variant"] == reference), None)
            if not ref:
                continue
            for row in subset:
                if row["variant"] == reference:
                    continue
                out.append(_winner_row(
                    experiment, config, row["variant"], row, ref,
                    mean_key="response_ms_mean_avg", p95_key="response_ms_p95_avg",
                    long_key="long_p99_queue_wait_ms_avg", tput_key="goodput_rps_avg",
                ))
    return out


def _winner_row(
    experiment: str, config: str, variant: str, row: Dict[str, Any], ref: Dict[str, Any],
    mean_key: str, p95_key: str, long_key: str, tput_key: str,
) -> Dict[str, Any]:
    def ratio(key: str) -> Optional[float]:
        value = _float(row.get(key))
        base = _float(ref.get(key))
        if value is None or base in (None, 0):
            return None
        return value / base

    mean_ratio = ratio(mean_key)
    p95_ratio = ratio(p95_key)
    long_ratio = ratio(long_key)
    tput_ratio = ratio(tput_key)
    mean_gain = mean_ratio is not None and mean_ratio <= 1.0 - WIN_MEAN_IMPROVEMENT
    p95_ok = p95_ratio is not None and p95_ratio <= WIN_P95_TOLERANCE
    long_ok = long_ratio is not None and long_ratio <= WIN_LONG_P99_TOLERANCE
    jain_row = _float(row.get("jain_slowdown_avg"))
    jain_ref = _float(ref.get("jain_slowdown_avg"))
    jain_ok = (
        jain_row is not None and jain_ref is not None
        and jain_row >= jain_ref - WIN_JAIN_DROP_TOLERANCE
    )
    if mean_gain and p95_ok and long_ok and jain_ok:
        verdict = "strict_win_over_fifo"
    elif mean_gain:
        verdict = "mean_oriented_conditional_win"
    elif (
        mean_ratio is not None and mean_ratio <= 1.02
        and p95_ok and long_ok and jain_ok
        and (
            (p95_ratio is not None and p95_ratio < 0.98)
            or (jain_row is not None and jain_ref is not None and jain_row > jain_ref + 0.02)
        )
    ):
        verdict = "tail_or_fairness_conditional_win"
    else:
        verdict = "no_clean_win"
    return {
        "experiment": experiment,
        "config": config,
        "variant": variant,
        "reference": "fifo",
        "mean_response_ratio": _round(mean_ratio, 4),
        "p95_response_ratio": _round(p95_ratio, 4),
        "long_p99_wait_ratio": _round(long_ratio, 4),
        "throughput_ratio": _round(tput_ratio, 4),
        "jain_slowdown_avg": _round(jain_row, 4),
        "jain_slowdown_ref": _round(jain_ref, 4),
        "criteria": (
            f"mean<={1.0 - WIN_MEAN_IMPROVEMENT:.2f}x, p95<={WIN_P95_TOLERANCE:.2f}x, "
            f"long_p99<={WIN_LONG_P99_TOLERANCE:.2f}x, jain>=ref-{WIN_JAIN_DROP_TOLERANCE:.2f}"
        ),
        "verdict": verdict,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("docs-4v4/results-v2"))
    args = parser.parse_args(argv)
    results = args.results
    stats: Dict[str, Any] = {}
    raw = results / "raw" / "mock_runs.csv"
    if raw.exists():
        stats.update(aggregate_mock(raw, results))
    else:
        stats["mock"] = "missing raw/mock_runs.csv"
    stats.update(aggregate_trace(
        [results / "trace_code.csv", results / "trace_conv.csv"], results
    ))
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
