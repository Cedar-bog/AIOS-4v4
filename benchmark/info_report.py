"""E2 判定分析：按 PREREG_v2 的 H2.1–H2.4 输出判定表。

只读取已完成的 E2 输出（raw_runs.csv 与 requests.csv），不重新运行任何实验。
配对口径与 aggregate_v2 / experiments_info 一致：同一场景同一种子配对，
均值差用 t 分布临界值给出 95% CI。

另外做一项服务时间保真度扫描：合成后端按 planned_service_ms 睡眠，正常情况下
实测服务时间与计划值之比约为 1.004（P95 1.010）。个别运行会出现整批并发请求同时
被拖长 2~4.5 s 的进程级停顿，把该次运行的平均服务时间抬高 6%~81%。这类运行不是
策略效应，而是环境伪影；它同时改变了该次运行的排队过程，因此既不能当作"实现错误"
重跑（预注册只允许在事件缺失或通知次数异常时重跑），也不应悄悄剔除。
这里按预注册口径保留全部 300 次运行给出主判定，再给出剔除失真运行后的敏感性判定，
并把阈值与理由写在输出里。

输出：
  docs-4v4/results-v2/info/info_verdicts.json
  docs-4v4/results-v2/info/info_verdicts.md
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, median, stdev
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .aggregate_v2 import (
    T_CRITICAL,
    WIN_JAIN_DROP_TOLERANCE,
    WIN_LONG_P99_TOLERANCE,
    WIN_MEAN_IMPROVEMENT,
    WIN_P95_TOLERANCE,
)

DEFAULT_OUT = Path("docs-4v4/results-v2/info")

# 预注册的信息阶梯（低 → 高）。noisy_0.6 不在预注册的相邻比较里，只在表里列出。
INFO_LADDER = ["global_mean", "sliding", "calibrated", "noisy_1.0", "noisy_0.3", "oracle"]
ALL_PREDICTORS = ["global_mean", "sliding", "calibrated", "noisy_1.0", "noisy_0.6",
                  "noisy_0.3", "oracle"]
# 预注册写作 constant，实现为在线全局均值（benchmark/predictors.py 的 global_mean）。
# 它比真正的常数多了一点自适应信息，因此对 H2.2 的最低档是偏保守的替换。
PREDICTOR_LABEL = {
    "global_mean": "global_mean（预注册的 constant）",
    "sliding": "sliding",
    "calibrated": "calibrated",
    "noisy_1.0": "noisy σ=1.0",
    "noisy_0.6": "noisy σ=0.6",
    "noisy_0.3": "noisy σ=0.3",
    "oracle": "oracle",
}

# 运行级失真阈值：实测平均服务时间 / 计划平均服务时间。
FIDELITY_THRESHOLD = 1.05
# 单请求停顿判据：实测 / 计划 > 1.5 视为一次停顿事件。
STALL_REQUEST_RATIO = 1.5
# 劣化种子判据：平均响应比同种子 FIFO 高出 5% 以上。
DEGRADATION_THRESHOLD = 0.05


def _ci(values: Sequence[float]) -> Tuple[float, float, float]:
    n = len(values)
    mean = fmean(values)
    if n < 2:
        return mean, mean, mean
    critical = T_CRITICAL.get(n - 1, 1.96)
    half = critical * stdev(values) / (n ** 0.5)
    return mean, mean - half, mean + half


def _fmt_ci(mean: float, low: float, high: float, digits: int = 3) -> str:
    return f"{mean:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


def _verdict(mean_ratio: float, p95_ratio: float, long_ratio: float,
             jain: float, jain_ref: float) -> str:
    mean_gain = mean_ratio <= 1.0 - WIN_MEAN_IMPROVEMENT
    p95_ok = p95_ratio <= WIN_P95_TOLERANCE
    long_ok = long_ratio <= WIN_LONG_P99_TOLERANCE
    jain_ok = jain >= jain_ref - WIN_JAIN_DROP_TOLERANCE
    if mean_gain and p95_ok and long_ok and jain_ok:
        return "strict_win_over_fifo"
    if mean_gain:
        return "mean_oriented_conditional_win"
    if (mean_ratio <= 1.02 and p95_ok and long_ok and jain_ok
            and (p95_ratio < 0.98 or jain > jain_ref + 0.02)):
        return "tail_or_fairness_conditional_win"
    return "no_clean_win"


def _load_runs(root: Path) -> List[Dict[str, str]]:
    with (root / "raw_runs.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _load_fidelity(root: Path) -> Dict[str, Dict[str, Any]]:
    """按作业标签汇总实测服务时间与计划服务时间之比。"""
    planned: Dict[str, List[float]] = {}
    measured: Dict[str, List[float]] = {}
    with (root / "requests.csv").open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            key = record["key"]
            planned.setdefault(key, []).append(float(record["planned_service_ms"]))
            measured.setdefault(key, []).append(float(record["service_ms"]))
    fidelity: Dict[str, Dict[str, Any]] = {}
    for key, plans in planned.items():
        values = measured[key]
        ratios = [value / plan for value, plan in zip(values, plans) if plan > 0]
        fidelity[key] = {
            "key": key,
            "n_requests": len(plans),
            "planned_mean_ms": round(fmean(plans), 3),
            "service_mean_ms": round(fmean(values), 3),
            "service_over_planned": round(fmean(values) / fmean(plans), 4),
            "median_request_ratio": round(median(ratios), 4),
            "max_request_ratio": round(max(ratios), 3),
            "n_stalled_requests": sum(1 for ratio in ratios if ratio > STALL_REQUEST_RATIO),
            "flagged": fmean(values) / fmean(plans) > FIDELITY_THRESHOLD,
        }
    return fidelity


def _verdicts(rows: List[Dict[str, str]], excluded: Set[str]) -> Dict[str, Any]:
    index: Dict[Tuple[str, str, str, int], Dict[str, str]] = {}
    scenarios: List[str] = []
    policies: List[str] = []
    for row in rows:
        if row["key"] in excluded:
            continue
        seed = int(row["seed"])
        index[(row["scenario"], row["policy"], row["predictor"], seed)] = row
        if row["scenario"] not in scenarios:
            scenarios.append(row["scenario"])
        if row["policy"] != "fifo" and row["policy"] not in policies:
            policies.append(row["policy"])
    seeds = sorted({int(row["seed"]) for row in rows if row["key"] not in excluded})

    def get(scenario: str, policy: str, predictor: str, seed: int) -> Optional[Dict[str, str]]:
        return index.get((scenario, policy, predictor, seed))

    # ---- 信息质量（自变量）----
    accuracy: List[Dict[str, Any]] = []
    for scenario in scenarios:
        for policy in policies:
            for predictor in ALL_PREDICTORS:
                items = [row for seed in seeds if (row := get(scenario, policy, predictor, seed))]
                if not items:
                    continue
                mae = fmean(float(item["pred_mae"]) for item in items)
                service = fmean(float(item["service_mean"]) for item in items)
                spearman = fmean(float(item["pred_spearman"]) for item in items)
                accuracy.append({
                    "scenario": scenario, "policy": policy, "predictor": predictor,
                    "n_seeds": len(items),
                    "pred_mae_ms": round(mae, 3),
                    "service_mean_ms": round(service, 3),
                    "mae_over_service": round(mae / service, 4),
                    "pred_spearman": round(spearman, 4),
                })

    # ---- H2.1 ----
    h21_cells: List[Dict[str, Any]] = []
    pooled: List[float] = []
    for scenario in scenarios:
        for policy in policies:
            diffs = []
            calibrated_rows = []
            for seed in seeds:
                a = get(scenario, policy, "calibrated", seed)
                b = get(scenario, policy, "sliding", seed)
                if a is None or b is None:
                    continue
                diffs.append(float(a["pred_mae"]) - float(b["pred_mae"]))
                calibrated_rows.append(a)
            if not diffs:
                continue
            mean, low, high = _ci(diffs)
            pooled.extend(diffs)
            service = fmean(float(row["service_mean"]) for row in calibrated_rows)
            mae = fmean(float(row["pred_mae"]) for row in calibrated_rows)
            h21_cells.append({
                "scenario": scenario, "policy": policy, "n_seeds": len(diffs),
                "mae_diff_calibrated_minus_sliding": round(mean, 3),
                "ci_low": round(low, 3), "ci_high": round(high, 3),
                "calibrated_mae_ms": round(mae, 3),
                "service_mean_ms": round(service, 3),
                "mae_over_service": round(mae / service, 4),
                "below_sliding": mean < 0.0,
                "significantly_below": high < 0.0,
                "above_0p4_service": mae > 0.4 * service,
            })
    pooled_mean, pooled_low, pooled_high = _ci(pooled)
    h21 = {
        "cells": h21_cells,
        "pooled": {
            "n_pairs": len(pooled),
            "mae_diff_calibrated_minus_sliding": round(pooled_mean, 3),
            "ci_low": round(pooled_low, 3), "ci_high": round(pooled_high, 3),
        },
        "pass": bool(
            pooled_high < 0.0
            and all(cell["below_sliding"] for cell in h21_cells)
            and all(cell["above_0p4_service"] for cell in h21_cells)
        ),
    }

    # ---- 改善量阶梯（H2.2 / H2.3 的原料）----
    improvement: Dict[Tuple[str, str, str], Dict[int, float]] = {}
    ladder_rows: List[Dict[str, Any]] = []
    for scenario in scenarios:
        for policy in policies:
            for predictor in ALL_PREDICTORS:
                per_seed: Dict[int, float] = {}
                base_values: List[float] = []
                for seed in seeds:
                    row = get(scenario, policy, predictor, seed)
                    base = get(scenario, "fifo", "global_mean", seed)
                    if row is None or base is None:
                        continue
                    per_seed[seed] = float(base["response_mean"]) - float(row["response_mean"])
                    base_values.append(float(base["response_mean"]))
                if not per_seed:
                    continue
                improvement[(scenario, policy, predictor)] = per_seed
                mean, low, high = _ci(list(per_seed.values()))
                base_mean = fmean(base_values)
                ladder_rows.append({
                    "scenario": scenario, "policy": policy, "predictor": predictor,
                    "n_seeds": len(per_seed),
                    "improvement_ms": round(mean, 3),
                    "ci_low": round(low, 3), "ci_high": round(high, 3),
                    "base_response_mean_ms": round(base_mean, 3),
                    "ratio": round((base_mean - mean) / base_mean, 4),
                    "significant_improvement": low > 0.0,
                    "significant_degradation": high < 0.0,
                })

    # ---- H2.2 相邻阶梯 ----
    h22_pairs: List[Dict[str, Any]] = []
    for scenario in scenarios:
        for policy in policies:
            for lower, higher in zip(INFO_LADDER[:-1], INFO_LADDER[1:]):
                a = improvement.get((scenario, policy, lower))
                b = improvement.get((scenario, policy, higher))
                if not a or not b:
                    continue
                common = sorted(set(a) & set(b))
                if not common:
                    continue
                gaps = [b[seed] - a[seed] for seed in common]
                mean, low, high = _ci(gaps)
                h22_pairs.append({
                    "scenario": scenario, "policy": policy,
                    "lower": lower, "higher": higher, "n_seeds": len(gaps),
                    "gap_ms": round(mean, 3),
                    "ci_low": round(low, 3), "ci_high": round(high, 3),
                    "direction": "higher_better" if mean > 0 else "lower_better",
                    "significant": low > 0.0 or high < 0.0,
                    "significant_reversal": high < 0.0,
                    "significant_expected": low > 0.0,
                })
    h22 = {
        "pairs": h22_pairs,
        "n_pairs": len(h22_pairs),
        "n_significant_expected": sum(1 for item in h22_pairs if item["significant_expected"]),
        "n_significant_reversal": sum(1 for item in h22_pairs if item["significant_reversal"]),
        "reversals": [item for item in h22_pairs if item["significant_reversal"]],
        "pass": all(not item["significant_reversal"] for item in h22_pairs),
    }

    # ---- H2.3 ----
    h23_cells: List[Dict[str, Any]] = []
    for scenario in scenarios:
        for policy in policies:
            a = improvement.get((scenario, policy, "calibrated"))
            b = improvement.get((scenario, policy, "oracle"))
            if not a or not b:
                continue
            common = sorted(set(a) & set(b))
            gaps = [b[seed] - a[seed] for seed in common]
            mean, low, high = _ci(gaps)
            h23_cells.append({
                "scenario": scenario, "policy": policy, "n_seeds": len(gaps),
                "oracle_minus_calibrated_ms": round(mean, 3),
                "ci_low": round(low, 3), "ci_high": round(high, 3),
                "calibrated_improvement_ms": round(fmean(a[s] for s in common), 3),
                "oracle_improvement_ms": round(fmean(b[s] for s in common), 3),
                "pass": low > 0.0,
            })
    h23 = {
        "cells": h23_cells,
        "pass": all(cell["pass"] for cell in h23_cells) and bool(h23_cells),
    }

    # ---- H2.4 胜出判定 ----
    h24_rows: List[Dict[str, Any]] = []
    for scenario in scenarios:
        for policy in policies:
            for predictor in ALL_PREDICTORS:
                items = []
                for seed in seeds:
                    row = get(scenario, policy, predictor, seed)
                    base = get(scenario, "fifo", "global_mean", seed)
                    if row is None or base is None:
                        continue
                    items.append((row, base))
                if not items:
                    continue
                mean_ratio = (fmean(float(item[0]["response_mean"]) for item in items)
                              / fmean(float(item[1]["response_mean"]) for item in items))
                p95_ratio = (fmean(float(item[0]["response_p95"]) for item in items)
                             / fmean(float(item[1]["response_p95"]) for item in items))
                long_ratio = (fmean(float(item[0]["long_p99_queue_wait_ms"]) for item in items)
                              / fmean(float(item[1]["long_p99_queue_wait_ms"]) for item in items))
                jain = fmean(float(item[0]["jain_slowdown"]) for item in items)
                jain_ref = fmean(float(item[1]["jain_slowdown"]) for item in items)
                per_seed = [
                    _verdict(
                        float(item[0]["response_mean"]) / float(item[1]["response_mean"]),
                        float(item[0]["response_p95"]) / float(item[1]["response_p95"]),
                        float(item[0]["long_p99_queue_wait_ms"])
                        / float(item[1]["long_p99_queue_wait_ms"]),
                        float(item[0]["jain_slowdown"]), float(item[1]["jain_slowdown"]),
                    )
                    for item in items
                ]
                h24_rows.append({
                    "scenario": scenario, "policy": policy, "predictor": predictor,
                    "n_seeds": len(items),
                    "mean_response_ratio": round(mean_ratio, 4),
                    "p95_response_ratio": round(p95_ratio, 4),
                    "long_p99_wait_ratio": round(long_ratio, 4),
                    "jain_slowdown": round(jain, 4),
                    "jain_slowdown_ref": round(jain_ref, 4),
                    "verdict": _verdict(mean_ratio, p95_ratio, long_ratio, jain, jain_ref),
                    "n_seeds_strict_win": sum(1 for item in per_seed
                                              if item == "strict_win_over_fifo"),
                })
    h24 = {
        "rows": h24_rows,
        "n_strict_win": sum(1 for row in h24_rows if row["verdict"] == "strict_win_over_fifo"),
        "strict_wins": [row for row in h24_rows if row["verdict"] == "strict_win_over_fifo"],
        "pass": all(row["verdict"] != "strict_win_over_fifo" for row in h24_rows),
    }

    # ---- 尾部代价与劣化种子（探索性诊断）----
    starvation: List[Dict[str, Any]] = []
    for scenario in scenarios:
        for policy in policies:
            for predictor in ALL_PREDICTORS:
                entry: Dict[str, Any] = {
                    "scenario": scenario, "policy": policy, "predictor": predictor,
                    "degraded_seeds": [],
                }
                ratios: List[float] = []
                for seed in seeds:
                    row = get(scenario, policy, predictor, seed)
                    base = get(scenario, "fifo", "global_mean", seed)
                    if row is None or base is None:
                        continue
                    base_mean = float(base["response_mean"])
                    delta = float(row["response_mean"]) - base_mean
                    long_ratio = (float(row["long_p99_queue_wait_ms"])
                                  / float(base["long_p99_queue_wait_ms"]))
                    ratios.append(long_ratio)
                    if delta > DEGRADATION_THRESHOLD * base_mean:
                        entry["degraded_seeds"].append({
                            "seed": seed,
                            "delta_ms": round(delta, 1),
                            "delta_pct": round(100.0 * delta / base_mean, 1),
                            "long_p99_wait_ratio": round(long_ratio, 2),
                        })
                if not ratios:
                    continue
                entry["n_seeds"] = len(ratios)
                entry["mean_long_p99_wait_ratio"] = round(fmean(ratios), 4)
                entry["max_long_p99_wait_ratio"] = round(max(ratios), 2)
                entry["n_degraded"] = len(entry["degraded_seeds"])
                starvation.append(entry)

    return {
        "n_runs_used": len(index),
        "accuracy": accuracy,
        "ladder": ladder_rows,
        "starvation": starvation,
        "H2.1": h21,
        "H2.2": h22,
        "H2.3": h23,
        "H2.4": h24,
    }


def analyze(root: Path) -> Dict[str, Any]:
    rows = _load_runs(root)
    fidelity = _load_fidelity(root)
    ratios = sorted(item["service_over_planned"] for item in fidelity.values())
    flagged = {key for key, item in fidelity.items() if item["flagged"]}

    integrity = {
        "n_runs": len(rows),
        "n_scenarios": len({row["scenario"] for row in rows}),
        "n_seeds": len({row["seed"] for row in rows}),
        "delivered_mismatch": [row["key"] for row in rows
                               if row["delivered"] != row["requests"]],
        "notify_missing": [row["key"] for row in rows if int(row["notify_missing"]) != 0],
        "notify_duplicate": [row["key"] for row in rows if int(row["notify_duplicate"]) != 0],
    }

    fidelity_summary = {
        "threshold": FIDELITY_THRESHOLD,
        "stall_request_ratio": STALL_REQUEST_RATIO,
        "n_runs": len(ratios),
        "median_ratio": round(median(ratios), 4),
        "p95_ratio": round(ratios[max(0, int(0.95 * len(ratios)) - 1)], 4),
        "max_ratio": round(ratios[-1], 4),
        "flagged": [fidelity[key] for key in sorted(flagged)],
        "n_flagged": len(flagged),
    }

    return {
        "integrity": integrity,
        "fidelity": fidelity_summary,
        "primary": _verdicts(rows, set()),
        "sensitivity": _verdicts(rows, flagged),
    }


def _render_block(title: str, block: Dict[str, Any], add) -> None:
    add(f"## {title}")
    add("")
    add(f"使用运行数 {block['n_runs_used']}。")
    add("")

    add("### 信息质量（自变量）")
    add("")
    add("| 场景 | 策略 | 估计器 | n | MAE (ms) | 平均服务 (ms) | MAE/服务 | 秩相关 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in block["accuracy"]:
        add(f"| {item['scenario']} | {item['policy']} | {PREDICTOR_LABEL[item['predictor']]} "
            f"| {item['n_seeds']} | {item['pred_mae_ms']:.1f} | {item['service_mean_ms']:.1f} "
            f"| {item['mae_over_service']:.3f} | {item['pred_spearman']:.3f} |")
    add("")

    h21 = block["H2.1"]
    add("### H2.1 calibrated 的 MAE 低于 sliding，但仍高于 0.4×平均服务时间")
    add("")
    add("| 场景 | 策略 | n | MAE 差 (calibrated − sliding) | 95% CI | calibrated MAE | 0.4×服务 | 低于 sliding | 高于 0.4×服务 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for cell in h21["cells"]:
        add(f"| {cell['scenario']} | {cell['policy']} | {cell['n_seeds']} "
            f"| {cell['mae_diff_calibrated_minus_sliding']:.3f} "
            f"| [{cell['ci_low']:.3f}, {cell['ci_high']:.3f}] | {cell['calibrated_mae_ms']:.1f} "
            f"| {0.4 * cell['service_mean_ms']:.1f} | {'是' if cell['below_sliding'] else '否'} "
            f"| {'是' if cell['above_0p4_service'] else '否'} |")
    pooled = h21["pooled"]
    add("")
    add(f"合并 {pooled['n_pairs']} 对："
        f"{_fmt_ci(pooled['mae_diff_calibrated_minus_sliding'], pooled['ci_low'], pooled['ci_high'])} ms。")
    add(f"**判定：{'通过' if h21['pass'] else '不通过'}**")
    add("")

    add("### 相对 FIFO 的平均响应改善（信息阶梯）")
    add("")
    add("| 场景 | 策略 | 估计器 | n | 改善 (ms) | 95% CI | 均值比 | 显著改善 | 显著劣化 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in block["ladder"]:
        add(f"| {item['scenario']} | {item['policy']} | {PREDICTOR_LABEL[item['predictor']]} "
            f"| {item['n_seeds']} | {item['improvement_ms']:.2f} "
            f"| [{item['ci_low']:.2f}, {item['ci_high']:.2f}] | {item['ratio']:.4f} "
            f"| {'是' if item['significant_improvement'] else '否'} "
            f"| {'是' if item['significant_degradation'] else '否'} |")
    add("")

    add("### 尾部代价与劣化种子（探索性诊断）")
    add("")
    add(f"劣化种子判据：平均响应比同种子 FIFO 高出 {DEGRADATION_THRESHOLD:.0%} 以上。")
    add("")
    add("| 场景 | 策略 | 估计器 | 长请求 P99 排队比（均值） | 长请求 P99 排队比（最大） | 劣化种子 | 劣化明细 |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    for item in block["starvation"]:
        detail = "；".join(
            f"seed{seed['seed']} +{seed['delta_ms']:.0f} ms（+{seed['delta_pct']:.0f}%，"
            f"长 P99 ×{seed['long_p99_wait_ratio']:.2f}）"
            for seed in item["degraded_seeds"]
        ) or "—"
        add(f"| {item['scenario']} | {item['policy']} | {PREDICTOR_LABEL[item['predictor']]} "
            f"| {item['mean_long_p99_wait_ratio']:.3f} | {item['max_long_p99_wait_ratio']:.2f} "
            f"| {item['n_degraded']}/{item['n_seeds']} | {detail} |")
    add("")

    h22 = block["H2.2"]
    add("### H2.2 改善随信息质量单调上升")
    add("")
    add("| 场景 | 策略 | 低信息 | 高信息 | n | 差 (高 − 低) ms | 95% CI | 方向 | 显著 | 显著反向 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in h22["pairs"]:
        add(f"| {item['scenario']} | {item['policy']} | {item['lower']} | {item['higher']} "
            f"| {item['n_seeds']} | {item['gap_ms']:.2f} "
            f"| [{item['ci_low']:.2f}, {item['ci_high']:.2f}] "
            f"| {'符合' if item['direction'] == 'higher_better' else '反向'} "
            f"| {'是' if item['significant'] else '否'} "
            f"| {'是' if item['significant_reversal'] else '否'} |")
    add("")
    add(f"{h22['n_pairs']} 组相邻比较中，{h22['n_significant_expected']} 组显著符合预期方向，"
        f"{h22['n_significant_reversal']} 组显著反向。")
    add(f"**判定（无显著反向）：{'通过' if h22['pass'] else '不通过'}**")
    add("")

    h23 = block["H2.3"]
    add("### H2.3 达到特征上限时，收益仍显著小于 oracle")
    add("")
    add("| 场景 | 策略 | n | calibrated 改善 | oracle 改善 | 差 (ms) | 95% CI | 通过 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for cell in h23["cells"]:
        add(f"| {cell['scenario']} | {cell['policy']} | {cell['n_seeds']} "
            f"| {cell['calibrated_improvement_ms']:.2f} "
            f"| {cell['oracle_improvement_ms']:.2f} | {cell['oracle_minus_calibrated_ms']:.2f} "
            f"| [{cell['ci_low']:.2f}, {cell['ci_high']:.2f}] | {'是' if cell['pass'] else '否'} |")
    add("")
    add(f"**判定：{'通过' if h23['pass'] else '不通过'}**")
    add("")

    h24 = block["H2.4"]
    add("### H2.4 任何估计器下都没有 strict_win_over_fifo")
    add("")
    add("| 场景 | 策略 | 估计器 | n | 均值比 | P95 比 | 长请求 P99 比 | Jain | Jain 参考 | 判定 | 逐种子严格胜出 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in h24["rows"]:
        add(f"| {row['scenario']} | {row['policy']} | {PREDICTOR_LABEL[row['predictor']]} "
            f"| {row['n_seeds']} | {row['mean_response_ratio']:.4f} | {row['p95_response_ratio']:.4f} "
            f"| {row['long_p99_wait_ratio']:.4f} | {row['jain_slowdown']:.4f} "
            f"| {row['jain_slowdown_ref']:.4f} | {row['verdict']} "
            f"| {row['n_seeds_strict_win']}/{row['n_seeds']} |")
    add("")
    add(f"严格胜出组合数：{h24['n_strict_win']}。")
    add(f"**判定：{'通过' if h24['pass'] else '不通过'}**")
    add("")


def render(result: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    integrity = result["integrity"]
    fidelity = result["fidelity"]

    add("# E2 判定：策略 × 信息质量矩阵")
    add("")
    add(f"运行数 {integrity['n_runs']}，场景 {integrity['n_scenarios']}，种子 {integrity['n_seeds']}；"
        f"交付数不一致 {len(integrity['delivered_mismatch'])}，"
        f"通知缺失 {len(integrity['notify_missing'])}，"
        f"通知重复 {len(integrity['notify_duplicate'])}。")
    add("")
    add("## 服务时间保真度扫描（污染检查）")
    add("")
    add(f"全部 {fidelity['n_runs']} 次运行的\"实测平均服务时间 / 计划平均服务时间\"："
        f"中位数 {fidelity['median_ratio']}，P95 {fidelity['p95_ratio']}，"
        f"最大 {fidelity['max_ratio']}。")
    add(f"阈值 {fidelity['threshold']}（约为中位偏差的 12 倍、P95 的 5 倍），"
        f"单请求停顿判据为实测/计划 > {fidelity['stall_request_ratio']}。")
    add("")
    add("| 运行 | 请求数 | 计划均值 | 实测均值 | 比值 | 请求比中位数 | 最大请求比 | 停顿请求数 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in fidelity["flagged"]:
        add(f"| {item['key']} | {item['n_requests']} | {item['planned_mean_ms']:.1f} "
            f"| {item['service_mean_ms']:.1f} | {item['service_over_planned']:.4f} "
            f"| {item['median_request_ratio']:.3f} | {item['max_request_ratio']:.2f} "
            f"| {item['n_stalled_requests']} |")
    add("")
    add(f"失真运行 {fidelity['n_flagged']} 次。停顿以成批并发请求同时被拖长 2~4.5 s 的形式出现"
        "（同一批请求的实测服务时间几乎相同），是进程级停顿而不是策略效应。"
        "预注册只允许在事件缺失或通知次数异常时重跑，因此这些运行不重跑："
        "主判定保留全部运行，敏感性判定剔除这些运行后重算。")
    add("")

    _render_block("主判定（全部运行）", result["primary"], add)
    _render_block("敏感性判定（剔除失真运行）", result["sensitivity"], add)

    add("## 主判定与敏感性判定的差异")
    add("")
    add("| 假设 | 主判定 | 敏感性判定 |")
    add("| --- | --- | --- |")
    for name in ("H2.1", "H2.2", "H2.3", "H2.4"):
        primary = result["primary"][name]
        sensitivity = result["sensitivity"][name]
        add(f"| {name} | {'通过' if primary['pass'] else '不通过'} "
            f"| {'通过' if sensitivity['pass'] else '不通过'} |")
    add("")
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    result = analyze(args.root)
    (args.root / "info_verdicts.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.root / "info_verdicts.md").write_text(render(result), encoding="utf-8")
    for name in ("H2.1", "H2.2", "H2.3", "H2.4"):
        print(f"{name} primary={result['primary'][name]['pass']} "
              f"sensitivity={result['sensitivity'][name]['pass']}")
    print(f"fidelity flagged={result['fidelity']['n_flagged']} "
          f"median={result['fidelity']['median_ratio']} max={result['fidelity']['max_ratio']}")
    print(f"[info] verdicts -> {args.root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
