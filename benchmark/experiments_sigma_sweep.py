"""E17：服务时间噪声强度 σ 的敏感性 —— 实现损失里有多少是不可约的（离线、确定性）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E17（写于实现之前、运行之前）。场景除 σ 外与
E14/E15/E16/E18 完全相同；σ 只在本模块内部参数化（**不修改 `benchmark/trace_replay.py`**）。
CPython 的 `normalvariate` 接受判据与 σ 无关，因此同一种子下各 σ 共享同一组标准正态 z，
服务时间 = `base × exp(σ z)`，抽样与到达过程也完全相同——这是一个匹配噪声的敏感性设计。

产物：`docs-4v4/results-v2/sigma-sweep/{runs.csv,summary.json,summary.md}`（不写逐请求记录）。
"""

import argparse
import csv
import json
import math
import random
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Tuple

from aios.scheduler.duration import DurationPredictor
from benchmark.experiments_trace_tier import (
    PREDICTOR_KIND,
    TIER_INDEPENDENT,
    TIER_POLICIES,
    TRACES,
    UTILIZATIONS,
    diagnostics,
    with_mode,
)
from benchmark.experiments_trace_tier_ceiling import CountingPredictor
from benchmark.trace_replay import Request, make_scenario, read_trace, replay

E14_RUNS = Path("docs-4v4/results-v2/trace-tier/runs.csv")
E15_RUNS = Path("docs-4v4/results-v2/trace-tier-ceiling/runs.csv")
E15_ANALYTIC_MODE = "tiered_analytic"
SIGMAS = (0.0, 0.05, 0.15, 0.30)
REFERENCE_SIGMA = 0.15
MODES = ("flat", "tiered")
ARMS = (
    {"id": "default", "kind": "duration", "token_bucket": 256, "window": 32},
    {"id": "b1024", "kind": "duration", "token_bucket": 1024, "window": 32},
    {"id": "analytic", "kind": "analytic", "token_bucket": None, "window": None},
)
ARM_IDS = tuple(arm["id"] for arm in ARMS)
IDENTITY_COLUMNS = ("trace", "seed", "utilization", "policy", "mode", "arm", "sigma")
COUNTER_COLUMNS = (
    "predict_calls", "key_hits", "global_fallbacks", "prior_fallbacks", "cold_starts",
    "distinct_keys", "observe_calls", "key_hit_rate", "global_fallback_rate",
    "prior_fallback_rate", "cold_start_rate",
)
TOLERANCE = 1e-9
SOFT_TOLERANCE = 0.01
H17_THRESHOLDS = {"H17.1": 12, "H17.2": 12, "H17.3": 12, "H17.4": 12, "H17.5": 8}
H17_2_LOSS = 0.10
BASE_INTERCEPT_MS = 20.0
BASE_CONTEXT_MS = 0.02
BASE_OUTPUT_MS = 5.0


def _number(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def base_seconds(context: int, output: int) -> float:
    """与 `make_scenario` 完全相同的代价表达式（单位：秒）。"""
    return (BASE_INTERCEPT_MS + BASE_CONTEXT_MS * context + BASE_OUTPUT_MS * output) / 1000.0


def make_scenario_sigma(trace, seed: int, size: int, utilization: float, capacity: int,
                        sigma: float):
    """`make_scenario` 的 σ 参数化副本；σ=0.15 时逐位复现原件。"""
    rng = random.Random(seed)
    pairs = rng.sample(trace, size)
    services = [
        base_seconds(context, output) * rng.lognormvariate(0.0, sigma)
        for context, output in pairs
    ]
    rate = utilization * capacity / fmean(services)
    arrivals = [0.0]
    for _ in range(size - 1):
        arrivals.append(arrivals[-1] + rng.expovariate(rate))
    requests = [
        Request(index, arrivals[index], pair[0], pair[1], services[index])
        for index, pair in enumerate(pairs)
    ]
    return requests, rate


class AnalyticSigma:
    """`AnalyticPredictor` 的 σ 参数化版本；σ=0.15 时与 E15 的实现逐位相同。"""

    def __init__(self, sigma: float) -> None:
        self.sigma = sigma
        self._factor = math.exp(sigma ** 2 / 2.0)

    def predict(self, syscall: Any) -> float:
        query = getattr(syscall, "query", None)
        prompt_tokens = DurationPredictor._prompt_tokens(syscall)
        max_tokens = int(getattr(query, "max_new_tokens", 0) or 0)
        base = (BASE_INTERCEPT_MS
                + BASE_CONTEXT_MS * prompt_tokens
                + BASE_OUTPUT_MS * max_tokens)
        return base * self._factor

    def observe(self, syscall: Any, service_ms: float) -> None:
        return None


def make_predictor(arm_id: str, sigma: float):
    arm = next(item for item in ARMS if item["id"] == arm_id)
    if arm["kind"] == "analytic":
        return AnalyticSigma(sigma)
    return CountingPredictor(cold_start_ms=500.0, token_bucket=arm["token_bucket"],
                             window=arm["window"])


def scenario_checks(scenarios_by_sigma: Dict[float, List[Tuple[str, float, int, List[Request], float]]],
                    traces: Dict[str, List[Tuple[int, int]]], size: int, capacity: int) -> Dict[str, Any]:
    reference = scenarios_by_sigma[REFERENCE_SIGMA]
    fields_checked = 0
    reference_mismatches: List[List[Any]] = []
    pair_mismatches = 0
    arrival_max = 0.0
    noise_max = 0.0
    zero_mismatches = 0
    for position, (name, utilization, seed, requests, rate) in enumerate(reference):
        expected, expected_rate = make_scenario(traces[name], seed, size, utilization, capacity)
        if len(expected) != len(requests) or rate != expected_rate:
            reference_mismatches.append([name, utilization, seed, "shape"])
            continue
        for left, right in zip(requests, expected):
            fields_checked += 1
            if (left.index != right.index or left.arrival != right.arrival
                    or left.context != right.context or left.output != right.output
                    or left.service != right.service):
                reference_mismatches.append([name, utilization, seed, left.index])
                break
        for sigma in SIGMAS:
            if sigma == REFERENCE_SIGMA:
                continue
            other = scenarios_by_sigma[sigma][position]
            other_requests, other_rate = other[3], other[4]
            for left, right in zip(requests, other_requests):
                if left.context != right.context or left.output != right.output:
                    pair_mismatches += 1
                arrival_max = max(arrival_max,
                                  abs(left.arrival * rate - right.arrival * other_rate))
            if sigma == 0.0:
                for item in other_requests:
                    if item.service != base_seconds(item.context, item.output):
                        zero_mismatches += 1
    positive = [sigma for sigma in SIGMAS if sigma > 0]
    for position in range(len(reference)):
        z_by_sigma = {}
        for sigma in positive:
            requests = scenarios_by_sigma[sigma][position][3]
            z_by_sigma[sigma] = [
                math.log(item.service / base_seconds(item.context, item.output)) / sigma
                for item in requests
            ]
        for index, left_sigma in enumerate(positive):
            for right_sigma in positive[index + 1:]:
                for left, right in zip(z_by_sigma[left_sigma], z_by_sigma[right_sigma]):
                    noise_max = max(noise_max, abs(left - right))
    return {
        "fields_checked": fields_checked,
        "reference_mismatches": reference_mismatches,
        "pair_mismatches": pair_mismatches,
        "arrival_scaled_max_abs_diff": arrival_max,
        "noise_z_max_abs_diff": noise_max,
        "zero_sigma_mismatches": zero_mismatches,
        "tolerance": TOLERANCE,
        "passed": (not reference_mismatches and pair_mismatches == 0
                   and arrival_max <= TOLERANCE and noise_max <= TOLERANCE
                   and zero_mismatches == 0),
    }


def verify_independence(scenarios_by_sigma, capacity: int) -> Dict[str, Any]:
    comparisons = 0
    mismatches: List[List[Any]] = []
    for sigma in SIGMAS:
        for name, utilization, seed, requests, _ in scenarios_by_sigma[sigma]:
            flat_requests = with_mode(requests, "flat", name, seed)
            tiered_requests = with_mode(requests, "tiered", name, seed)
            for policy in TIER_INDEPENDENT:
                base = replay(flat_requests, policy, capacity)
                other = replay(tiered_requests, policy, capacity)
                comparisons += 1
                if other != base:
                    mismatches.append([sigma, name, utilization, seed, policy])
    return {"comparisons": comparisons, "mismatches": mismatches, "passed": not mismatches}


def compare(selected: List[Dict[str, Any]],
            reference: Dict[Tuple[str, int, float, str, str], Dict[str, str]],
            mode_map: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    compared = 0
    rows = 0
    missing: List[List[Any]] = []
    mismatched: List[List[Any]] = []
    worst = 0.0
    worst_at: Optional[List[Any]] = None
    for row in selected:
        mode = (mode_map or {}).get(row["mode"], row["mode"])
        key = (row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"], mode)
        expected = reference.get(key)
        if expected is None:
            missing.append(list(key))
            continue
        rows += 1
        for column, value in row.items():
            if column in IDENTITY_COLUMNS or column not in expected:
                continue
            left, right = _number(value), _number(expected[column])
            if left is None and right is None:
                if _text(value) != _text(expected[column]):
                    mismatched.append([*key, column, _text(value), _text(expected[column])])
                continue
            if left is None or right is None:
                mismatched.append([*key, column, _text(value), _text(expected[column])])
                continue
            difference = abs(left - right)
            compared += 1
            if difference > worst:
                worst = difference
                worst_at = [*key, column]
    return {
        "rows_compared": rows,
        "values_compared": compared,
        "missing_rows": missing,
        "mismatched_values": mismatched,
        "max_abs_diff": worst,
        "worst_at": worst_at,
        "tolerance": TOLERANCE,
        "passed": not missing and not mismatched and worst <= TOLERANCE,
    }


def ratio_table(runs: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str, float, str], Dict[int, float]]:
    fifo = {(row["trace"], row["utilization"], row["sigma"], row["seed"]): row["mean_response_s"]
            for row in runs if row["policy"] == "fifo"}
    table: Dict[Tuple[str, float, str, str, float, str], Dict[int, float]] = {}
    for row in runs:
        if row["policy"] == "fifo":
            continue
        key = (row["trace"], row["utilization"], row["policy"], row["arm"], row["sigma"], row["mode"])
        table.setdefault(key, {})[int(row["seed"])] = (
            row["mean_response_s"] / fifo[(row["trace"], row["utilization"], row["sigma"], row["seed"])])
    return table


def share_rows(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ratios = ratio_table(runs)
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows: List[Dict[str, Any]] = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            for sigma in SIGMAS:
                oracle = ratios[(trace_name, utilization, "oracle_shortest", "none", sigma,
                                 "tier_independent")]
                seeds = sorted(oracle)
                oracle_ratio = fmean(oracle[seed] for seed in seeds)
                for arm_id in ARM_IDS:
                    flat = ratios[(trace_name, utilization, policy, arm_id, sigma, "flat")]
                    if sorted(flat) != seeds:
                        raise SystemExit(f"[e17] 种子集合不一致：{trace_name} {utilization} "
                                         f"{policy} {arm_id} {sigma}")
                    flat_ratio = fmean(flat[seed] for seed in seeds)
                    denominator = flat_ratio - oracle_ratio
                    values = ratios[(trace_name, utilization, policy, arm_id, sigma, "tiered")]
                    if sorted(values) != seeds:
                        raise SystemExit(f"[e17] 种子集合不一致：{trace_name} {utilization} "
                                         f"{policy} {arm_id} {sigma} tiered")
                    mode_ratio = fmean(values[seed] for seed in seeds)
                    share = (flat_ratio - mode_ratio) / denominator if denominator > 0 else None
                    per_seed = []
                    for seed in seeds:
                        seed_denominator = flat[seed] - oracle[seed]
                        per_seed.append((flat[seed] - values[seed]) / seed_denominator
                                        if seed_denominator > 0 else None)
                    valid = [value for value in per_seed if value is not None]
                    rows.append({
                        "trace": trace_name,
                        "utilization": utilization,
                        "policy": policy,
                        "arm": arm_id,
                        "sigma": sigma,
                        "mode": "tiered",
                        "flat_ratio": round(flat_ratio, 4),
                        "mode_ratio": round(mode_ratio, 4),
                        "oracle_ratio": round(oracle_ratio, 4),
                        "oracle_gap": round(denominator, 4),
                        "share": round(share, 6) if share is not None else None,
                        "share_seed_median": round(median(valid), 6) if valid else None,
                        "seeds_better_than_flat": sum(1 for seed in seeds if values[seed] < flat[seed]),
                        "seeds": len(seeds),
                        "_share": share,
                    })
    return rows


def counter_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str, float], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] in ("none", "oracle", "analytic"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["arm"],
                            row["sigma"]), []).append(row)
    rows: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        entry: Dict[str, Any] = {"trace": key[0], "utilization": key[1], "policy": key[2],
                                 "arm": key[3], "sigma": key[4], "runs": len(items)}
        for column in COUNTER_COLUMNS:
            values = [item[column] for item in items if item[column] is not None]
            entry[column] = round(fmean(values), 6) if values else None
        rows.append(entry)
    return rows


def predictor_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str, float], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] in ("none", "oracle"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["arm"],
                            row["sigma"]), []).append(row)
    rows: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        mae = [item["pred_mae_ms"] for item in items if item["pred_mae_ms"] is not None]
        rho = [item["pred_spearman"] for item in items if item["pred_spearman"] is not None]
        rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "arm": key[3],
            "sigma": key[4],
            "pred_mae_ms": round(fmean(mae), 3) if mae else None,
            "pred_spearman": round(fmean(rho), 4) if rho else None,
            "runs": len(items),
        })
    return rows


def _cell_verdict(cells: List[Dict[str, Any]], threshold: int) -> Dict[str, Any]:
    hits = sum(1 for item in cells if item["hit"])
    return {"cells": len(cells), "hits": hits, "threshold": threshold,
            "passed": hits >= threshold, "detail": cells}


def verdicts(share: List[Dict[str, Any]]) -> Dict[str, Any]:
    index = {(row["trace"], row["utilization"], row["policy"], row["arm"], row["sigma"]): row
             for row in share}
    cells = sorted({(row["trace"], row["utilization"], row["policy"]) for row in share})
    result: Dict[str, Any] = {}
    blocks: Dict[str, List[Dict[str, Any]]] = {name: [] for name in H17_THRESHOLDS}

    def _round(value: Optional[float]) -> Optional[float]:
        return None if value is None else round(value, 6)

    for trace_name, utilization, policy in cells:
        def _share(arm_id: str, sigma: float) -> Optional[float]:
            return index[(trace_name, utilization, policy, arm_id, sigma)]["_share"]

        impl = {sigma: _share("default", sigma) for sigma in SIGMAS}
        coarse = {sigma: _share("b1024", sigma) for sigma in SIGMAS}
        analytic = {sigma: _share("analytic", sigma) for sigma in SIGMAS}
        loss = {sigma: (analytic[sigma] - impl[sigma]
                        if analytic[sigma] is not None and impl[sigma] is not None else None)
                for sigma in SIGMAS}
        gain = {sigma: (coarse[sigma] - impl[sigma]
                        if coarse[sigma] is not None and impl[sigma] is not None else None)
                for sigma in SIGMAS}
        identity = {"trace": trace_name, "utilization": utilization, "policy": policy}
        chain = [loss[sigma] for sigma in SIGMAS]
        blocks["H17.1"].append({
            **identity,
            **{f"L_{sigma}": _round(loss[sigma]) for sigma in SIGMAS},
            "hit": all(value is not None for value in chain)
                   and all(left <= right for left, right in zip(chain, chain[1:])),
        })
        blocks["H17.2"].append({
            **identity, "L_0.0": _round(loss[0.0]),
            "hit": loss[0.0] is not None and loss[0.0] >= H17_2_LOSS,
        })
        blocks["H17.3"].append({
            **identity, "S_ana_0.15": _round(analytic[0.15]), "S_ana_0.30": _round(analytic[0.30]),
            "hit": analytic[0.30] is not None and analytic[0.15] is not None
                   and analytic[0.30] < analytic[0.15],
        })
        blocks["H17.4"].append({
            **identity, "G_0.0": _round(gain[0.0]), "G_0.30": _round(gain[0.30]),
            "hit": gain[0.30] is not None and gain[0.0] is not None
                   and gain[0.30] > gain[0.0],
        })
        blocks["H17.5"].append({
            **identity, "G_0.0": _round(gain[0.0]),
            "hit": gain[0.0] is not None and gain[0.0] <= 0,
        })

    for name, items in blocks.items():
        result[name] = _cell_verdict(items, H17_THRESHOLDS[name])
        shortest = [item for item in items if item["policy"] == "shortest"]
        result[f"{name}_shortest_only"] = {
            "cells": len(shortest),
            "hits": sum(1 for item in shortest if item["hit"]),
            "note": "只报告的敏感性（shortest 单策略的 8 格），不改变预注册门槛",
        }
    return result


def analytic_zero_check(share: List[Dict[str, Any]]) -> Dict[str, Any]:
    """σ=0 时解析臂的自洽性（软校验）。

    判定只对 `shortest` 格：σ=0 时解析预测器退化为真实服务时间，最短优先应与
    `oracle_shortest` 逐位一致，因此 `S_ana(0.0)` 应等于 1。`hrrn` 格只报告、不判定——
    HRRN 的排序键 `1 + 等待/预测` 同时依赖等待时间与预测值，即使预测完全准确也不等价于
    最短优先（报告 5.15 已由 `tiered_analytic` 直接测得），其 `S_ana(0.0)` 结构性小于 1。
    """
    rows = [row for row in share if row["arm"] == "analytic" and row["sigma"] == 0.0]

    def worst(items: List[Dict[str, Any]]) -> Tuple[float, Optional[List[Any]]]:
        best = 0.0
        best_at: Optional[List[Any]] = None
        for row in items:
            value = row["_share"]
            if value is None:
                continue
            difference = abs(value - 1.0)
            if difference > best:
                best = difference
                best_at = [row["trace"], row["utilization"], row["policy"]]
        return best, best_at

    shortest_rows = [row for row in rows if row["policy"] == "shortest"]
    hrrn_rows = [row for row in rows if row["policy"] == "hrrn"]
    shortest_worst, shortest_at = worst(shortest_rows)
    hrrn_worst, hrrn_at = worst(hrrn_rows)
    return {
        "cells": len(rows),
        "shortest_cells": len(shortest_rows),
        "hrrn_cells": len(hrrn_rows),
        "max_abs_deviation_from_one": shortest_worst,
        "worst_at": shortest_at,
        "hrrn_max_abs_deviation_from_one": hrrn_worst,
        "hrrn_worst_at": hrrn_at,
        "soft_tolerance": SOFT_TOLERANCE,
        "passed": shortest_worst <= SOFT_TOLERANCE,
        "scope": "判定只对 shortest 格；hrrn 格只报告（HRRN 即使预测完全准确也不等价于最短优先，"
                 "见报告 5.15，S_ana(0.0) 结构性小于 1）",
    }


def render(summary: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    design = summary["design"]
    add("# E17 服务时间噪声强度 σ 的敏感性：实现损失里有多少是不可约的")
    add("")
    add("预注册：`docs-4v4/results-v2/PREREG_v2.md` §E17（写于实现之前、运行之前）。")
    add("口径：场景除 σ 外与 E14/E15/E16/E18 完全相同；σ 只在本模块内部参数化，不改 "
        "`trace_replay.py`；纯虚拟时间、确定性。")
    add("")
    add("## 一、设计")
    add("")
    add(f"- σ 集合：`{list(SIGMAS)}`（`0.15` 为现状，必须逐位复现 E14/E15）。")
    add(f"- 场景：{design['scenarios']} 个（{design['traces']} 条 trace × ρ∈{design['utilizations']} "
        f"× {design['seeds']} 种子），每场景 {design['requests']} 请求、capacity {design['capacity']}；"
        f"每个 σ 各 {design['scenarios']} 个。")
    add(f"- 模式（{len(MODES)}）：`{'`、`'.join(MODES)}`；臂（{len(ARMS)}）："
        + "；".join(f"`{arm['id']}`（{arm['kind']}）" for arm in ARMS) + "。")
    add(f"- 运行数：{design['runs']} = {design['scenarios']} 场景 × {len(SIGMAS)} σ × "
        f"（{len(TIER_INDEPENDENT)} 参照 + {len(ARMS)} 臂 × {len(MODES)} 模式 × "
        f"{len(TIER_POLICIES)} 策略）。")
    add("")
    add("## 二、校验（不通过即中止）")
    add("")
    checks = summary["checks"]
    scenario = checks["scenario"]
    add(f"| 1 σ=0.15 逐位复现 `make_scenario` | {scenario['passed']} | "
        f"fields={scenario['fields_checked']} mismatches={len(scenario['reference_mismatches'])} |")
    add(f"| 2 抽样与到达过程跨 σ 相同 | {scenario['pair_mismatches'] == 0 and scenario['arrival_scaled_max_abs_diff'] <= TOLERANCE} | "
        f"pair_mismatches={scenario['pair_mismatches']} "
        f"arrival×rate max_abs_diff={scenario['arrival_scaled_max_abs_diff']:.3e} |")
    add(f"| 3 噪声匹配（log(service/base)/σ 跨 σ 一致；σ=0 时 service==base） | "
        f"{scenario['noise_z_max_abs_diff'] <= TOLERANCE and scenario['zero_sigma_mismatches'] == 0} | "
        f"z max_abs_diff={scenario['noise_z_max_abs_diff']:.3e} "
        f"zero_mismatches={scenario['zero_sigma_mismatches']} |")
    independence = checks["independence"]
    add(f"| 4 档位无关性（每个 σ 内 fifo/oracle 在 flat 与 tiered 下逐位相同） | "
        f"{independence['passed']} | comparisons={independence['comparisons']} "
        f"mismatches={len(independence['mismatches'])} |")
    e14 = checks["e14"]
    add(f"| 5 与 E14 逐位一致（σ=0.15 的 default 臂 + 参照行） | {e14['passed']} | "
        f"rows={e14['rows_compared']} values={e14['values_compared']} "
        f"missing={len(e14['missing_rows'])} mismatched={len(e14['mismatched_values'])} "
        f"max_abs_diff={e14['max_abs_diff']:.3e} |")
    e15 = checks["e15"]
    add(f"| 6 与 E15 逐位一致（σ=0.15 的 analytic 臂 tiered 行 vs `{E15_ANALYTIC_MODE}`） | "
        f"{e15['passed']} | rows={e15['rows_compared']} values={e15['values_compared']} "
        f"missing={len(e15['missing_rows'])} mismatched={len(e15['mismatched_values'])} "
        f"max_abs_diff={e15['max_abs_diff']:.3e} |")
    zero = checks["analytic_zero"]
    add(f"| 7 σ=0 解析臂自洽性（软校验；判定只对 shortest 格，max |S_ana(0)−1| ≤ {SOFT_TOLERANCE}） | "
        f"{zero['passed']} | shortest cells={zero['shortest_cells']} "
        f"max_dev={zero['max_abs_deviation_from_one']:.3e} worst={zero['worst_at']}；"
        f"hrrn（只报告）cells={zero['hrrn_cells']} "
        f"max_dev={zero['hrrn_max_abs_deviation_from_one']:.3e} worst={zero['hrrn_worst_at']} |")
    counts = checks["counts"]
    add(f"| 8 配置数与运行数（以运行时为准） | {counts['passed']} | sigmas={counts['sigmas']} "
        f"arms={counts['arms']} modes={counts['modes']} runs={counts['runs']} "
        f"rows_written={counts['rows_written']} |")
    add("")
    add("## 三、份额明细（share = (flat − tiered)/(flat − oracle)；判定用未舍入值）")
    add("")
    add("| trace | ρ | policy | arm | σ | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | "
        "share | share_seed_median | seeds_better_than_flat |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["share"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['arm']} | "
            f"{row['sigma']} | {row['flat_ratio']} | {row['mode_ratio']} | {row['oracle_ratio']} | "
            f"{row['oracle_gap']} | {row['share']} | {row['share_seed_median']} | "
            f"{row['seeds_better_than_flat']}/{row['seeds']} |")
    add("")
    add("## 四、判定")
    add("")
    for name in ("H17.1", "H17.2", "H17.3", "H17.4", "H17.5"):
        block = summary["verdicts"][name]
        kind = "验证性" if name in ("H17.1", "H17.2") else "探索性"
        add(f"### {name}（{kind}）")
        add("")
        add(f"- 命中 {block['hits']}/{block['cells']} 格，门槛 {block['threshold']}/{block['cells']}，"
            f"**{'通过' if block['passed'] else '未通过'}**。")
        extra = summary["verdicts"][f"{name}_shortest_only"]
        add(f"- 只报告的敏感性：shortest 单策略 {extra['hits']}/{extra['cells']} 格（不改变门槛）。")
        add("")
        add("| trace | ρ | policy | 判据量 | hit |")
        add("| --- | --- | --- | --- | --- |")
        for item in block["detail"]:
            fields = [f"{key}={value}" for key, value in item.items()
                      if key not in ("trace", "utilization", "policy", "hit")]
            add(f"| `{item['trace']}` | {item['utilization']} | {item['policy']} | "
                f"{'；'.join(fields)} | {item['hit']} |")
        add("")
    add("## 五、预测器质量（只报告）")
    add("")
    add("| trace | ρ | policy | arm | σ | pred_mae_ms | pred_spearman | runs |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["predictor"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['arm']} | "
            f"{row['sigma']} | {row['pred_mae_ms']} | {row['pred_spearman']} | {row['runs']} |")
    add("")
    add("## 六、计数器（只报告）")
    add("")
    add("| trace | ρ | policy | arm | σ | predict_calls | key_hits | global_fallbacks | "
        "cold_starts | distinct_keys | key_hit_rate | global_fallback_rate |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["counters"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['arm']} | "
            f"{row['sigma']} | {row['predict_calls']} | {row['key_hits']} | "
            f"{row['global_fallbacks']} | {row['cold_starts']} | {row['distinct_keys']} | "
            f"{row['key_hit_rate']} | {row['global_fallback_rate']} |")
    add("")
    add("## 七、局限")
    add("")
    for item in summary["limits"]:
        add(f"- {item}")
    add("")
    return "\n".join(lines)


LIMITS = [
    "σ 只改变服务时间的乘性噪声幅度；抽样、到达过程（按 rate 缩放后）与标准正态 z 跨 σ 完全"
    "相同，因此跨 σ 的差异不能归因于场景变化——但也意味着 4 个 σ 不是独立样本。",
    "σ=0 是“无不可约噪声”的极限构造，不是真实系统；它回答的是“如果服务时间完全由准入字段"
    "决定，估计器还差多少”，不能作为任何部署结论。",
    "`analytic` 臂的系数与 σ 都取自 `make_scenario` 的真实代价模型，是**信息上界构造**，不是"
    "可部署设计；`S_ana(0.0)=1` 只是这个构造在 σ=0 时**对 `shortest`** 的退化结果——"
    "`hrrn` 的排序键同时依赖等待时间与预测值，即使预测完全准确也不等价于最短优先"
    "（报告 5.15 由 `tiered_analytic` 直接测得），因此 `hrrn` 的 `S_ana(0.0)` 结构性小于 1，"
    "只报告、不作为自洽性判据。",
    "`rate = ρ·capacity/fmean(services)` 让利用率固定在 ρ，因此 σ 变大时到达率会自动变低；"
    "各 σ 的绝对响应时间**不可直接比较**，只能比较比值与份额。",
    "`shortest` 只消费预测值的排序，而 `hrrn` 消费预测值的**绝对尺度**（等待/预测）；解析臂的"
    "`exp(σ²/2)` 因子随 σ 变化，因此跨 σ 的 `hrrn` 比较额外含有这一尺度因素，结论句只对 "
    "`shortest` 表述。",
    "本实验是离线虚拟时间模拟：没有真实端点、没有网络抖动、没有限流；真实 API 上的服务时间"
    "波动仍只能由真实 API 实验支撑。",
    "σ 集合 {0.0, 0.05, 0.15, 0.30} 在运行前写死，结论不能外推到该区间之外。",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/sigma-sweep"))
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()

    traces = {name: read_trace(path) for name, path in TRACES.items()}
    trace_names = sorted(traces)

    scenarios_by_sigma: Dict[float, List[Tuple[str, float, int, List[Request], float]]] = {}
    for sigma in SIGMAS:
        scenarios = []
        for name in trace_names:
            for utilization in UTILIZATIONS:
                for seed in range(args.seeds):
                    requests, rate = make_scenario_sigma(traces[name], seed, args.requests,
                                                         utilization, args.capacity, sigma)
                    scenarios.append((name, utilization, seed, requests, rate))
        scenarios_by_sigma[sigma] = scenarios
    print(f"[e17] scenarios per sigma={len(scenarios_by_sigma[REFERENCE_SIGMA])} "
          f"sigmas={list(SIGMAS)} requests={args.requests} capacity={args.capacity}")

    scenario = scenario_checks(scenarios_by_sigma, traces, args.requests, args.capacity)
    print(f"[e17] scenario checks: fields={scenario['fields_checked']} "
          f"reference_mismatches={len(scenario['reference_mismatches'])} "
          f"pair_mismatches={scenario['pair_mismatches']} "
          f"arrival_max={scenario['arrival_scaled_max_abs_diff']:.3e} "
          f"noise_max={scenario['noise_z_max_abs_diff']:.3e} "
          f"zero_mismatches={scenario['zero_sigma_mismatches']} passed={scenario['passed']}")
    if not scenario["passed"]:
        raise SystemExit("[e17] 场景校验未通过，中止（未写出任何矩阵结果）")

    independence = verify_independence(scenarios_by_sigma, args.capacity)
    print(f"[e17] tier independence: comparisons={independence['comparisons']} "
          f"mismatches={len(independence['mismatches'])} passed={independence['passed']}")
    if not independence["passed"]:
        raise SystemExit("[e17] 档位无关性校验未通过，中止（未写出任何矩阵结果）")

    runs: List[Dict[str, Any]] = []
    for sigma in SIGMAS:
        for name, utilization, seed, requests, rate in scenarios_by_sigma[sigma]:
            for policy in TIER_INDEPENDENT:
                records: List[Dict[str, Any]] = []
                metrics = replay(requests, policy, args.capacity, records=records)
                mae, rho = diagnostics(records)
                row: Dict[str, Any] = {
                    "trace": name, "seed": seed, "utilization": utilization, "sigma": sigma,
                    "arrival_rps": round(rate, 4), "capacity": args.capacity,
                    "policy": policy, "mode": "tier_independent", "arm": "none",
                    "predictor_kind": PREDICTOR_KIND[policy],
                    "token_bucket": None, "window": None,
                    "pred_mae_ms": mae, "pred_spearman": rho,
                }
                for column in COUNTER_COLUMNS:
                    row[column] = None
                runs.append({**row, **metrics})
            for arm in ARMS:
                for mode in MODES:
                    mode_requests = with_mode(requests, mode, name, seed)
                    for policy in TIER_POLICIES:
                        records = []
                        predictor = make_predictor(arm["id"], sigma)
                        metrics = replay(mode_requests, policy, args.capacity, records=records,
                                         predictor=predictor)
                        mae, rho = diagnostics(records)
                        row = {
                            "trace": name, "seed": seed, "utilization": utilization,
                            "sigma": sigma, "arrival_rps": round(rate, 4),
                            "capacity": args.capacity, "policy": policy, "mode": mode,
                            "arm": arm["id"],
                            "predictor_kind": "analytic" if arm["kind"] == "analytic" else "duration",
                            "token_bucket": arm["token_bucket"], "window": arm["window"],
                            "pred_mae_ms": mae, "pred_spearman": rho,
                        }
                        for column in COUNTER_COLUMNS:
                            counters = (predictor.counters()
                                        if hasattr(predictor, "counters") else {})
                            row[column] = counters.get(column)
                        runs.append({**row, **metrics})

    fields = list(runs[0])
    if any(list(row) != fields for row in runs):
        raise SystemExit("[e17] 行字段顺序不一致，中止（未写出任何矩阵结果）")

    reference_e14: Dict[Tuple[str, int, float, str, str], Dict[str, str]] = {}
    with E14_RUNS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            reference_e14[(row["trace"], int(row["seed"]), float(row["utilization"]),
                           row["policy"], row["mode"])] = row
    reference_e15: Dict[Tuple[str, int, float, str, str], Dict[str, str]] = {}
    with E15_RUNS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["mode"] != E15_ANALYTIC_MODE:
                continue
            reference_e15[(row["trace"], int(row["seed"]), float(row["utilization"]),
                           row["policy"], row["mode"])] = row

    selected_e14 = [row for row in runs
                    if row["sigma"] == REFERENCE_SIGMA and row["arm"] in ("none", "default")]
    check_e14 = compare(selected_e14, reference_e14)
    print(f"[e17] e14 cross-check: rows={check_e14['rows_compared']} "
          f"values={check_e14['values_compared']} missing={len(check_e14['missing_rows'])} "
          f"mismatched={len(check_e14['mismatched_values'])} "
          f"max_diff={check_e14['max_abs_diff']:.3e} passed={check_e14['passed']}")
    if not check_e14["passed"]:
        raise SystemExit("[e17] 与 E14 的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    selected_e15 = [row for row in runs if row["sigma"] == REFERENCE_SIGMA
                    and row["arm"] == "analytic" and row["mode"] == "tiered"]
    check_e15 = compare(selected_e15, reference_e15, {"tiered": E15_ANALYTIC_MODE})
    print(f"[e17] e15 cross-check: rows={check_e15['rows_compared']} "
          f"values={check_e15['values_compared']} missing={len(check_e15['missing_rows'])} "
          f"mismatched={len(check_e15['mismatched_values'])} "
          f"max_diff={check_e15['max_abs_diff']:.3e} passed={check_e15['passed']}")
    if not check_e15["passed"]:
        raise SystemExit("[e17] 与 E15 的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    expected_runs = (len(scenarios_by_sigma[REFERENCE_SIGMA]) * len(SIGMAS)
                     * (len(TIER_INDEPENDENT) + len(ARMS) * len(MODES) * len(TIER_POLICIES)))
    counts = {
        "sigmas": len(SIGMAS), "arms": len(ARMS), "modes": len(MODES),
        "runs": expected_runs, "rows_written": len(runs),
        "passed": expected_runs == len(runs),
    }
    print(f"[e17] counts: sigmas={counts['sigmas']} arms={counts['arms']} modes={counts['modes']} "
          f"runs={counts['runs']} rows_written={counts['rows_written']} passed={counts['passed']}")
    if not counts["passed"]:
        raise SystemExit("[e17] 运行数与设计不符，中止（未写出任何矩阵结果）")

    share = share_rows(runs)
    zero = analytic_zero_check(share)
    print(f"[e17] analytic sigma=0: shortest_cells={zero['shortest_cells']} "
          f"max_dev={zero['max_abs_deviation_from_one']:.3e} worst={zero['worst_at']} "
          f"passed={zero['passed']}")
    print(f"[e17] analytic sigma=0 (report-only hrrn): cells={zero['hrrn_cells']} "
          f"max_dev={zero['hrrn_max_abs_deviation_from_one']:.3e} worst={zero['hrrn_worst_at']}")
    if not zero["passed"]:
        raise SystemExit("[e17] σ=0 解析臂自洽性校验未通过，中止（未写出任何矩阵结果）")

    args.out.mkdir(parents=True, exist_ok=True)
    runs_path = args.out / "runs.csv"
    with runs_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(runs)

    counters_rows = counter_table(runs)
    predictor_rows = predictor_table(runs)
    verdict_block = verdicts(share)

    summary: Dict[str, Any] = {
        "design": {
            "traces": len(trace_names),
            "utilizations": list(UTILIZATIONS),
            "seeds": args.seeds,
            "requests": args.requests,
            "capacity": args.capacity,
            "scenarios": len(scenarios_by_sigma[REFERENCE_SIGMA]),
            "sigmas": list(SIGMAS),
            "modes": list(MODES),
            "arms": [dict(arm) for arm in ARMS],
            "policies": list(TIER_POLICIES),
            "reference_policies": list(TIER_INDEPENDENT),
            "runs": expected_runs,
        },
        "checks": {
            "scenario": scenario,
            "independence": independence,
            "e14": check_e14,
            "e15": check_e15,
            "analytic_zero": zero,
            "counts": counts,
        },
        "share": [{key: value for key, value in row.items() if key != "_share"} for row in share],
        "predictor": predictor_rows,
        "counters": counters_rows,
        "verdicts": verdict_block,
        "limits": LIMITS,
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "summary.md").write_text(render(summary), encoding="utf-8")

    for name in ("H17.1", "H17.2", "H17.3", "H17.4", "H17.5"):
        block = verdict_block[name]
        print(f"[e17] {name}: hits={block['hits']}/{block['cells']} "
              f"threshold={block['threshold']} passed={block['passed']}")
    print(f"[e17] wrote {runs_path} rows={len(runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
