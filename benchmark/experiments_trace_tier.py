"""E14：trace 上的档位信息 —— oracle 差距里有多少是准入可见的（离线、确定性）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E14（含运行前修订）。只改
`Request.query.max_new_tokens` 的取值，其余（trace、种子、到达序列、服务时间、容量）
与 5.4 完全一致；因此 `flat` 模式必须逐位复现已归档的逐种子结果，回归校验不通过即中止。

产物：`docs-4v4/results-v2/trace-tier/{runs.csv,requests.csv,summary.json,summary.md}`。
"""

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Tuple

from benchmark.trace_replay import (
    MAX_TOKENS,
    POLICIES,
    Request,
    make_scenario,
    read_trace,
    replay,
)

TRACES = {
    "azure_code.csv": Path("benchmark/data/azure_code.csv"),
    "azure_conv.csv": Path("benchmark/data/azure_conv.csv"),
}
ARCHIVED = {
    "azure_code.csv": Path("docs-4v4/results-v2/trace_code.csv"),
    "azure_conv.csv": Path("docs-4v4/results-v2/trace_conv.csv"),
}
UTILIZATIONS = (0.65, 0.85, 1.0, 1.5)
MODES = ("flat", "tiered", "tiered_noisy_0.3", "tiered_noisy_1.0")
TIER_POLICIES = ("shortest", "hrrn")
TIER_INDEPENDENT = ("fifo", "oracle_shortest")
NOISE_SIGMA = {"tiered_noisy_0.3": 0.3, "tiered_noisy_1.0": 1.0}
PREDICTOR_KIND = {"fifo": "none", "oracle_shortest": "oracle"}
REGRESSION_TOLERANCE = 1e-9
REQUIRED_COLUMNS = ("mean_response_s", "p95_response_s")
REQUEST_FIELDS = (
    "trace", "utilization", "seed", "policy", "mode", "index",
    "arrival_s", "wait_s", "response_s", "service_ms", "predicted_ms", "max_new_tokens",
)
DIRECTION_THRESHOLD = 8


def mode_rng(trace_name: str, seed: int, mode: str) -> random.Random:
    """档位噪声必须与场景生成的 random.Random(seed) 独立，否则会改变到达与服务时间。"""
    digest = hashlib.sha256(f"e14:{trace_name}:{seed}:{mode}".encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest, "big"))


def with_mode(requests, mode: str, trace_name: str, seed: int) -> List[Request]:
    if mode not in MODES:
        raise ValueError(f"unknown mode: {mode}")
    if mode == "flat":
        return [Request(item.index, item.arrival, item.context, item.output, item.service, MAX_TOKENS)
                for item in requests]
    rng = mode_rng(trace_name, seed, mode) if mode in NOISE_SIGMA else None
    result = []
    for item in requests:
        if mode == "tiered":
            tokens = item.output
        else:
            tokens = round(item.output * rng.lognormvariate(0.0, NOISE_SIGMA[mode]))
        result.append(Request(item.index, item.arrival, item.context, item.output, item.service,
                              max(1, tokens)))
    return result


def _ranks(values: List[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        end = start
        while end + 1 < len(order) and values[order[end + 1]] == values[order[start]]:
            end += 1
        average = (start + end) / 2.0 + 1.0
        for position in range(start, end + 1):
            ranks[order[position]] = average
        start = end + 1
    return ranks


def spearman(left: List[float], right: List[float]) -> Optional[float]:
    if len(left) != len(right) or len(left) < 2:
        return None
    rank_left, rank_right = _ranks(left), _ranks(right)
    mean_left, mean_right = fmean(rank_left), fmean(rank_right)
    covariance = sum((a - mean_left) * (b - mean_right) for a, b in zip(rank_left, rank_right))
    variance_left = sum((a - mean_left) ** 2 for a in rank_left)
    variance_right = sum((b - mean_right) ** 2 for b in rank_right)
    if variance_left <= 0 or variance_right <= 0:
        return None
    return covariance / (variance_left ** 0.5 * variance_right ** 0.5)


def diagnostics(records: List[Dict[str, Any]]) -> Tuple[Optional[float], Optional[float]]:
    pairs = [(item["predicted_ms"], item["service_ms"]) for item in records
             if item["predicted_ms"] is not None]
    if not pairs:
        return None, None
    mae = fmean(abs(predicted - service) for predicted, service in pairs)
    rho = spearman([predicted for predicted, _ in pairs], [service for _, service in pairs])
    return round(mae, 3), (round(rho, 4) if rho is not None else None)


def regression(trace_name: str, trace, size: int, seeds: int, capacity: int) -> Dict[str, Any]:
    archived: Dict[Tuple[int, float, str], Dict[str, str]] = {}
    with ARCHIVED[trace_name].open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            archived[(int(row["seed"]), float(row["utilization"]), row["policy"])] = row
    checked = 0
    required_max = 0.0
    other_max = 0.0
    other_worst: Optional[Tuple[int, float, str, str]] = None
    missing: List[Tuple[int, float, str]] = []
    for utilization in UTILIZATIONS:
        for seed in range(seeds):
            requests, rate = make_scenario(trace, seed, size, utilization, capacity)
            for policy in POLICIES:
                key = (seed, utilization, policy)
                row = archived.get(key)
                if row is None:
                    missing.append(key)
                    continue
                values = dict(replay(requests, policy, capacity))
                values["arrival_rps"] = round(rate, 4)
                checked += 1
                for column in REQUIRED_COLUMNS:
                    required_max = max(required_max, abs(values[column] - float(row[column])))
                for column, value in values.items():
                    if column in REQUIRED_COLUMNS or column not in row:
                        continue
                    difference = abs(float(value) - float(row[column]))
                    if difference > other_max:
                        other_max = difference
                        other_worst = (seed, utilization, policy, column)
    return {
        "trace": trace_name,
        "rows_checked": checked,
        "missing_rows": len(missing),
        "required_columns": list(REQUIRED_COLUMNS),
        "required_max_abs_diff": required_max,
        "other_max_abs_diff": other_max,
        "other_worst": other_worst,
        "passed": not missing and required_max <= REGRESSION_TOLERANCE,
    }


def verify_tier_independence(scenarios, capacity: int) -> Dict[str, Any]:
    checked = 0
    mismatches = []
    for trace_name, utilization, seed, requests in scenarios:
        for policy in TIER_INDEPENDENT:
            base = replay(with_mode(requests, "flat", trace_name, seed), policy, capacity)
            for mode in MODES[1:]:
                other = replay(with_mode(requests, mode, trace_name, seed), policy, capacity)
                checked += 1
                if other != base:
                    mismatches.append([trace_name, utilization, seed, policy, mode])
    return {"comparisons": checked, "mismatches": mismatches, "passed": not mismatches}


def _ratio_table(runs: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str], List[float]]:
    fifo = {(row["trace"], row["utilization"], row["seed"]): row["mean_response_s"]
            for row in runs if row["policy"] == "fifo"}
    table: Dict[Tuple[str, float, str, str], List[float]] = {}
    for row in runs:
        if row["policy"] == "fifo":
            continue
        key = (row["trace"], row["utilization"], row["policy"], row["mode"])
        table.setdefault(key, []).append(row["mean_response_s"] / fifo[(row["trace"], row["utilization"], row["seed"])])
    return table


def _metric_table(runs: List[Dict[str, Any]], column: str) -> Dict[Tuple[str, float, str, str], List[float]]:
    table: Dict[Tuple[str, float, str, str], List[float]] = {}
    for row in runs:
        table.setdefault((row["trace"], row["utilization"], row["policy"], row["mode"]), []).append(row[column])
    return table


def summarize(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    ratios = _ratio_table(runs)
    mean_ratio = {key: fmean(values) for key, values in ratios.items()}
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    share_rows = []
    direction: Dict[Tuple[str, float, str], int] = {}
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            oracle_key = (trace_name, utilization, "oracle_shortest", "tier_independent")
            flat_key = (trace_name, utilization, policy, "flat")
            oracle_ratio = mean_ratio[oracle_key]
            flat_ratio = mean_ratio[flat_key]
            denominator = flat_ratio - oracle_ratio
            for mode in MODES[1:]:
                mode_key = (trace_name, utilization, policy, mode)
                mode_ratio = mean_ratio[mode_key]
                share = (flat_ratio - mode_ratio) / denominator if denominator > 0 else None
                per_seed = []
                for index in range(len(ratios[flat_key])):
                    seed_denominator = ratios[flat_key][index] - ratios[oracle_key][index]
                    per_seed.append(
                        (ratios[flat_key][index] - ratios[mode_key][index]) / seed_denominator
                        if seed_denominator > 0 else None
                    )
                better = sum(1 for index in range(len(ratios[flat_key]))
                             if ratios[mode_key][index] < ratios[flat_key][index])
                if mode == "tiered":
                    direction[(trace_name, utilization, policy)] = better
                share_rows.append({
                    "trace": trace_name,
                    "utilization": utilization,
                    "policy": policy,
                    "mode": mode,
                    "flat_ratio": round(flat_ratio, 4),
                    "mode_ratio": round(mode_ratio, 4),
                    "oracle_ratio": round(oracle_ratio, 4),
                    "share": round(share, 4) if share is not None else None,
                    "share_seed_median": round(median([value for value in per_seed if value is not None]), 4)
                    if any(value is not None for value in per_seed) else None,
                    "seeds_better_than_flat": better,
                    "seeds": len(ratios[flat_key]),
                })
    return {"mean_ratio": {"|".join(map(str, key)): round(value, 4) for key, value in mean_ratio.items()},
            "share_rows": share_rows,
            "direction": {"|".join(map(str, key)): value for key, value in direction.items()}}


def verdicts(runs: List[Dict[str, Any]], summary: Dict[str, Any]) -> Dict[str, Any]:
    share_rows = summary["share_rows"]
    result: Dict[str, Any] = {}
    h14_1 = []
    for trace_name in sorted({row["trace"] for row in runs}):
        for policy in TIER_POLICIES:
            gaps = []
            for utilization in UTILIZATIONS:
                flat = next(row for row in share_rows if row["trace"] == trace_name
                            and row["utilization"] == utilization and row["policy"] == policy
                            and row["mode"] == "tiered")
                gaps.append({"utilization": utilization,
                             "gap": round(flat["flat_ratio"] - flat["mode_ratio"], 4)})
            values = [item["gap"] for item in gaps]
            h14_1.append({
                "trace": trace_name,
                "policy": policy,
                "gaps": gaps,
                "all_tiered_better": all(value > 0 for value in values),
                "gap_grows_with_rho": all(b >= a for a, b in zip(values, values[1:])),
            })
    result["H14.1"] = h14_1

    h14_2 = []
    for policy in TIER_POLICIES:
        cells = [row for row in share_rows if row["policy"] == policy and row["mode"] == "tiered"
                 and row["utilization"] in (1.0, 1.5)]
        h14_2.append({
            "policy": policy,
            "cells": [{"trace": row["trace"], "utilization": row["utilization"],
                       "share": row["share"], "seeds_better_than_flat": row["seeds_better_than_flat"]}
                      for row in cells],
            "all_cells_ge_0.5": all(row["share"] is not None and row["share"] >= 0.5 for row in cells),
            "all_cells_direction_ge_threshold": all(
                row["seeds_better_than_flat"] >= DIRECTION_THRESHOLD for row in cells),
        })
    result["H14.2"] = h14_2

    h14_3 = []
    for trace_name in sorted({row["trace"] for row in runs}):
        for policy in TIER_POLICIES:
            for utilization in UTILIZATIONS:
                tiered = next(row for row in share_rows if row["trace"] == trace_name
                              and row["utilization"] == utilization and row["policy"] == policy
                              and row["mode"] == "tiered")
                noisy = next(row for row in share_rows if row["trace"] == trace_name
                             and row["utilization"] == utilization and row["policy"] == policy
                             and row["mode"] == "tiered_noisy_1.0")
                h14_3.append({
                    "trace": trace_name, "policy": policy, "utilization": utilization,
                    "share_tiered": tiered["share"], "share_noisy_1.0": noisy["share"],
                    "noisy_below_tiered": (noisy["share"] is not None and tiered["share"] is not None
                                           and noisy["share"] < tiered["share"]),
                    "noisy_above_flat": noisy["share"] is not None and noisy["share"] > 0,
                })
    result["H14.3"] = h14_3

    waits = _metric_table(runs, "long_p99_wait_s")
    jains = _metric_table(runs, "jain_slowdown")
    h14_4 = []
    for trace_name in sorted({row["trace"] for row in runs}):
        for utilization in UTILIZATIONS:
            fifo_wait = fmean(waits[(trace_name, utilization, "fifo", "tier_independent")])
            fifo_jain = fmean(jains[(trace_name, utilization, "fifo", "tier_independent")])
            tiered_wait = fmean(waits[(trace_name, utilization, "shortest", "tiered")])
            tiered_jain = fmean(jains[(trace_name, utilization, "shortest", "tiered")])
            h14_4.append({
                "trace": trace_name, "utilization": utilization,
                "fifo_long_p99_wait_s": round(fifo_wait, 4),
                "tiered_shortest_long_p99_wait_s": round(tiered_wait, 4),
                "long_p99_ratio": round(tiered_wait / fifo_wait, 4) if fifo_wait > 0 else None,
                "fifo_jain": round(fifo_jain, 4),
                "tiered_shortest_jain": round(tiered_jain, 4),
                "jain_delta": round(tiered_jain - fifo_jain, 4),
                "tail_worse_than_fifo": tiered_wait > fifo_wait,
                "fairness_worse_than_fifo": tiered_jain < fifo_jain,
            })
    result["H14.4"] = h14_4
    return result


def render(summary: Dict[str, Any]) -> str:
    lines = ["# E14 trace 上的档位信息：oracle 差距里有多少是准入可见的", ""]
    lines.append("预注册：`docs-4v4/results-v2/PREREG_v2.md` §E14（含运行前修订）。")
    lines.append("口径：只改 `Request.query.max_new_tokens`，其余与 5.4 完全一致；纯虚拟时间、确定性。")
    lines.append("")
    lines.append("## 一、回归校验（flat 模式 vs 已归档逐种子结果）")
    lines.append("")
    for item in summary["regression"]:
        lines.append(
            f"- `{item['trace']}`：比对 {item['rows_checked']} 行、缺失 {item['missing_rows']} 行；"
            f"`mean_response_s` / `p95_response_s` 最大绝对差 {item['required_max_abs_diff']:.3e}"
            f"（容差 {REGRESSION_TOLERANCE:.0e}），其余数值列最大绝对差 {item['other_max_abs_diff']:.3e}"
            f"（最差 {item['other_worst']}）；通过={item['passed']}"
        )
    lines.append("")
    independence = summary["tier_independence"]
    lines.append(
        f"- 档位无关性验证：`fifo` / `oracle_shortest` 在 4 个档位模式下逐位相同，"
        f"比对 {independence['comparisons']} 次，不一致 {len(independence['mismatches'])} 次。"
    )
    lines.append("")
    lines.append(f"## 二、预测器诊断（派发时刻预测值 vs 实测服务时间，{summary['design']['seeds']} 种子均值）")
    lines.append("")
    lines.append("| trace | ρ | 策略 | 模式 | MAE(ms) | Spearman |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for row in summary["predictor"]:
        lines.append(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['mode']} | "
                     f"{row['pred_mae_ms']} | {row['pred_spearman']} |")
    lines.append("")
    lines.append("## 三、平均响应比（对同种子 FIFO）与可达份额")
    lines.append("")
    lines.append("| trace | ρ | 策略 | 模式 | flat 比 | 该模式比 | oracle 比 | 可达份额 | 逐种子份额中位 | 优于 flat 的种子数 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["share_rows"]:
        lines.append(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['mode']} | "
                     f"{row['flat_ratio']} | {row['mode_ratio']} | {row['oracle_ratio']} | {row['share']} | "
                     f"{row['share_seed_median']} | {row['seeds_better_than_flat']}/{row['seeds']} |")
    lines.append("")
    lines.append("## 四、假设判定")
    lines.append("")
    for item in summary["verdicts"]["H14.1"]:
        gaps = "、".join(f"ρ={entry['utilization']}: {entry['gap']}" for entry in item["gaps"])
        lines.append(f"- H14.1（探索性）`{item['trace']}` / `{item['policy']}`：flat−tiered 的均值比差 {gaps}；"
                     f"全部 tiered 更优={item['all_tiered_better']}，"
                     f"差距随 ρ 单调增大={item['gap_grows_with_rho']}。")
    for item in summary["verdicts"]["H14.2"]:
        cells = "、".join(f"{cell['trace']}@ρ={cell['utilization']}: {cell['share']}"
                          f"（{cell['seeds_better_than_flat']}/10）" for cell in item["cells"])
        lines.append(f"- H14.2（验证性）`{item['policy']}`：{cells}；4 格全部 ≥0.5={item['all_cells_ge_0.5']}，"
                     f"4 格方向一致性全部 ≥{DIRECTION_THRESHOLD}/10={item['all_cells_direction_ge_threshold']}。")
    for item in summary["verdicts"]["H14.3"]:
        lines.append(f"- H14.3（探索性）`{item['trace']}` / `{item['policy']}` / ρ={item['utilization']}："
                     f"份额 tiered={item['share_tiered']}、tiered_noisy_1.0={item['share_noisy_1.0']}；"
                     f"低于 tiered={item['noisy_below_tiered']}，高于 flat={item['noisy_above_flat']}。")
    for item in summary["verdicts"]["H14.4"]:
        lines.append(f"- H14.4（探索性）`{item['trace']}` / ρ={item['utilization']}：tiered 最短优先的长请求 P99 排队 "
                     f"{item['tiered_shortest_long_p99_wait_s']} s 对 FIFO {item['fifo_long_p99_wait_s']} s"
                     f"（比 {item['long_p99_ratio']}），Jain {item['tiered_shortest_jain']} 对 "
                     f"{item['fifo_jain']}（差 {item['jain_delta']}）；尾部劣于 FIFO={item['tail_worse_than_fifo']}，"
                     f"公平性劣于 FIFO={item['fairness_worse_than_fifo']}。")
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/trace-tier"))
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()

    traces = {name: read_trace(path) for name, path in TRACES.items()}
    regression_results = []
    for name, trace in traces.items():
        result = regression(name, trace, args.requests, args.seeds, args.capacity)
        regression_results.append(result)
        print(f"[e14] regression {name}: passed={result['passed']} "
              f"rows={result['rows_checked']} required_max={result['required_max_abs_diff']:.3e} "
              f"other_max={result['other_max_abs_diff']:.3e}")
    if not all(item["passed"] for item in regression_results):
        raise SystemExit("[e14] 回归校验未通过，中止（未写出任何矩阵结果）")

    scenarios = []
    for name, trace in traces.items():
        for utilization in UTILIZATIONS:
            for seed in range(args.seeds):
                requests, rate = make_scenario(trace, seed, args.requests, utilization, args.capacity)
                scenarios.append((name, utilization, seed, requests, rate))

    independence = verify_tier_independence(
        [(name, utilization, seed, requests) for name, utilization, seed, requests, _ in scenarios],
        args.capacity,
    )
    print(f"[e14] tier independence: comparisons={independence['comparisons']} "
          f"mismatches={len(independence['mismatches'])}")

    args.out.mkdir(parents=True, exist_ok=True)
    requests_path = args.out / "requests.csv"
    runs: List[Dict[str, Any]] = []
    with requests_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(REQUEST_FIELDS)
        for name, utilization, seed, requests, rate in scenarios:
            for policy in TIER_INDEPENDENT:
                records: List[Dict[str, Any]] = []
                metrics = replay(requests, policy, args.capacity, records=records)
                mae, rho = diagnostics(records)
                runs.append({
                    "trace": name, "seed": seed, "utilization": utilization,
                    "arrival_rps": round(rate, 4), "capacity": args.capacity,
                    "policy": policy, "mode": "tier_independent",
                    "predictor_kind": PREDICTOR_KIND[policy],
                    "pred_mae_ms": mae, "pred_spearman": rho, **metrics,
                })
                _write_requests(writer, name, utilization, seed, policy, "tier_independent", records)
            for mode in MODES:
                mode_requests = with_mode(requests, mode, name, seed)
                for policy in TIER_POLICIES:
                    records = []
                    metrics = replay(mode_requests, policy, args.capacity, records=records)
                    mae, rho = diagnostics(records)
                    runs.append({
                        "trace": name, "seed": seed, "utilization": utilization,
                        "arrival_rps": round(rate, 4), "capacity": args.capacity,
                        "policy": policy, "mode": mode,
                        "predictor_kind": "duration",
                        "pred_mae_ms": mae, "pred_spearman": rho, **metrics,
                    })
                    _write_requests(writer, name, utilization, seed, policy, mode, records)

    runs_path = args.out / "runs.csv"
    with runs_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)

    summary = summarize(runs)
    predictor_rows = []
    grouped: Dict[Tuple[str, float, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] != "duration":
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["mode"]), []).append(row)
    for key in sorted(grouped):
        rows = grouped[key]
        mae_values = [item["pred_mae_ms"] for item in rows if item["pred_mae_ms"] is not None]
        rho_values = [item["pred_spearman"] for item in rows if item["pred_spearman"] is not None]
        predictor_rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "mode": key[3],
            "pred_mae_ms": round(fmean(mae_values), 3) if mae_values else None,
            "pred_spearman": round(fmean(rho_values), 4) if rho_values else None,
            "runs_with_diagnostics": len(mae_values),
        })
    summary["predictor"] = predictor_rows
    summary["regression"] = regression_results
    summary["tier_independence"] = independence
    summary["verdicts"] = verdicts(runs, summary)
    summary["design"] = {
        "traces": sorted(traces), "utilizations": list(UTILIZATIONS), "seeds": args.seeds,
        "requests_per_run": args.requests, "capacity": args.capacity,
        "modes": list(MODES), "tier_policies": list(TIER_POLICIES),
        "tier_independent_policies": list(TIER_INDEPENDENT),
        "runs": len(runs), "request_rows": len(runs) * args.requests,
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "summary.md").write_text(render(summary), encoding="utf-8")
    print(f"[e14] runs={len(runs)} request_rows={len(runs) * args.requests} -> {args.out}")
    return 0


def _write_requests(writer, trace_name, utilization, seed, policy, mode, records) -> None:
    for record in records:
        writer.writerow([
            trace_name, utilization, seed, policy, mode, record["index"],
            round(record["arrival"], 4), round(record["wait"], 4), round(record["response"], 4),
            round(record["service_ms"], 3),
            "" if record["predicted_ms"] is None else round(record["predicted_ms"], 3),
            record["max_new_tokens"],
        ])


if __name__ == "__main__":
    raise SystemExit(main())
