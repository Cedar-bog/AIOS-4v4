"""E18：估计器超参数扫描与离线校准先验（离线、确定性）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E18。场景、档位语义与份额口径复用
`benchmark.experiments_trace_tier`（`make_scenario`、`with_mode` 的 `tiered`、以 `fifo`
归一的逐种子比值、均值之比），**只在预测器这一维变化**。默认配置 `dur_b256_w32` 必须与 E14
的 `tiered` 行逐位一致，`ref_flat` / `ref_fifo` / `ref_oracle` 必须与 E14 对应行逐位一致，
不一致即中止，不写出任何矩阵结果。份额口径另与 E15 的 `share_tiered` 逐格比对。

校准臂是**同形先验诊断**：校准数据由本项目自己的线性代价模型生成，因此它回答的是
"如果先验的函数形式恰好对，能拿回多少实现损失"，不是"离线校准在生产上有效"。

产物：`docs-4v4/results-v2/estimator-sweep/{runs.csv,summary.json,summary.md}`。
"""

import argparse
import csv
import json
import random
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from aios.scheduler.duration import CalibratedPredictor, DurationPredictor
from benchmark.experiments_trace_tier import (
    TIER_POLICIES,
    TRACES,
    UTILIZATIONS,
    diagnostics,
    spearman,
    with_mode,
)
from benchmark.experiments_trace_tier_ceiling import CountingPredictor, ceil_pow2
from benchmark.trace_replay import make_scenario, read_trace, replay

E14_RUNS = Path("docs-4v4/results-v2/trace-tier/runs.csv")
E15_SUMMARY = Path("docs-4v4/results-v2/trace-tier-ceiling/summary.json")
TOLERANCE = 1e-9

BUCKETS = (64, 128, 256, 512, 1024)
WINDOWS = (8, 32, 128)
PRIOR_STRENGTHS = (0.0, 4.0, 16.0)
DEFAULT_CONFIG = "dur_b256_w32"
CALIB_SEEDS = {"azure_code.csv": 1000, "azure_conv.csv": 1001}
COST_INTERCEPT_MS = 20.0
COST_CONTEXT_MS = 0.02
COST_OUTPUT_MS = 5.0
MISCALIB_OUTPUT_MS = 6.25
COST_SIGMA = 0.15
SELECTION_UTILIZATIONS = (0.65, 0.85)
VERIFICATION_UTILIZATIONS = (1.0, 1.5)
SELECTION_POLICY = "shortest"
IDENTITY_COLUMNS = ("trace", "seed", "utilization", "policy", "mode")
COUNTER_COLUMNS = (
    "predict_calls", "key_hits", "global_fallbacks", "prior_fallbacks", "cold_starts",
    "distinct_keys", "observe_calls", "key_hit_rate", "global_fallback_rate",
    "prior_fallback_rate", "cold_start_rate",
)


def config_specs() -> List[Dict[str, Any]]:
    """预注册的配置顺序；并列时按这个顺序取第一个，不偏向默认配置。"""
    specs: List[Dict[str, Any]] = []
    for bucket in BUCKETS:
        for window in WINDOWS:
            specs.append({
                "id": f"dur_b{bucket}_w{window}", "kind": "duration",
                "token_bucket": bucket, "window": window,
                "prior_strength": None, "calib": None,
            })
    for strength in PRIOR_STRENGTHS:
        specs.append({
            "id": f"calib_ps{int(strength)}", "kind": "calibrated",
            "token_bucket": 256, "window": 32,
            "prior_strength": strength, "calib": "same_form",
        })
    specs.append({
        "id": "miscalib_ps4", "kind": "calibrated",
        "token_bucket": 256, "window": 32,
        "prior_strength": 4.0, "calib": "miscalibrated",
    })
    return specs


CONFIG_SPECS = config_specs()
CONFIG_IDS = [spec["id"] for spec in CONFIG_SPECS]
CALIBRATED_IDS = [spec["id"] for spec in CONFIG_SPECS if spec["kind"] == "calibrated"]
DURATION_IDS = [spec["id"] for spec in CONFIG_SPECS if spec["kind"] == "duration"]


class CountingCalibrated(CalibratedPredictor):
    """`CalibratedPredictor` 的计数子类：返回值与父类逐位相同，只记录两条出口的次数。"""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.predict_calls = 0
        self.key_hits = 0
        self.prior_fallbacks = 0
        self.observe_calls = 0

    def predict(self, syscall: Any) -> float:
        key = self.key(syscall)
        with self._lock:
            if self._samples.get(key):
                self.key_hits += 1
            else:
                self.prior_fallbacks += 1
        self.predict_calls += 1
        return super().predict(syscall)

    def observe(self, syscall: Any, service_ms: float) -> None:
        self.observe_calls += 1
        super().observe(syscall, service_ms)

    def distinct_keys(self) -> int:
        with self._lock:
            return sum(1 for samples in self._samples.values() if samples)

    def counters(self) -> Dict[str, Any]:
        calls = self.predict_calls
        return {
            "predict_calls": calls,
            "key_hits": self.key_hits,
            "global_fallbacks": None,
            "prior_fallbacks": self.prior_fallbacks,
            "cold_starts": None,
            "distinct_keys": self.distinct_keys(),
            "observe_calls": self.observe_calls,
            "key_hit_rate": round(self.key_hits / calls, 6) if calls else None,
            "global_fallback_rate": None,
            "prior_fallback_rate": round(self.prior_fallbacks / calls, 6) if calls else None,
            "cold_start_rate": None,
        }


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


def calibration_data(pool: List[Tuple[int, int]], seed: int, output_ms: float) -> List[Dict[str, Any]]:
    """与 `make_scenario` 同构的历史数据生成：先 sample 再逐行 lognormvariate。"""
    rng = random.Random(seed)
    order = rng.sample(pool, len(pool))
    rows: List[Dict[str, Any]] = []
    for context, output in order:
        multiplier = rng.lognormvariate(0.0, COST_SIGMA)
        service = (COST_INTERCEPT_MS + COST_CONTEXT_MS * context + output_ms * output) / 1000.0 * multiplier
        rows.append({
            "context": context,
            "output": output,
            "service_s": service,
            "service_ms": service * 1000.0,
            "multiplier": multiplier,
        })
    return rows


def fit_prior(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """`service_ms ≈ a[声明档位] + b·context`；档位用部署时看得到的 ceil_pow2(output)。"""
    tiers = sorted({ceil_pow2(row["output"]) for row in rows})
    position = {tier: index for index, tier in enumerate(tiers)}
    design = np.zeros((len(rows), len(tiers) + 1), dtype=float)
    target = np.zeros(len(rows), dtype=float)
    for index, row in enumerate(rows):
        design[index, position[ceil_pow2(row["output"])]] = 1.0
        design[index, -1] = float(row["context"])
        target[index] = row["service_ms"]
    coefficients, *_ = np.linalg.lstsq(design, target, rcond=None)
    intercepts = {tier: float(coefficients[position[tier]]) for tier in tiers}
    counts: Dict[int, int] = {}
    for row in rows:
        counts[ceil_pow2(row["output"])] = counts.get(ceil_pow2(row["output"]), 0) + 1
    return {
        "intercepts": intercepts,
        "slope": float(coefficients[-1]),
        "default_intercept": float(fmean(row["service_ms"] for row in rows)),
        "tiers": tiers,
        "tier_rows": {tier: counts[tier] for tier in tiers},
        "rows": len(rows),
    }


def sampled_indices(count: int, seeds: int, size: int) -> set:
    union: set = set()
    for seed in range(seeds):
        union.update(random.Random(seed).sample(range(count), size))
    return union


def build_pool(trace: List[Tuple[int, int]], seeds: int, size: int) -> Tuple[List[Tuple[int, int]], Dict[str, Any]]:
    union = sampled_indices(len(trace), seeds, size)
    values = {trace[index] for index in union}
    excluded = set(union)
    extra = 0
    for index, pair in enumerate(trace):
        if index not in excluded and pair in values:
            excluded.add(index)
            extra += 1
    pool = [pair for index, pair in enumerate(trace) if index not in excluded]
    return pool, {
        "rows": len(trace),
        "sampled_union": len(union),
        "pool": len(pool),
        "duplicate_rows": len(trace) - len(set(trace)),
        "extra_excluded": extra,
        "overlap": len([index for index in range(len(trace))
                        if index not in excluded and index in union]),
        "value_overlap": len([pair for pair in pool if pair in values]),
    }


def index_reconstruction(traces: Dict[str, List[Tuple[int, int]]], seeds: int, size: int,
                         capacity: int) -> Dict[str, Any]:
    checked = 0
    mismatched: List[List[Any]] = []
    for name, trace in traces.items():
        for seed in range(seeds):
            indices = random.Random(seed).sample(range(len(trace)), size)
            requests, _ = make_scenario(trace, seed, size, UTILIZATIONS[0], capacity)
            expected = [trace[index] for index in indices]
            actual = [(item.context, item.output) for item in requests]
            checked += len(actual)
            if expected != actual:
                mismatched.append([name, seed])
    return {"rows_checked": checked, "mismatched": mismatched, "passed": not mismatched}


def visible_quantities(scenarios) -> Dict[str, Any]:
    checked = 0
    violations: List[List[Any]] = []
    for name, utilization, seed, requests, _ in scenarios:
        tiered = with_mode(requests, "tiered", name, seed)
        for item in tiered:
            checked += 1
            if DurationPredictor._prompt_tokens(item) != item.context:
                violations.append([name, utilization, seed, item.index, "prompt_tokens"])
            if DurationPredictor._max_tokens_bucket(item.max_new_tokens) != ceil_pow2(item.output):
                violations.append([name, utilization, seed, item.index, "tier"])
    return {"rows_checked": checked, "violations": violations[:20],
            "violation_count": len(violations), "passed": not violations}


def calibration_checks(name: str, pool: List[Tuple[int, int]], seed: int, capacity: int) -> Dict[str, Any]:
    same = calibration_data(pool, seed, COST_OUTPUT_MS)
    mis = calibration_data(pool, seed, MISCALIB_OUTPUT_MS)
    reference, _ = make_scenario(pool, seed, len(pool), 1.0, capacity)
    pairs_equal = [(item.context, item.output) for item in reference] == \
        [(row["context"], row["output"]) for row in same]
    services_equal = all(item.service == row["service_s"] for item, row in zip(reference, same))
    multipliers_equal = [row["multiplier"] for row in same] == [row["multiplier"] for row in mis]
    return {
        "trace": name,
        "rows": len(same),
        "pairs_equal": pairs_equal,
        "services_equal": services_equal,
        "multipliers_equal": multipliers_equal,
        "passed": pairs_equal and services_equal and multipliers_equal,
        "same": same,
        "mis": mis,
    }


def fit_checks(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    first = fit_prior(rows)
    second = fit_prior(rows)
    identical = (first["intercepts"] == second["intercepts"]
                 and first["slope"] == second["slope"]
                 and first["default_intercept"] == second["default_intercept"])
    return {"fit": first, "identical": identical, "passed": identical}


def ratio_table(runs: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str], List[float]]:
    fifo = {(row["trace"], row["utilization"], row["seed"]): row["mean_response_s"]
            for row in runs if row["policy"] == "fifo"}
    table: Dict[Tuple[str, float, str, str], List[float]] = {}
    for row in runs:
        if row["policy"] == "fifo":
            continue
        key = (row["trace"], row["utilization"], row["policy"], row["config"])
        table.setdefault(key, []).append(
            row["mean_response_s"] / fifo[(row["trace"], row["utilization"], row["seed"])])
    return table


def share_rows(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ratios = ratio_table(runs)
    mean_ratio = {key: fmean(values) for key, values in ratios.items()}
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows: List[Dict[str, Any]] = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            oracle_values = ratios[(trace_name, utilization, "oracle_shortest", "ref_oracle")]
            flat_values = ratios[(trace_name, utilization, policy, "ref_flat")]
            oracle_ratio = mean_ratio[(trace_name, utilization, "oracle_shortest", "ref_oracle")]
            flat_ratio = mean_ratio[(trace_name, utilization, policy, "ref_flat")]
            denominator = flat_ratio - oracle_ratio
            for spec in CONFIG_SPECS:
                config = spec["id"]
                values = ratios[(trace_name, utilization, policy, config)]
                config_ratio = mean_ratio[(trace_name, utilization, policy, config)]
                share = (flat_ratio - config_ratio) / denominator if denominator > 0 else None
                per_seed = []
                for index in range(len(flat_values)):
                    seed_denominator = flat_values[index] - oracle_values[index]
                    per_seed.append((flat_values[index] - values[index]) / seed_denominator
                                    if seed_denominator > 0 else None)
                better = sum(1 for index in range(len(flat_values))
                             if values[index] < flat_values[index])
                rows.append({
                    "trace": trace_name,
                    "utilization": utilization,
                    "policy": policy,
                    "config": config,
                    "kind": spec["kind"],
                    "token_bucket": spec["token_bucket"],
                    "window": spec["window"],
                    "prior_strength": spec["prior_strength"],
                    "calib": spec["calib"],
                    "flat_ratio": round(flat_ratio, 4),
                    "config_ratio": round(config_ratio, 4),
                    "oracle_ratio": round(oracle_ratio, 4),
                    "share": round(share, 4) if share is not None else None,
                    "share_seed_median": round(median([value for value in per_seed
                                                       if value is not None]), 4)
                    if any(value is not None for value in per_seed) else None,
                    "seeds_better_than_flat": better,
                    "seeds": len(flat_values),
                    "_share": share,
                })
    return rows


def predictor_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] in ("none", "oracle"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["config"]), []).append(row)
    rows: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        mae = [item["pred_mae_ms"] for item in items if item["pred_mae_ms"] is not None]
        rho = [item["pred_spearman"] for item in items if item["pred_spearman"] is not None]
        rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "config": key[3],
            "pred_mae_ms": round(fmean(mae), 3) if mae else None,
            "pred_spearman": round(fmean(rho), 4) if rho else None,
            "runs": len(items),
        })
    return rows


def counter_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] in ("none", "oracle"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["config"]), []).append(row)
    rows: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        entry: Dict[str, Any] = {"trace": key[0], "utilization": key[1], "policy": key[2],
                                 "config": key[3], "runs": len(items)}
        for column in COUNTER_COLUMNS:
            values = [item[column] for item in items if item[column] is not None]
            entry[column] = round(fmean(values), 6) if values else None
        rows.append(entry)
    return rows


def cross_check_e14(runs: List[Dict[str, Any]],
                    reference: Dict[Tuple[str, int, float, str, str], Dict[str, str]]) -> Dict[str, Any]:
    compared = 0
    rows = 0
    missing: List[List[Any]] = []
    mismatched: List[List[Any]] = []
    worst = 0.0
    worst_at: Optional[List[Any]] = None
    targets = {"ref_flat", DEFAULT_CONFIG, "ref_fifo", "ref_oracle"}
    for row in runs:
        if row["config"] not in targets:
            continue
        key = (row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"], row["mode"])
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


def share_consistency_e15(share: List[Dict[str, Any]], e15: Dict[str, Any]) -> Dict[str, Any]:
    mine = {(row["trace"], row["utilization"], row["policy"]): row
            for row in share if row["config"] == DEFAULT_CONFIG}
    checked = 0
    mismatched: List[List[Any]] = []
    worst = 0.0
    for row in e15["decomposition"]["rows"]:
        key = (row["trace"], float(row["utilization"]), row["policy"])
        local = mine.get(key)
        if local is None:
            mismatched.append([*key, "missing"])
            continue
        left, right = local["share"], row["share_tiered"]
        if left is None or right is None:
            mismatched.append([*key, "null", left, right])
            continue
        difference = abs(left - right)
        checked += 1
        worst = max(worst, difference)
        if difference > TOLERANCE:
            mismatched.append([*key, left, right])
    return {"cells_checked": len(e15["decomposition"]["rows"]), "values_checked": checked,
            "max_abs_diff": worst, "mismatched": mismatched,
            "passed": not mismatched and worst <= TOLERANCE}


def _index_share(share: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str], Dict[str, Any]]:
    return {(row["trace"], row["utilization"], row["policy"], row["config"]): row for row in share}


def _index_predictor(rows: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str], Dict[str, Any]]:
    return {(row["trace"], row["utilization"], row["policy"], row["config"]): row for row in rows}


def selection_metric(index, trace_names: List[str], config: str,
                     utilizations) -> Optional[float]:
    values: List[float] = []
    for trace_name in trace_names:
        for utilization in utilizations:
            row = index[(trace_name, utilization, SELECTION_POLICY, config)]
            if row["_share"] is None:
                return None
            values.append(row["_share"])
    return fmean(values)


def compare_cells(index, trace_names: List[str], config: str, other: str,
                  utilizations, column: str = "_share") -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for trace_name in trace_names:
        for utilization in utilizations:
            left = index[(trace_name, utilization, SELECTION_POLICY, config)][column]
            right = index[(trace_name, utilization, SELECTION_POLICY, other)][column]
            passed = (left is not None and right is not None
                      and left >= right - TOLERANCE)
            results.append({
                "trace": trace_name, "utilization": utilization,
                "value": round(left, 6) if left is not None else None,
                "other": round(right, 6) if right is not None else None,
                "delta": round(left - right, 6) if left is not None and right is not None else None,
                "passed": passed,
            })
    return results


def verdicts(share: List[Dict[str, Any]], predictor: List[Dict[str, Any]],
             trace_names: List[str]) -> Dict[str, Any]:
    index = _index_share(share)
    predictor_index = _index_predictor(predictor)

    metrics = {config: selection_metric(index, trace_names, config, SELECTION_UTILIZATIONS)
               for config in CONFIG_IDS}
    eligible = [(CONFIG_IDS.index(config), config, value)
                for config, value in metrics.items() if value is not None]
    selected: Optional[str] = None
    selected_value: Optional[float] = None
    if eligible:
        best = max(eligible, key=lambda item: (item[2], -item[0]))
        selected, selected_value = best[1], best[2]

    result: Dict[str, Any] = {
        "selection": {
            "policy": SELECTION_POLICY,
            "utilizations": list(SELECTION_UTILIZATIONS),
            "metric": {config: (round(value, 6) if value is not None else None)
                       for config, value in metrics.items()},
            "ineligible": [config for config, value in metrics.items() if value is None],
            "selected": selected,
            "selected_metric": round(selected_value, 6) if selected_value is not None else None,
        },
    }

    if selected is None:
        result["h18_1"] = {"status": "不可判定（选择集存在 null）", "cells": []}
        result["h18_2"] = {"status": "不可判定（无选中配置）", "cells": []}
    else:
        cells = compare_cells(index, trace_names, selected, DEFAULT_CONFIG,
                              VERIFICATION_UTILIZATIONS)
        degenerate = selected == DEFAULT_CONFIG
        result["h18_1"] = {
            "status": "不可判定（选中默认配置）" if degenerate
            else ("通过" if all(cell["passed"] for cell in cells) else "不通过"),
            "selected": selected,
            "cells": cells,
            "passed_cells": sum(1 for cell in cells if cell["passed"]),
        }
        mae_cells = []
        for trace_name in trace_names:
            for utilization in VERIFICATION_UTILIZATIONS:
                left = predictor_index[(trace_name, utilization, SELECTION_POLICY, selected)]["pred_mae_ms"]
                right = predictor_index[(trace_name, utilization, SELECTION_POLICY, DEFAULT_CONFIG)]["pred_mae_ms"]
                mae_cells.append({
                    "trace": trace_name, "utilization": utilization,
                    "value": left, "other": right,
                    "delta": round(left - right, 3) if left is not None and right is not None else None,
                    "passed": left is not None and right is not None and left < right,
                })
        result["h18_2"] = {
            "status": "通过" if all(cell["passed"] for cell in mae_cells) else "不通过",
            "selected": selected,
            "cells": mae_cells,
            "passed_cells": sum(1 for cell in mae_cells if cell["passed"]),
            "note": "选中默认配置时该判据恒为假；按预注册字面记为不通过。"
                    if degenerate else "",
        }

    calibrated_cells: Dict[str, Any] = {}
    calibrated_pass: List[str] = []
    for config in CALIBRATED_IDS:
        if config == "miscalib_ps4":
            continue
        cells = compare_cells(index, trace_names, config, DEFAULT_CONFIG, VERIFICATION_UTILIZATIONS)
        calibrated_cells[config] = cells
        if all(cell["passed"] for cell in cells):
            calibrated_pass.append(config)
    result["h18_3"] = {
        "status": "通过" if calibrated_pass else "不通过",
        "configs_passing": calibrated_pass,
        "cells": calibrated_cells,
    }

    duration_metrics = {config: metrics[config] for config in DURATION_IDS}
    if any(value is None for value in duration_metrics.values()):
        result["h18_4"] = {"status": "不可判定（选择集存在 null）"}
    else:
        bucket_means = {}
        for bucket in BUCKETS:
            values = [duration_metrics[f"dur_b{bucket}_w{window}"] for window in WINDOWS]
            bucket_means[bucket] = fmean(values)
        window_means = {}
        for window in WINDOWS:
            values = [duration_metrics[f"dur_b{bucket}_w{window}"] for bucket in BUCKETS]
            window_means[window] = fmean(values)
        bucket_range = max(bucket_means.values()) - min(bucket_means.values())
        window_range = max(window_means.values()) - min(window_means.values())
        result["h18_4"] = {
            "status": "通过" if bucket_range > window_range else "不通过",
            "bucket_means": {str(key): round(value, 6) for key, value in bucket_means.items()},
            "window_means": {str(key): round(value, 6) for key, value in window_means.items()},
            "bucket_range": round(bucket_range, 6),
            "window_range": round(window_range, 6),
        }

    miscalib_cells = compare_cells(index, trace_names, "miscalib_ps4", DEFAULT_CONFIG,
                                   VERIFICATION_UTILIZATIONS)
    result["h18_5"] = {
        "status": "通过" if all(cell["passed"] for cell in miscalib_cells) else "不通过",
        "cells": miscalib_cells,
        "passed_cells": sum(1 for cell in miscalib_cells if cell["passed"]),
    }

    verification_metrics = {config: selection_metric(index, trace_names, config,
                                                    VERIFICATION_UTILIZATIONS)
                           for config in CONFIG_IDS}
    result["diagnostics"] = {
        "verification_metric": {config: (round(value, 6) if value is not None else None)
                                for config, value in verification_metrics.items()},
        "winners_curse": {
            "selected": selected,
            "selected_selection": round(metrics[selected], 6) if selected and metrics[selected] is not None else None,
            "selected_verification": round(verification_metrics[selected], 6)
            if selected and verification_metrics[selected] is not None else None,
            "default_selection": round(metrics[DEFAULT_CONFIG], 6)
            if metrics[DEFAULT_CONFIG] is not None else None,
            "default_verification": round(verification_metrics[DEFAULT_CONFIG], 6)
            if verification_metrics[DEFAULT_CONFIG] is not None else None,
        },
        "ranking_spearman": _ranking_spearman(metrics, verification_metrics),
    }

    duration_eligible = [(DURATION_IDS.index(config), config, metrics[config])
                         for config in DURATION_IDS if metrics[config] is not None]
    duration_candidate: Optional[str] = None
    duration_cells: List[Dict[str, Any]] = []
    if duration_eligible:
        best = max(duration_eligible, key=lambda item: (item[2], -item[0]))
        duration_candidate = best[1]
        duration_cells = compare_cells(index, trace_names, duration_candidate, DEFAULT_CONFIG,
                                       VERIFICATION_UTILIZATIONS)
    bucket_verification: Dict[str, float] = {}
    for bucket in BUCKETS:
        values = [verification_metrics[f"dur_b{bucket}_w{window}"] for window in WINDOWS]
        if all(value is not None for value in values):
            bucket_verification[str(bucket)] = round(fmean(values), 6)
    window_verification: Dict[str, float] = {}
    for window in WINDOWS:
        values = [verification_metrics[f"dur_b{bucket}_w{window}"] for bucket in BUCKETS]
        if all(value is not None for value in values):
            window_verification[str(window)] = round(fmean(values), 6)
    result["diagnostics"]["deployable_candidate"] = {
        "note": "事后分析：把预注册的选择规则限制在 15 个 duration 配置上重复一次，"
                "得到不依赖任何离线先验的候选；不改变任何预注册判据。",
        "selected": duration_candidate,
        "selection_metric": round(metrics[duration_candidate], 6) if duration_candidate else None,
        "verification_cells": duration_cells,
        "passed_cells": sum(1 for cell in duration_cells if cell["passed"]),
    }
    result["diagnostics"]["bucket_means_verification"] = bucket_verification
    result["diagnostics"]["window_means_verification"] = window_verification
    result["diagnostics"]["rank_share_cells"] = rank_share_cells(share, predictor, trace_names)
    return result


def _ranking_spearman(selection: Dict[str, Optional[float]],
                      verification: Dict[str, Optional[float]]) -> Optional[float]:
    pairs = [(selection[config], verification[config]) for config in CONFIG_IDS
             if selection[config] is not None and verification[config] is not None]
    if len(pairs) < 2:
        return None
    return spearman([left for left, _ in pairs], [right for _, right in pairs])


def rank_share_cells(share: List[Dict[str, Any]], predictor: List[Dict[str, Any]],
                     trace_names: List[str]) -> List[Dict[str, Any]]:
    """事后诊断：格内 19 个配置上预测器秩相关与份额的秩相关，以及该格的 oracle 差距。"""
    index = _index_share(share)
    predictor_index = _index_predictor(predictor)
    utilizations = sorted({row["utilization"] for row in share})
    rows: List[Dict[str, Any]] = []
    for trace_name in trace_names:
        for utilization in utilizations:
            for policy in TIER_POLICIES:
                pairs = []
                for config in CONFIG_IDS:
                    cell = index[(trace_name, utilization, policy, config)]
                    quality = predictor_index[(trace_name, utilization, policy, config)]["pred_spearman"]
                    if cell["_share"] is not None and quality is not None:
                        pairs.append((quality, cell["_share"]))
                reference = index[(trace_name, utilization, policy, DEFAULT_CONFIG)]
                rows.append({
                    "trace": trace_name, "utilization": utilization, "policy": policy,
                    "configs": len(pairs),
                    "spearman": round(spearman([left for left, _ in pairs],
                                               [right for _, right in pairs]), 6)
                    if len(pairs) >= 2 else None,
                    "oracle_gap": round(reference["flat_ratio"] - reference["oracle_ratio"], 4),
                })
    return rows


def analytic_gap(share: List[Dict[str, Any]], e15: Dict[str, Any]) -> List[Dict[str, Any]]:
    """每个配置与 E15 解析上界对照；`share_impl = share / share_info` 与 E15 同定义。"""
    info = {(row["trace"], float(row["utilization"]), row["policy"]): row
            for row in e15["decomposition"]["rows"]}
    rows: List[Dict[str, Any]] = []
    for row in share:
        reference = info.get((row["trace"], float(row["utilization"]), row["policy"]))
        if reference is None or reference["share_info"] is None or row["share"] is None:
            continue
        share_impl = row["share"] / reference["share_info"] if reference["share_info"] > 0 else None
        rows.append({
            "trace": row["trace"], "utilization": row["utilization"], "policy": row["policy"],
            "config": row["config"], "share": row["share"],
            "share_info": reference["share_info"],
            "gap": round(reference["share_info"] - row["share"], 4),
            "share_impl": round(share_impl, 4) if share_impl is not None else None,
        })
    return rows


def render(summary: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    design = summary["design"]
    add("# E18：估计器超参数扫描与离线校准先验")
    add("")
    add("预注册：`docs-4v4/results-v2/PREREG_v2.md` §E18。本文件由 "
        "`benchmark/experiments_estimator_sweep.py` 生成，数值与 `summary.json`、`runs.csv` 同源。")
    add("")
    add("## 一、设计")
    add("")
    add(f"- trace：{', '.join(design['traces'])}；ρ：{design['utilizations']}；"
        f"seed：{design['seeds']}；每场景请求数：{design['requests_per_run']}；capacity：{design['capacity']}")
    add(f"- 配置数：{design['configs']}（duration 网格 {len(DURATION_IDS)} + 校准臂 "
        f"{len(CALIBRATED_IDS)}）；策略：{design['tier_policies']}；运行数：{design['runs']}")
    add(f"- 选择集：`{SELECTION_POLICY}` × ρ ∈ {list(SELECTION_UTILIZATIONS)}；"
        f"验证集：`{SELECTION_POLICY}` × ρ ∈ {list(VERIFICATION_UTILIZATIONS)}；`hrrn` 只报告。")
    add("- 份额口径与 E14/E15 相同：逐种子以同一 (trace, ρ, seed) 的 `fifo` 归一，"
        "`share = (mean(ref_flat) − mean(config)) / (mean(ref_flat) − mean(ref_oracle))`。")
    add("")
    add("## 二、校验")
    add("")
    add("| 校验 | 结果 | 细节 |")
    add("| --- | --- | --- |")
    check = summary["checks"]
    add(f"| 1 默认配置与 E14 逐位一致 | {check['e14_cross_check']['passed']} | "
        f"rows={check['e14_cross_check']['rows_compared']} "
        f"values={check['e14_cross_check']['values_compared']} "
        f"missing={len(check['e14_cross_check']['missing_rows'])} "
        f"mismatched={len(check['e14_cross_check']['mismatched_values'])} "
        f"max_diff={check['e14_cross_check']['max_abs_diff']:.3e} |")
    add(f"| 2 份额口径与 E15 一致 | {check['e15_share_consistency']['passed']} | "
        f"cells={check['e15_share_consistency']['cells_checked']} "
        f"values={check['e15_share_consistency']['values_checked']} "
        f"max_diff={check['e15_share_consistency']['max_abs_diff']:.3e} |")
    add(f"| 3 索引重建 | {check['index_reconstruction']['passed']} | "
        f"rows={check['index_reconstruction']['rows_checked']} "
        f"mismatched={len(check['index_reconstruction']['mismatched'])} |")
    for name, item in check["pools"].items():
        add(f"| 4 池与实验池不相交（{name}） | {item['overlap'] == 0 and item['value_overlap'] == 0} | "
            f"rows={item['rows']} union={item['sampled_union']} pool={item['pool']} "
            f"duplicate_rows={item['duplicate_rows']} extra_excluded={item['extra_excluded']} "
            f"overlap={item['overlap']} value_overlap={item['value_overlap']} |")
    for name, item in check["calibration"].items():
        add(f"| 5/6 校准数据（{name}） | {item['passed']} | "
            f"rows={item['rows']} pairs_equal={item['pairs_equal']} "
            f"services_equal={item['services_equal']} multipliers_equal={item['multipliers_equal']} |")
    for name, arms in check["fits"].items():
        for arm, item in arms.items():
            add(f"| 7 拟合确定性（{name} / {arm}） | {item['identical']} | "
                f"rows={item['fit']['rows']} slope={item['fit']['slope']:.6f} "
                f"default_intercept={item['fit']['default_intercept']:.3f} |")
    add(f"| 8 预测器可见量口径 | {check['visible_quantities']['passed']} | "
        f"rows={check['visible_quantities']['rows_checked']} "
        f"violations={check['visible_quantities']['violation_count']} |")
    add("")
    add("## 三、校准拟合")
    add("")
    add("| trace | 臂 | 档位 | 截距(ms) | 档位行数 |")
    add("| --- | --- | --- | --- | --- |")
    for name, arms in summary["fits"].items():
        for arm, fit in arms.items():
            for tier in fit["tiers"]:
                add(f"| {name} | {arm} | {tier} | {fit['intercepts'][tier]:.3f} | "
                    f"{fit['tier_rows'][tier]} |")
    add("")
    for name, arms in summary["fits"].items():
        for arm, fit in arms.items():
            add(f"- {name} / {arm}：slope={fit['slope']:.6f} ms/token，"
                f"default_intercept={fit['default_intercept']:.3f} ms，池行数={fit['rows']}")
    add("")
    add("## 四、选择集与验证集（`shortest`，share 均值）")
    add("")
    add("| 配置 | 选择集均值 | 验证集均值 | 差（选择−验证） |")
    add("| --- | --- | --- | --- |")
    selection = summary["verdicts"]["selection"]["metric"]
    verification = summary["verdicts"]["diagnostics"]["verification_metric"]
    for config in CONFIG_IDS:
        left, right = selection[config], verification[config]
        delta = round(left - right, 6) if left is not None and right is not None else None
        add(f"| {config} | {left} | {right} | {delta} |")
    add("")
    add(f"选中配置：`{summary['verdicts']['selection']['selected']}`"
        f"（选择集均值 {summary['verdicts']['selection']['selected_metric']}）；"
        f"不可选配置：{summary['verdicts']['selection']['ineligible']}。")
    add("")
    add("## 五、判定")
    add("")
    verdicts_block = summary["verdicts"]
    for key, title in (("h18_1", "H18.1（验证性）"), ("h18_2", "H18.2（探索性）"),
                       ("h18_3", "H18.3（探索性）"), ("h18_4", "H18.4（探索性，机制）"),
                       ("h18_5", "H18.5（探索性，鲁棒性）")):
        block = verdicts_block[key]
        add(f"### {title}：{block['status']}")
        add("")
        if key in ("h18_1", "h18_2", "h18_5"):
            add("| trace | ρ | 选中/该臂 | 默认 | 差 | 满足 |")
            add("| --- | --- | --- | --- | --- | --- |")
            for cell in block["cells"]:
                add(f"| {cell['trace']} | {cell['utilization']} | {cell['value']} | "
                    f"{cell['other']} | {cell['delta']} | {cell['passed']} |")
            add("")
            if block.get("note"):
                add(block["note"])
                add("")
        elif key == "h18_3":
            add(f"通过的校准臂配置：{block['configs_passing']}")
            add("")
            for config, cells in block["cells"].items():
                add(f"- `{config}`：" + "；".join(
                    f"{cell['trace']}@{cell['utilization']} {cell['value']} vs {cell['other']} "
                    f"({'满足' if cell['passed'] else '不满足'})" for cell in cells))
            add("")
        else:
            add(f"- bucket 方向均值：{block.get('bucket_means')}")
            add(f"- window 方向均值：{block.get('window_means')}")
            add(f"- bucket 极差 {block.get('bucket_range')} vs window 极差 {block.get('window_range')}")
            add("")
    add("## 六、只报告的诊断")
    add("")
    diagnostics = verdicts_block["diagnostics"]
    curse = diagnostics["winners_curse"]
    add(f"- 赢家诅咒：选中配置 `{curse['selected']}` 选择集 {curse['selected_selection']} → "
        f"验证集 {curse['selected_verification']}；默认配置 {curse['default_selection']} → "
        f"{curse['default_verification']}。")
    add(f"- 选择集排名与验证集排名的 Spearman：{diagnostics['ranking_spearman']}")
    add(f"- 验证集上的 bucket 均值：{diagnostics['bucket_means_verification']}；"
        f"window 均值：{diagnostics['window_means_verification']}")
    candidate = diagnostics["deployable_candidate"]
    add("")
    add("### 可部署候选（事后分析，不改变任何预注册判据）")
    add("")
    add(f"- {candidate['note']}")
    add(f"- 选中：`{candidate['selected']}`（选择集均值 {candidate['selection_metric']}）；"
        f"验证集 {candidate['passed_cells']}/4 格不低于默认。")
    add("")
    add("| trace | ρ | 候选 | 默认 | 差 | 满足 |")
    add("| --- | --- | --- | --- | --- | --- |")
    for cell in candidate["verification_cells"]:
        add(f"| {cell['trace']} | {cell['utilization']} | {cell['value']} | "
            f"{cell['other']} | {cell['delta']} | {cell['passed']} |")
    add("")
    add("### 与 E15 解析上界的对照（`share_impl = share / share_info`）")
    add("")
    add("下表只列默认、选中、可部署候选与两个校准臂；`summary.json` 的 `analytic_gap` "
        "含全部 19 个配置 × 16 格。")
    add("")
    add("| trace | ρ | policy | 配置 | share | share_info | share_impl |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    shown = {DEFAULT_CONFIG, verdicts_block["selection"]["selected"],
             candidate["selected"], "calib_ps4", "miscalib_ps4"}
    for row in summary["analytic_gap"]:
        if row["config"] in shown:
            add(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['config']} | "
                f"{row['share']} | {row['share_info']} | {row['share_impl']} |")
    add("")
    add("### 秩相关与份额的关系、以及各格的 oracle 差距（事后诊断，不改变任何预注册判据）")
    add("")
    add("| trace | ρ | policy | 配置数 | 秩相关(Spearman) | oracle 差距 |")
    add("| --- | --- | --- | --- | --- | --- |")
    for row in diagnostics["rank_share_cells"]:
        add(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['configs']} | "
            f"{row['spearman']} | {row['oracle_gap']} |")
    add("")
    add("## 七、份额明细")
    add("")
    add("| trace | ρ | policy | 配置 | flat | config | oracle | share | 逐种子中位 | 优于 flat 的种子数 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["share_rows"]:
        add(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['config']} | "
            f"{row['flat_ratio']} | {row['config_ratio']} | {row['oracle_ratio']} | {row['share']} | "
            f"{row['share_seed_median']} | {row['seeds_better_than_flat']}/{row['seeds']} |")
    add("")
    add("## 八、预测器质量")
    add("")
    add("| trace | ρ | policy | 配置 | MAE(ms) | Spearman |")
    add("| --- | --- | --- | --- | --- | --- |")
    for row in summary["predictor"]:
        add(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['config']} | "
            f"{row['pred_mae_ms']} | {row['pred_spearman']} |")
    add("")
    add("## 九、计数器")
    add("")
    add("| trace | ρ | policy | 配置 | 预测次数 | 键命中 | 全局回退 | 先验回退 | 冷启动 | 键数 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["counters"]:
        add(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['config']} | "
            f"{row['predict_calls']} | {row['key_hits']} | {row['global_fallbacks']} | "
            f"{row['prior_fallbacks']} | {row['cold_starts']} | {row['distinct_keys']} |")
    add("")
    add("## 十、局限")
    add("")
    add("1. 校准数据由本项目自己的线性代价模型生成，校准臂是**同形先验诊断**，"
        "不能作为\"离线校准在生产上有效\"的证据。")
    add("2. 错配臂只测了一个方向（输出系数 ×1.25），没有测截距、上下文系数或噪声强度方向的错配。")
    add("3. 判据只覆盖 `shortest`；`hrrn` 只报告，不参与选择与判定。")
    add("4. 池的规模由 trace 决定（code 与 conv 不同），拟合精度不可直接跨 trace 比较。")
    add("5. 选择集与验证集都在同两条 trace 上，只隔离了 ρ，不隔离 trace 本身。")
    add("6. 份额是差值之比；选择集两格的 oracle 差距很小（见第六节的表），"
        "因此选中配置的排序对这两格高度敏感，不能读作\"错配先验优于同形先验\"。")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/estimator-sweep"))
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()

    traces = {name: read_trace(path) for name, path in TRACES.items()}
    trace_names = sorted(traces)
    reference = {}
    with E14_RUNS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            reference[(row["trace"], int(row["seed"]), float(row["utilization"]),
                       row["policy"], row["mode"])] = row
    e15 = json.loads(E15_SUMMARY.read_text(encoding="utf-8"))

    scenarios = []
    for name in trace_names:
        trace = traces[name]
        for utilization in UTILIZATIONS:
            for seed in range(args.seeds):
                requests, rate = make_scenario(trace, seed, args.requests, utilization, args.capacity)
                scenarios.append((name, utilization, seed, requests, rate))

    reconstruction = index_reconstruction(traces, args.seeds, args.requests, args.capacity)
    print(f"[e18] index reconstruction: rows={reconstruction['rows_checked']} "
          f"mismatched={len(reconstruction['mismatched'])} passed={reconstruction['passed']}")
    if not reconstruction["passed"]:
        raise SystemExit("[e18] 索引重建校验未通过，中止（未写出任何矩阵结果）")

    visible = visible_quantities(scenarios)
    print(f"[e18] visible quantities: rows={visible['rows_checked']} "
          f"violations={visible['violation_count']} passed={visible['passed']}")
    if not visible["passed"]:
        raise SystemExit("[e18] 预测器可见量口径校验未通过，中止（未写出任何矩阵结果）")

    pools: Dict[str, List[Tuple[int, int]]] = {}
    pool_stats: Dict[str, Dict[str, Any]] = {}
    for name in trace_names:
        pool, stats = build_pool(traces[name], args.seeds, args.requests)
        pools[name] = pool
        pool_stats[name] = stats
        print(f"[e18] pool {name}: rows={stats['rows']} union={stats['sampled_union']} "
              f"pool={stats['pool']} duplicate_rows={stats['duplicate_rows']} "
              f"extra_excluded={stats['extra_excluded']} overlap={stats['overlap']} "
              f"value_overlap={stats['value_overlap']}")
        if stats["overlap"] or stats["value_overlap"]:
            raise SystemExit("[e18] 校准池与实验池相交，中止（未写出任何矩阵结果）")

    calibration: Dict[str, Dict[str, Any]] = {}
    fits: Dict[str, Dict[str, Any]] = {}
    fit_reports: Dict[str, Dict[str, Any]] = {}
    for name in trace_names:
        check = calibration_checks(name, pools[name], CALIB_SEEDS[name], args.capacity)
        calibration[name] = {key: value for key, value in check.items() if key not in ("same", "mis")}
        print(f"[e18] calibration data {name}: rows={check['rows']} pairs_equal={check['pairs_equal']} "
              f"services_equal={check['services_equal']} multipliers_equal={check['multipliers_equal']} "
              f"passed={check['passed']}")
        if not check["passed"]:
            raise SystemExit("[e18] 校准数据校验未通过，中止（未写出任何矩阵结果）")
        same_fit = fit_checks(check["same"])
        mis_fit = fit_checks(check["mis"])
        print(f"[e18] fit determinism {name}: same={same_fit['identical']} mis={mis_fit['identical']}")
        if not (same_fit["passed"] and mis_fit["passed"]):
            raise SystemExit("[e18] 拟合不确定性，中止（未写出任何矩阵结果）")
        fits[name] = {"same_form": same_fit["fit"], "miscalibrated": mis_fit["fit"]}
        fit_reports[name] = {"same_form": same_fit, "miscalibrated": mis_fit}

    runs: List[Dict[str, Any]] = []
    for name, utilization, seed, requests, rate in scenarios:
        for policy, config in (("fifo", "ref_fifo"), ("oracle_shortest", "ref_oracle")):
            records: List[Dict[str, Any]] = []
            metrics = replay(requests, policy, args.capacity, records=records)
            mae, rho = diagnostics(records)
            row = {
                "trace": name, "seed": seed, "utilization": utilization,
                "arrival_rps": round(rate, 4), "capacity": args.capacity,
                "policy": policy, "config": config, "mode": "tier_independent",
                "predictor_kind": "none" if policy == "fifo" else "oracle",
                "token_bucket": None, "window": None, "prior_strength": None, "calib": None,
                "pred_mae_ms": mae, "pred_spearman": rho,
            }
            for column in COUNTER_COLUMNS:
                row[column] = None
            runs.append({**row, **metrics})

        flat_requests = with_mode(requests, "flat", name, seed)
        tiered_requests = with_mode(requests, "tiered", name, seed)
        for policy in TIER_POLICIES:
            records = []
            predictor: Any = CountingPredictor(cold_start_ms=500.0, token_bucket=256, window=32)
            metrics = replay(flat_requests, policy, args.capacity, records=records, predictor=predictor)
            mae, rho = diagnostics(records)
            counters = predictor.counters()
            row = {
                "trace": name, "seed": seed, "utilization": utilization,
                "arrival_rps": round(rate, 4), "capacity": args.capacity,
                "policy": policy, "config": "ref_flat", "mode": "flat",
                "predictor_kind": "duration",
                "token_bucket": 256, "window": 32, "prior_strength": None, "calib": None,
                "pred_mae_ms": mae, "pred_spearman": rho,
            }
            for column in COUNTER_COLUMNS:
                row[column] = counters.get(column)
            runs.append({**row, **metrics})

        for spec in CONFIG_SPECS:
            for policy in TIER_POLICIES:
                records = []
                if spec["kind"] == "duration":
                    predictor = CountingPredictor(cold_start_ms=500.0,
                                                  token_bucket=spec["token_bucket"],
                                                  window=spec["window"])
                    kind = "duration"
                else:
                    fit = fits[name][spec["calib"]]
                    predictor = CountingCalibrated(
                        intercepts=fit["intercepts"], slope=fit["slope"],
                        default_intercept=fit["default_intercept"],
                        prior_strength=spec["prior_strength"],
                        window=spec["window"], token_bucket=spec["token_bucket"])
                    kind = "calibrated"
                metrics = replay(tiered_requests, policy, args.capacity, records=records,
                                 predictor=predictor)
                counters = predictor.counters()
                mae, rho = diagnostics(records)
                row = {
                    "trace": name, "seed": seed, "utilization": utilization,
                    "arrival_rps": round(rate, 4), "capacity": args.capacity,
                    "policy": policy, "config": spec["id"], "mode": "tiered",
                    "predictor_kind": kind,
                    "token_bucket": spec["token_bucket"], "window": spec["window"],
                    "prior_strength": spec["prior_strength"], "calib": spec["calib"],
                    "pred_mae_ms": mae, "pred_spearman": rho,
                }
                for column in COUNTER_COLUMNS:
                    row[column] = counters.get(column)
                runs.append({**row, **metrics})

    check = cross_check_e14(runs, reference)
    print(f"[e18] e14 cross-check: rows={check['rows_compared']} values={check['values_compared']} "
          f"missing={len(check['missing_rows'])} mismatched={len(check['mismatched_values'])} "
          f"max_diff={check['max_abs_diff']:.3e} passed={check['passed']}")
    if not check["passed"]:
        raise SystemExit("[e18] 与 E14 的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    share = share_rows(runs)
    consistency = share_consistency_e15(share, e15)
    print(f"[e18] e15 share consistency: cells={consistency['cells_checked']} "
          f"values={consistency['values_checked']} max_diff={consistency['max_abs_diff']:.3e} "
          f"passed={consistency['passed']}")
    if not consistency["passed"]:
        raise SystemExit("[e18] 份额口径与 E15 不一致，中止（未写出任何矩阵结果）")

    predictor_rows = predictor_table(runs)
    counters_rows = counter_table(runs)
    verdict_block = verdicts(share, predictor_rows, trace_names)
    gap_rows = analytic_gap(share, e15)

    summary: Dict[str, Any] = {
        "design": {
            "traces": trace_names, "utilizations": list(UTILIZATIONS), "seeds": args.seeds,
            "requests_per_run": args.requests, "capacity": args.capacity,
            "configs": len(CONFIG_SPECS), "config_ids": CONFIG_IDS,
            "tier_policies": list(TIER_POLICIES),
            "selection_policy": SELECTION_POLICY,
            "selection_utilizations": list(SELECTION_UTILIZATIONS),
            "verification_utilizations": list(VERIFICATION_UTILIZATIONS),
            "runs": len(runs),
        },
        "checks": {
            "e14_cross_check": check,
            "e15_share_consistency": consistency,
            "index_reconstruction": reconstruction,
            "visible_quantities": visible,
            "pools": pool_stats,
            "calibration": calibration,
            "fits": {name: {arm: {"identical": report[arm]["identical"], "fit": report[arm]["fit"]}
                            for arm in report} for name, report in fit_reports.items()},
        },
        "fits": fits,
        "share_rows": [{key: value for key, value in row.items() if not key.startswith("_")}
                       for row in share],
        "predictor": predictor_rows,
        "counters": counters_rows,
        "analytic_gap": gap_rows,
        "verdicts": verdict_block,
    }

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "runs.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "summary.md").write_text(render(summary), encoding="utf-8")
    print(f"[e18] configs={len(CONFIG_SPECS)} runs={len(runs)} -> {args.out}")
    for key in ("h18_1", "h18_2", "h18_3", "h18_4", "h18_5"):
        print(f"[e18] {key}: {verdict_block[key]['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
