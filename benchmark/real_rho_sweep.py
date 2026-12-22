"""E10：过载放大机制随利用率的扫描（离线、确定性，不发起网络调用）。

`AUDIT_v2.md` §L9 发现过载 + C=1 会把 5% 的服务时间总量波动放大成 42% 的响应均值波动
（实测 8.30×，公式 `S_total / (2 × 响应均值)` 预测 8.28），并据此把真实 API 结论限定在
ρ > 1、C = 1 的区间。本模块用 v3 已冻结的真实服务时间向量，把到达时间轴按比例缩放，
在同一批真实服务时间上扫描利用率，直接测出放大倍数随 ρ 的变化。

假设与判定标准在运行前写定于 `docs-4v4/results-v2/PREREG_v2.md` 的 E10 节。
输出（默认 `docs-4v4/results-v2/real-v3-rho/`）：
  rho_sweep_runs.csv / rho_sweep_amplification.csv / rho_sweep.json / rho_sweep.md
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Tuple

from scipy import stats

from .real_replay import (
    METRIC_COLUMNS,
    POLICIES,
    build_requests,
    calibration_for,
    load_run,
    replay_policy,
    simulate,
    verdict,
)

DEFAULT_ROOT = Path("docs-4v4/results-v2/real-v3")
DEFAULT_OUT = Path("docs-4v4/results-v2/real-v3-rho")
DEFAULT_RUNS = [
    "seed0/fifo",
    "seed0/hrrn_sliding",
    "seed0/hrrn_calibrated",
    "seed0/shortest_calibrated",
    "seed1/fifo",
    "seed1/hrrn_sliding",
    "seed1/hrrn_calibrated",
    "seed1/shortest_calibrated",
]
RHO_GRID = [0.50, 0.60, 0.70, 0.80, 0.90, 0.95, 1.00, 1.05, 1.10, 1.20]
TRACKED_POLICIES = ["hrrn_calibrated", "ratio_1", "oracle_shortest", "shortest_calibrated"]

RUN_COLUMNS = [
    "group", "rho_target", "realization", "policy", "k", "rho_actual",
    "service_total_s", "arrival_span_s",
] + list(METRIC_COLUMNS)

AMP_COLUMNS = [
    "group", "rho_target", "k", "n", "service_total_range_pct", "fifo_response_min",
    "fifo_response_max", "fifo_response_mean", "fifo_response_range_pct", "amplification",
    "formula_prediction", "formula_rel_dev_pct", "rho_actual_min", "rho_actual_max",
]

MECH_COLUMNS = [
    "group", "rho_target", "n", "waiting_fraction", "busy_runs",
    "amplification", "amp_first_order", "amp_first_order_range",
    "rel_dev_first_order_pct", "rel_dev_range_pct",
    "max_pred_response_rel_err_pct", "formula_prediction", "formula_rel_dev_pct",
]


def _fifo_geometry(requests: List[Any], capacity: int) -> Dict[str, Any]:
    """FIFO 下的一阶敏感度系数 c_i = ∂R/∂s_i 与忙期结构。

    第 i 个请求的服务时间推迟 δ，会原样传给同一忙期内所有后续请求，直到下一个
    排空点（start == arrival）为止，因此 c_i = (下一个排空点下标 − i) / n。
    """
    starts, ends, _, _ = simulate(requests, capacity, lambda waiting, now: 0, None)
    ordered = sorted(requests, key=lambda request: request.arrival)
    total = len(ordered)
    waits = [starts[request.index] - request.arrival for request in ordered]
    next_reset = [total] * total
    cursor = total
    for position in range(total - 1, -1, -1):
        next_reset[position] = cursor
        if waits[position] <= 0.0:
            cursor = position
    return {
        "coefficients": [(next_reset[position] - position) / total for position in range(total)],
        "services": [request.service for request in ordered],
        "waiting_fraction": sum(1 for wait in waits if wait > 0.0) / total,
        "busy_runs": sum(1 for wait in waits if wait <= 0.0),
        "response_mean_s": fmean(ends[request.index] - request.arrival for request in ordered),
    }


def _scale(requests: List[Any], k: float, origin: float) -> None:
    for request in requests:
        request.arrival = (request.arrival - origin) * k + origin
        request._scheduler_enqueue_monotonic = request.arrival


def _block_span(run_requests: List[List[Any]]) -> Tuple[float, float]:
    arrivals = [request.arrival for requests in run_requests for request in requests]
    return min(arrivals), max(arrivals)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--runs", nargs="*", default=DEFAULT_RUNS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--capacity", type=int, default=1)
    parser.add_argument(
        "--calibration-root", type=Path, default=Path("docs-4v4/results-v2/real")
    )
    parser.add_argument("--rho", nargs="*", type=float, default=RHO_GRID)
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)

    runs = [load_run(args.root / name, name) for name in args.runs]
    groups: Dict[str, List[Any]] = {}
    for run in runs:
        groups.setdefault(run.scenario_sha[:12], []).append(run)

    run_rows: List[Dict[str, Any]] = []
    amp_rows: List[Dict[str, Any]] = []
    mech_rows: List[Dict[str, Any]] = []
    verdict_rows: List[Dict[str, Any]] = []

    for group, members in sorted(groups.items()):
        base_requests = [build_requests(run) for run in members]
        origin, tail = _block_span(base_requests)
        span = tail - origin
        service_totals = [sum(request.service for request in requests) for requests in base_requests]
        service_mean_total = fmean(service_totals)

        for rho_target in args.rho:
            k = service_mean_total / (rho_target * span)
            per_run: Dict[str, Dict[str, Dict[str, Any]]] = {}
            fifo_responses: List[float] = []
            actual_rhos: List[float] = []
            geometries: List[Dict[str, Any]] = []

            for run, requests in zip(members, base_requests):
                scaled = build_requests(run)
                _scale(scaled, k, origin)
                scaled_span = max(r.arrival for r in scaled) - min(r.arrival for r in scaled)
                service_total = sum(r.service for r in scaled)
                rho_actual = service_total / scaled_span
                actual_rhos.append(rho_actual)
                calibration = calibration_for(args.calibration_root, run.name, "frozen")
                per_policy: Dict[str, Dict[str, Any]] = {}
                for label, policy, predictor_mode, selection_params in POLICIES:
                    metrics = replay_policy(
                        scaled,
                        args.capacity,
                        policy,
                        predictor_mode,
                        selection_params,
                        calibration if predictor_mode == "calibrated" else None,
                    )
                    per_policy[label] = metrics
                    run_rows.append({
                        "group": group,
                        "rho_target": rho_target,
                        "realization": run.name,
                        "policy": label,
                        "k": round(k, 6),
                        "rho_actual": round(rho_actual, 4),
                        "service_total_s": round(service_total, 3),
                        "arrival_span_s": round(scaled_span, 3),
                        **{key: metrics.get(key) for key in METRIC_COLUMNS},
                    })
                per_run[run.name] = per_policy
                fifo_responses.append(per_policy["fifo"]["response_mean"])
                geometries.append(_fifo_geometry(scaled, args.capacity))

                reference = per_policy["fifo"]
                for label, metrics in per_policy.items():
                    if label == "fifo":
                        continue
                    result = verdict(metrics, reference)
                    verdict_rows.append({
                        "group": group,
                        "rho_target": rho_target,
                        "realization": run.name,
                        "policy": label,
                        **result,
                    })

            response_min = min(fifo_responses)
            response_max = max(fifo_responses)
            response_mean = fmean(fifo_responses)
            response_range_pct = (response_max - response_min) / response_mean * 100.0
            service_range_pct = (
                (max(service_totals) - min(service_totals)) / service_mean_total * 100.0
            )
            amplification = response_range_pct / service_range_pct if service_range_pct else None
            # 公式要求两者同单位：summarize() 的响应是毫秒，ReplayRequest.service 是秒。
            formula = service_mean_total * 1000.0 / (2.0 * response_mean)
            rel_dev = (
                (formula - amplification) / amplification * 100.0
                if amplification
                else None
            )
            amp_rows.append({
                "group": group,
                "rho_target": rho_target,
                "k": round(k, 6),
                "n": len(members),
                "service_total_range_pct": round(service_range_pct, 3),
                "fifo_response_min": round(response_min, 3),
                "fifo_response_max": round(response_max, 3),
                "fifo_response_mean": round(response_mean, 3),
                "fifo_response_range_pct": round(response_range_pct, 3),
                "amplification": round(amplification, 3) if amplification else None,
                "formula_prediction": round(formula, 3),
                "formula_rel_dev_pct": round(rel_dev, 2) if rel_dev is not None else None,
                "rho_actual_min": round(min(actual_rhos), 4),
                "rho_actual_max": round(max(actual_rhos), 4),
            })

            # E10b：按忙期截断的一阶敏感度（c_i = ∂R/∂s_i），解释 H10.1/H10.2 的失败。
            width = len(geometries[0]["coefficients"])
            mean_coefficients = [
                fmean(geometry["coefficients"][position] for geometry in geometries)
                for position in range(width)
            ]
            mean_services = [
                fmean(geometry["services"][position] for geometry in geometries)
                for position in range(width)
            ]
            response_mean_s = fmean(
                geometry["response_mean_s"] for geometry in geometries
            )
            weighted = sum(
                coefficient * service
                for coefficient, service in zip(mean_coefficients, mean_services)
            )
            amp_first_order = weighted / response_mean_s
            predicted = [
                response_mean_s
                + sum(
                    coefficient * (geometry["services"][position] - mean_services[position])
                    for position, coefficient in enumerate(mean_coefficients)
                )
                for geometry in geometries
            ]
            predicted_range_pct = (
                (max(predicted) - min(predicted)) / fmean(predicted) * 100.0
            )
            amp_first_order_range = (
                predicted_range_pct / service_range_pct if service_range_pct else None
            )
            response_rel_err = [
                abs(value - geometry["response_mean_s"]) / geometry["response_mean_s"] * 100.0
                for value, geometry in zip(predicted, geometries)
            ]
            mech_rows.append({
                "group": group,
                "rho_target": rho_target,
                "n": len(members),
                "waiting_fraction": round(
                    fmean(geometry["waiting_fraction"] for geometry in geometries), 4
                ),
                "busy_runs": round(
                    fmean(geometry["busy_runs"] for geometry in geometries), 2
                ),
                "amplification": round(amplification, 3) if amplification else None,
                "amp_first_order": round(amp_first_order, 3),
                "amp_first_order_range": (
                    round(amp_first_order_range, 3) if amp_first_order_range else None
                ),
                "rel_dev_first_order_pct": (
                    round((amp_first_order - amplification) / amplification * 100.0, 2)
                    if amplification
                    else None
                ),
                "rel_dev_range_pct": (
                    round(
                        (amp_first_order_range - amplification) / amplification * 100.0, 2
                    )
                    if amplification and amp_first_order_range
                    else None
                ),
                "max_pred_response_rel_err_pct": round(max(response_rel_err), 3),
                "formula_prediction": round(formula, 3),
                "formula_rel_dev_pct": round(rel_dev, 2) if rel_dev is not None else None,
            })

    def write_csv(path: Path, columns: List[str], rows: List[Dict[str, Any]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    write_csv(args.out / "rho_sweep_runs.csv", RUN_COLUMNS, run_rows)
    write_csv(args.out / "rho_sweep_amplification.csv", AMP_COLUMNS, amp_rows)
    write_csv(args.out / "rho_sweep_mechanism.csv", MECH_COLUMNS, mech_rows)

    # H10.1：放大倍数随 ρ 的单调性（按块分别计算，再给出池化结果）
    per_group_spearman: Dict[str, Dict[str, float]] = {}
    pooled_rho: List[float] = []
    pooled_amp: List[float] = []
    for group in sorted({row["group"] for row in amp_rows}):
        rows = sorted(
            (row for row in amp_rows if row["group"] == group),
            key=lambda row: row["rho_target"],
        )
        xs = [row["rho_target"] for row in rows]
        ys = [row["amplification"] for row in rows if row["amplification"] is not None]
        if len(ys) == len(xs) and len(set(xs)) > 2:
            coef, p_value = stats.spearmanr(xs, ys)
            per_group_spearman[group] = {"rho": float(coef), "p": float(p_value)}
        pooled_rho.extend(xs)
        pooled_amp.extend(ys)
    pooled = {}
    if len(pooled_rho) > 2:
        coef, p_value = stats.spearmanr(pooled_rho, pooled_amp)
        pooled = {"rho": float(coef), "p": float(p_value)}

    low = [row for row in amp_rows if abs(row["rho_target"] - 0.50) < 1e-9]
    h10_1 = {
        "spearman_per_group": per_group_spearman,
        "spearman_pooled": pooled,
        "amplification_at_0.50": [row["amplification"] for row in low],
        "pass": bool(
            all(info["rho"] >= 0.8 for info in per_group_spearman.values())
            and per_group_spearman
            and all(value <= 1.5 for value in [row["amplification"] for row in low])
        ),
    }

    high = [row for row in amp_rows if row["rho_target"] >= 1.05]
    low_band = [row for row in amp_rows if row["rho_target"] <= 0.90]
    h10_2 = {
        "high_band_max_abs_rel_dev_pct": max(
            (abs(row["formula_rel_dev_pct"]) for row in high), default=None
        ),
        "low_band_min_abs_rel_dev_pct": min(
            (abs(row["formula_rel_dev_pct"]) for row in low_band), default=None
        ),
        "pass": bool(
            high
            and low_band
            and all(abs(row["formula_rel_dev_pct"]) <= 25.0 for row in high)
            and all(abs(row["formula_rel_dev_pct"]) > 25.0 for row in low_band)
        ),
    }

    def mean_ratios(policy: str, rho_target: float) -> List[float]:
        return [
            row["mean_ratio"]
            for row in verdict_rows
            if row["policy"] == policy
            and abs(row["rho_target"] - rho_target) < 1e-9
            and row["mean_ratio"] is not None
        ]

    h10_3 = {"by_rho": {}, "pass": True}
    ratio_points: List[float] = []
    for rho_target in args.rho:
        values = mean_ratios("hrrn_calibrated", rho_target)
        mean_value = fmean(values) if values else None
        h10_3["by_rho"][f"{rho_target:.2f}"] = {
            "mean_ratio_mean": round(mean_value, 4) if mean_value is not None else None,
            "mean_ratio_min": round(min(values), 4) if values else None,
            "mean_ratio_max": round(max(values), 4) if values else None,
            "n": len(values),
        }
        if mean_value is not None:
            ratio_points.append(mean_value)
    monotonic = all(
        later <= earlier + 1e-9
        for earlier, later in zip(ratio_points, ratio_points[1:])
    )
    at_low = mean_ratios("hrrn_calibrated", 0.50)
    h10_3["monotonic_non_increasing"] = monotonic
    h10_3["all_above_0.97_at_0.50"] = bool(at_low) and all(value > 0.97 for value in at_low)
    h10_3["pass"] = bool(monotonic and h10_3["all_above_0.97_at_0.50"])

    h10_4 = {"by_rho": {}}
    for rho_target in args.rho:
        entry: Dict[str, Any] = {}
        for policy in TRACKED_POLICIES:
            rows = [
                row
                for row in verdict_rows
                if row["policy"] == policy and abs(row["rho_target"] - rho_target) < 1e-9
            ]
            entry[policy] = {
                "strict_wins": sum(
                    1 for row in rows if row["verdict"] == "strict_win_over_fifo"
                ),
                "n": len(rows),
            }
        h10_4["by_rho"][f"{rho_target:.2f}"] = entry

    # H10.5：一阶截断敏感度能否在全部格点上复现实测放大。
    rel_devs = [
        abs(row["rel_dev_range_pct"])
        for row in mech_rows
        if row["rel_dev_range_pct"] is not None
    ]
    worst = max(mech_rows, key=lambda row: abs(row["rel_dev_range_pct"] or 0.0))
    h10_5 = {
        "cells": len(rel_devs),
        "max_abs_rel_dev_pct": round(max(rel_devs), 2) if rel_devs else None,
        "worst_cell": {
            "group": worst["group"],
            "rho_target": worst["rho_target"],
            "rel_dev_range_pct": worst["rel_dev_range_pct"],
        },
        "pass": bool(rel_devs) and all(value <= 15.0 for value in rel_devs),
    }

    # H10.6：一阶放大对 ρ* 单峰，且两端都回到峰值的 0.6 倍以内。
    h10_6: Dict[str, Any] = {"per_group": {}}
    for group in sorted({row["group"] for row in mech_rows}):
        rows = sorted(
            (row for row in mech_rows if row["group"] == group),
            key=lambda row: row["rho_target"],
        )
        values = [row["amp_first_order"] for row in rows]
        peak_index = max(range(len(values)), key=lambda index: values[index])
        peak = values[peak_index]
        peak_rho = rows[peak_index]["rho_target"]
        low_end = values[0]
        high_end = values[-1]
        h10_6["per_group"][group] = {
            "peak_rho": peak_rho,
            "peak": round(peak, 3),
            "low_end": round(low_end, 3),
            "high_end": round(high_end, 3),
            "low_ratio": round(low_end / peak, 3),
            "high_ratio": round(high_end / peak, 3),
            "peak_in_band": bool(0.90 - 1e-9 <= peak_rho <= 1.10 + 1e-9),
            "ends_below_0.6": bool(low_end <= 0.6 * peak and high_end <= 0.6 * peak),
        }
    h10_6["pass"] = bool(
        h10_6["per_group"]
        and all(
            info["peak_in_band"] and info["ends_below_0.6"]
            for info in h10_6["per_group"].values()
        )
    )

    summary = {
        "root": str(args.root),
        "calibration_root": str(args.calibration_root),
        "capacity": args.capacity,
        "rho_grid": args.rho,
        "groups": sorted({row["group"] for row in amp_rows}),
        "amplification": amp_rows,
        "mechanism": mech_rows,
        "H10.1": h10_1,
        "H10.2": h10_2,
        "H10.3": h10_3,
        "H10.4": h10_4,
        "H10.5": h10_5,
        "H10.6": h10_6,
    }
    (args.out / "rho_sweep.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# E10 过载放大机制随利用率的扫描（离线，真实服务时间向量）")
    lines.append("")
    lines.append(f"- 服务实现根目录：`{args.root}`；标定来源：`{args.calibration_root}`（`frozen`）；C={args.capacity}")
    lines.append("- 到达时间轴按 `k = S̄_total / (ρ* × span)` 统一缩放，同一种子块内 4 份实现共享相同到达时刻")
    lines.append("- 假设与判定标准在运行前写定（`PREREG_v2.md` E10 节）")
    lines.append("")
    lines.append("## 放大倍数 vs 目标利用率")
    lines.append("")
    lines.append("| 场景 | ρ* | k | ρ 实际 min~max | S_total 极差 % | FIFO 响应 min | max | 均值 | 响应极差 % | 放大倍数 | 公式预测 | 公式相对偏差 % |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in sorted(amp_rows, key=lambda item: (item["group"], item["rho_target"])):
        lines.append(
            f"| {row['group']} | {row['rho_target']:.2f} | {row['k']:.3f} | "
            f"{row['rho_actual_min']:.3f}~{row['rho_actual_max']:.3f} | "
            f"{row['service_total_range_pct']:.2f} | {row['fifo_response_min']:.1f} | "
            f"{row['fifo_response_max']:.1f} | {row['fifo_response_mean']:.1f} | "
            f"{row['fifo_response_range_pct']:.2f} | {row['amplification']} | "
            f"{row['formula_prediction']:.2f} | {row['formula_rel_dev_pct']:.1f} |"
        )
    lines.append("")
    lines.append("## H10.1 放大倍数随 ρ 增大而增大（验证性）")
    lines.append("")
    for group, info in sorted(per_group_spearman.items()):
        lines.append(f"- {group}：Spearman ρ(ρ*, 放大) = {info['rho']:.3f}，p = {info['p']:.4g}")
    if pooled:
        lines.append(f"- 池化：ρ = {pooled['rho']:.3f}，p = {pooled['p']:.4g}")
    lines.append(
        f"- ρ* = 0.50 处的放大倍数：{h10_1['amplification_at_0.50']}（阈值 ≤ 1.5）"
    )
    lines.append(f"- 判定：{'通过' if h10_1['pass'] else '不通过'}")
    lines.append("")
    lines.append("## H10.2 公式 `S̄_total / (2 × 响应均值)` 的适用范围（验证性）")
    lines.append("")
    lines.append(
        f"- ρ* ≥ 1.05：|公式相对偏差| 最大 {h10_2['high_band_max_abs_rel_dev_pct']:.1f}%"
        "（阈值 ≤ 25%）"
    )
    lines.append(
        f"- ρ* ≤ 0.90：|公式相对偏差| 最小 {h10_2['low_band_min_abs_rel_dev_pct']:.1f}%"
        "（阈值 > 25%）"
    )
    lines.append(f"- 判定：{'通过' if h10_2['pass'] else '不通过'}")
    lines.append("")
    lines.append("## H10.3 `hrrn_calibrated` 配对均值比随 ρ 的变化（探索性）")
    lines.append("")
    lines.append("| ρ* | 均值比均值 | min | max | n |")
    lines.append("| --- | --- | --- | --- | --- |")
    for rho_key, info in h10_3["by_rho"].items():
        lines.append(
            f"| {rho_key} | {info['mean_ratio_mean']} | {info['mean_ratio_min']} | "
            f"{info['mean_ratio_max']} | {info['n']} |"
        )
    lines.append("")
    lines.append(f"- 单调不增（随 ρ* 上升，均值比下降）：{h10_3['monotonic_non_increasing']}；ρ* = 0.50 全部 > 0.97：{h10_3['all_above_0.97_at_0.50']}")
    lines.append(f"- 判定：{'通过' if h10_3['pass'] else '不通过'}")
    lines.append("")
    lines.append("## H10.4 严格胜出数随 ρ 的变化（探索性）")
    lines.append("")
    header = "| ρ* | " + " | ".join(TRACKED_POLICIES) + " |"
    lines.append(header)
    lines.append("| --- | " + " | ".join("---" for _ in TRACKED_POLICIES) + " |")
    for rho_key, entry in h10_4["by_rho"].items():
        cells = [f"{entry[policy]['strict_wins']}/{entry[policy]['n']}" for policy in TRACKED_POLICIES]
        lines.append(f"| {rho_key} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## E10b 机制诊断：按忙期截断的一阶敏感度")
    lines.append("")
    lines.append(
        "放大倍数的一阶预测 = `(Σ_i c_i · s_i) / R`，`c_i = (下一个排空点 − i) / n` 是"
        "第 i 个请求服务时间扰动的传播系数（同一忙期内后续请求全部继承）。"
        "朴素公式 `S̄_total / (2R)` 等价于假设全程只有一个忙期。"
    )
    lines.append("")
    lines.append("| 场景 | ρ* | 等待占比 | 忙期数 | 实测放大 | 一阶(比例) | 一阶(极差) | 极差偏差 % | 朴素公式 | 朴素偏差 % | 响应重建最大误差 % |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in sorted(mech_rows, key=lambda item: (item["group"], item["rho_target"])):
        lines.append(
            f"| {row['group']} | {row['rho_target']:.2f} | {row['waiting_fraction']:.3f} | "
            f"{row['busy_runs']:.1f} | {row['amplification']} | {row['amp_first_order']} | "
            f"{row['amp_first_order_range']} | {row['rel_dev_range_pct']} | "
            f"{row['formula_prediction']:.2f} | {row['formula_rel_dev_pct']:.1f} | "
            f"{row['max_pred_response_rel_err_pct']:.2f} |"
        )
    lines.append("")
    lines.append("### H10.5 一阶截断敏感度复现实测放大（验证性）")
    lines.append("")
    lines.append(
        f"- 全部 {h10_5['cells']} 个（块, ρ*）格点上 |极差口径相对偏差| 最大 "
        f"{h10_5['max_abs_rel_dev_pct']}%（阈值 ≤ 15%）"
    )
    lines.append(
        f"- 最差格点：{h10_5['worst_cell']['group']} ρ* = {h10_5['worst_cell']['rho_target']:.2f}，"
        f"偏差 {h10_5['worst_cell']['rel_dev_range_pct']}%"
    )
    lines.append(f"- 判定：{'通过' if h10_5['pass'] else '不通过'}")
    lines.append("")
    lines.append("### H10.6 一阶放大对 ρ* 单峰（验证性）")
    lines.append("")
    for group, info in sorted(h10_6["per_group"].items()):
        lines.append(
            f"- {group}：峰值 ρ* = {info['peak_rho']:.2f}（{info['peak']}），"
            f"ρ* = 0.50 端 {info['low_end']}（峰值的 {info['low_ratio']} 倍）、"
            f"ρ* = 1.20 端 {info['high_end']}（峰值的 {info['high_ratio']} 倍）；"
            f"峰值落在 [0.90, 1.10]：{info['peak_in_band']}，两端 ≤ 0.6×峰值：{info['ends_below_0.6']}"
        )
    lines.append(f"- 判定：{'通过' if h10_6['pass'] else '不通过'}")
    lines.append("")
    (args.out / "rho_sweep.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[rho-sweep] 写入 {args.out}")
    for group, info in sorted(per_group_spearman.items()):
        print(f"[rho-sweep] {group} Spearman = {info['rho']:.3f} (p={info['p']:.4g})")
    print(f"[rho-sweep] H10.1 pass={h10_1['pass']}  H10.2 pass={h10_2['pass']}  H10.3 pass={h10_3['pass']}")
    print(f"[rho-sweep] H10.5 pass={h10_5['pass']}  H10.6 pass={h10_6['pass']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
