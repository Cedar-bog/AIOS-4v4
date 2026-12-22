"""E15：trace 上的信息上界与估计器实现损失（离线、确定性）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E15。场景、档位语义与噪声随机源直接复用
`benchmark.experiments_trace_tier`，只在"预测器"这一维上变化；`cross_check` 比对 E14 全部
**800 行、18240 个数值**（覆盖范围比预注册写的 640 行更广，见 PREREG_v2.md §E15 校验 1 的
算术更正），任何一行不一致即中止，不写出任何矩阵结果。

产物：`docs-4v4/results-v2/trace-tier-ceiling/{runs.csv,summary.json,summary.md}`。
"""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Tuple

from aios.scheduler.duration import DurationPredictor
from benchmark.experiments_trace_tier import (
    MODES as E14_MODES,
    TIER_INDEPENDENT,
    TIER_POLICIES,
    TRACES,
    UTILIZATIONS,
    _ratio_table,
    diagnostics,
    with_mode,
)
from benchmark.trace_replay import Request, make_scenario, read_trace, replay

E14_RUNS = Path("docs-4v4/results-v2/trace-tier/runs.csv")
E14_SUMMARY = Path("docs-4v4/results-v2/trace-tier/summary.json")
DURATION_MODES = ("flat", "tiered", "tiered_slack1", "tiered_noisy_0.3", "tiered_noisy_1.0")
ANALYTIC_MODE = "tiered_analytic"
ALL_MODES = DURATION_MODES + (ANALYTIC_MODE,)
PREDICTOR_KIND = {"fifo": "none", "oracle_shortest": "oracle"}
TOLERANCE = 1e-9
UNBIASED_TOLERANCE = 0.05
IDENTITY_COLUMNS = ("trace", "seed", "utilization", "policy", "mode")
H15_1_THRESHOLD = 0.8
H15_2_THRESHOLD = 0.7
H15_3_CELLS = 12
H15_4_CELLS = 12
H15_3_KEY_RATIO = 1.5
H15_3_FALLBACK_RATIO = 2.0


def ceil_pow2(value: int) -> int:
    return 1 << (max(1, int(value)) - 1).bit_length()


class CountingPredictor(DurationPredictor):
    """`DurationPredictor` 的计数子类：返回值与父类逐位相同，只记录三种出口的次数。"""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.predict_calls = 0
        self.key_hits = 0
        self.global_fallbacks = 0
        self.cold_starts = 0
        self.observe_calls = 0

    def predict(self, syscall: Any) -> float:
        key = self.key(syscall)
        with self._lock:
            if self._samples.get(key):
                self.key_hits += 1
            elif self._global:
                self.global_fallbacks += 1
            else:
                self.cold_starts += 1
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
            "global_fallbacks": self.global_fallbacks,
            "cold_starts": self.cold_starts,
            "distinct_keys": self.distinct_keys(),
            "observe_calls": self.observe_calls,
            "key_hit_rate": round(self.key_hits / calls, 6) if calls else None,
            "global_fallback_rate": round(self.global_fallbacks / calls, 6) if calls else None,
            "cold_start_rate": round(self.cold_starts / calls, 6) if calls else None,
        }


class AnalyticPredictor:
    """只用准入可见字段的条件期望服务时间（ms）。无状态、不在线学习。

    系数与 σ 取自 `make_scenario` 的代价模型，因此这是信息上界构造，不是可部署设计。
    """

    INTERCEPT_MS = 20.0
    CONTEXT_MS_PER_TOKEN = 0.02
    OUTPUT_MS_PER_TOKEN = 5.0
    SIGMA = 0.15

    def predict(self, syscall: Any) -> float:
        query = getattr(syscall, "query", None)
        prompt_tokens = DurationPredictor._prompt_tokens(syscall)
        max_tokens = int(getattr(query, "max_new_tokens", 0) or 0)
        base = (self.INTERCEPT_MS
                + self.CONTEXT_MS_PER_TOKEN * prompt_tokens
                + self.OUTPUT_MS_PER_TOKEN * max_tokens)
        return base * math.exp(self.SIGMA ** 2 / 2.0)

    def observe(self, syscall: Any, service_ms: float) -> None:
        return None


def build_requests(requests, mode: str, trace_name: str, seed: int) -> List[Request]:
    if mode == "tiered_slack1":
        return [Request(item.index, item.arrival, item.context, item.output, item.service,
                        2 * ceil_pow2(item.output)) for item in requests]
    if mode == ANALYTIC_MODE:
        return with_mode(requests, "tiered", trace_name, seed)
    return with_mode(requests, mode, trace_name, seed)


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
    return float(value)


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def load_e14_runs(path: Path) -> Dict[Tuple[str, int, float, str, str], Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return {(row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"], row["mode"]): row
                for row in csv.DictReader(handle)}


def cross_check(runs: List[Dict[str, Any]], reference: Dict[Tuple[str, int, float, str, str], Dict[str, str]]) -> Dict[str, Any]:
    compared = 0
    rows = 0
    missing: List[List[Any]] = []
    mismatched: List[List[Any]] = []
    worst = 0.0
    worst_at: Optional[List[Any]] = None
    for row in runs:
        mode = row["mode"]
        if mode not in E14_MODES and mode != "tier_independent":
            continue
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


def share_consistency(runs: List[Dict[str, Any]], e14_summary: Dict[str, Any]) -> Dict[str, Any]:
    mine = {(row["trace"], float(row["utilization"]), row["policy"], row["mode"]): row
            for row in share_table(runs)}
    checked = 0
    mismatched: List[List[Any]] = []
    worst = 0.0
    for row in e14_summary["share_rows"]:
        key = (row["trace"], float(row["utilization"]), row["policy"], row["mode"])
        local = mine.get(key)
        if local is None:
            mismatched.append([*key, "missing"])
            continue
        for column in ("flat_ratio", "mode_ratio", "oracle_ratio", "share", "share_seed_median"):
            left, right = _number(local.get(column)), _number(row.get(column))
            if left is None and right is None:
                continue
            if left is None or right is None:
                mismatched.append([*key, column, left, right])
                continue
            difference = abs(left - right)
            checked += 1
            worst = max(worst, difference)
            if difference > TOLERANCE:
                mismatched.append([*key, column, left, right])
    return {"cells_checked": len(e14_summary["share_rows"]), "values_checked": checked,
            "max_abs_diff": worst, "mismatched": mismatched,
            "passed": not mismatched and worst <= TOLERANCE}


def bucket_identity(traces: Dict[str, List[Tuple[int, int]]]) -> Dict[str, Any]:
    checked = 0
    violations: List[List[Any]] = []
    for name, rows in traces.items():
        for context, output in rows:
            checked += 1
            if DurationPredictor._max_tokens_bucket(output) != ceil_pow2(output):
                violations.append([name, context, output])
            if DurationPredictor._max_tokens_bucket(2 * ceil_pow2(output)) != 2 * ceil_pow2(output):
                violations.append([name, context, output, "slack1"])
    return {"samples_checked": checked, "violations": violations, "passed": not violations}


def analytic_unbiasedness(scenarios, seeds_note: str = "") -> Dict[str, Any]:
    predictor = AnalyticPredictor()
    ratios: List[float] = []
    worst = 0.0
    worst_at: Optional[List[Any]] = None
    for trace_name, utilization, seed, requests in scenarios:
        tiered = build_requests(requests, ANALYTIC_MODE, trace_name, seed)
        local = [predictor.predict(item) / (item.service * 1000.0) for item in tiered]
        value = fmean(local)
        ratios.append(value)
        if abs(value - 1.0) > worst:
            worst = abs(value - 1.0)
            worst_at = [trace_name, utilization, seed]
    return {
        "scenarios": len(ratios),
        "mean_ratio": round(fmean(ratios), 6),
        "max_abs_deviation": round(worst, 6),
        "worst_at": worst_at,
        "expected_ratio": round(math.exp(AnalyticPredictor.SIGMA ** 2), 6),
        "tolerance": UNBIASED_TOLERANCE,
        "passed": worst <= UNBIASED_TOLERANCE,
        "note": seeds_note,
    }


def share_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ratios = _ratio_table(runs)
    mean_ratio = {key: fmean(values) for key, values in ratios.items()}
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows: List[Dict[str, Any]] = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            oracle_key = (trace_name, utilization, "oracle_shortest", "tier_independent")
            flat_key = (trace_name, utilization, policy, "flat")
            oracle_ratio = mean_ratio[oracle_key]
            flat_ratio = mean_ratio[flat_key]
            denominator = flat_ratio - oracle_ratio
            for mode in ALL_MODES:
                mode_key = (trace_name, utilization, policy, mode)
                mode_ratio = mean_ratio[mode_key]
                share = (flat_ratio - mode_ratio) / denominator if denominator > 0 else None
                per_seed = []
                for index in range(len(ratios[flat_key])):
                    seed_denominator = ratios[flat_key][index] - ratios[oracle_key][index]
                    per_seed.append((ratios[flat_key][index] - ratios[mode_key][index]) / seed_denominator
                                    if seed_denominator > 0 else None)
                better = sum(1 for index in range(len(ratios[flat_key]))
                             if ratios[mode_key][index] < ratios[flat_key][index])
                rows.append({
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
                    "_flat_unrounded": flat_ratio,
                    "_mode_unrounded": mode_ratio,
                    "_oracle_unrounded": oracle_ratio,
                })
    return rows


def decomposition(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    ratios = _ratio_table(runs)
    mean_ratio = {key: fmean(values) for key, values in ratios.items()}
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows: List[Dict[str, Any]] = []
    identity_worst = 0.0
    identity_violations: List[List[Any]] = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            flat = mean_ratio[(trace_name, utilization, policy, "flat")]
            tiered = mean_ratio[(trace_name, utilization, policy, "tiered")]
            analytic = mean_ratio[(trace_name, utilization, policy, ANALYTIC_MODE)]
            oracle = mean_ratio[(trace_name, utilization, "oracle_shortest", "tier_independent")]
            share_tiered = (flat - tiered) / (flat - oracle) if flat - oracle > 0 else None
            share_info = (flat - analytic) / (flat - oracle) if flat - oracle > 0 else None
            share_impl = (flat - tiered) / (flat - analytic) if flat - analytic > 0 else None
            identity_gap = None
            if share_tiered is not None and share_info is not None and share_impl is not None:
                identity_gap = abs(share_info * share_impl - share_tiered)
                identity_worst = max(identity_worst, identity_gap)
                if identity_gap > TOLERANCE:
                    identity_violations.append([trace_name, utilization, policy, identity_gap])
            rows.append({
                "trace": trace_name, "utilization": utilization, "policy": policy,
                "flat_ratio": round(flat, 4), "tiered_ratio": round(tiered, 4),
                "analytic_ratio": round(analytic, 4), "oracle_ratio": round(oracle, 4),
                "share_tiered": round(share_tiered, 4) if share_tiered is not None else None,
                "share_info": round(share_info, 4) if share_info is not None else None,
                "share_impl": round(share_impl, 4) if share_impl is not None else None,
                "identity_gap": identity_gap,
            })
    return {"rows": rows, "identity_max_gap": identity_worst,
            "identity_violations": identity_violations,
            "identity_passed": not identity_violations}


def slack1_equivalence(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    grouped: Dict[Tuple[str, float, int, str], Dict[str, Dict[str, Any]]] = {}
    for row in runs:
        if row["mode"] not in ("tiered", "tiered_slack1"):
            continue
        key = (row["trace"], row["utilization"], int(row["seed"]), row["policy"])
        grouped.setdefault(key, {})[row["mode"]] = row
    compared = 0
    mismatched: List[List[Any]] = []
    for key, pair in grouped.items():
        base, other = pair.get("tiered"), pair.get("tiered_slack1")
        if base is None or other is None:
            mismatched.append([*key, "missing"])
            continue
        for column, value in base.items():
            if column == "mode" or column not in other:
                continue
            left, right = _number(value), _number(other[column])
            if left is None and right is None:
                if _text(value) != _text(other[column]):
                    mismatched.append([*key, column, _text(value), _text(other[column])])
                continue
            if left is None or right is None or abs(left - right) > TOLERANCE:
                mismatched.append([*key, column, value, other[column]])
                continue
            compared += 1
    return {"rows_compared": len(grouped), "values_compared": compared,
            "mismatched": mismatched, "identical": not mismatched}


def counter_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] != "duration":
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["mode"]), []).append(row)
    rows = []
    for key in sorted(grouped):
        items = grouped[key]
        def mean_of(column: str) -> Optional[float]:
            values = [item[column] for item in items if item[column] is not None]
            return round(fmean(values), 6) if values else None
        rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "mode": key[3],
            "runs": len(items),
            "predict_calls": round(fmean(item["predict_calls"] for item in items), 2),
            "distinct_keys": round(fmean(item["distinct_keys"] for item in items), 2),
            "key_hit_rate": mean_of("key_hit_rate"),
            "global_fallback_rate": mean_of("global_fallback_rate"),
            "cold_start_rate": mean_of("cold_start_rate"),
        })
    return rows


def predictor_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] not in ("duration", "analytic"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["mode"]), []).append(row)
    rows = []
    for key in sorted(grouped):
        items = grouped[key]
        mae = [item["pred_mae_ms"] for item in items if item["pred_mae_ms"] is not None]
        rho = [item["pred_spearman"] for item in items if item["pred_spearman"] is not None]
        rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "mode": key[3],
            "pred_mae_ms": round(fmean(mae), 3) if mae else None,
            "pred_spearman": round(fmean(rho), 4) if rho else None,
            "runs_with_diagnostics": len(mae),
        })
    return rows


def verdicts(decomposition_rows: List[Dict[str, Any]],
             share_rows: List[Dict[str, Any]],
             counter_rows: List[Dict[str, Any]],
             slack1_identical: bool) -> Dict[str, Any]:
    def cell(rows, trace, utilization, policy, mode):
        return next(row for row in rows if row["trace"] == trace and row["utilization"] == utilization
                    and row["policy"] == policy and row["mode"] == mode)

    result: Dict[str, Any] = {}

    h15_1 = []
    h15_2 = []
    for policy in TIER_POLICIES:
        info_cells = []
        impl_cells = []
        for row in decomposition_rows:
            if row["policy"] != policy or row["utilization"] not in (1.0, 1.5):
                continue
            info_cells.append({"trace": row["trace"], "utilization": row["utilization"],
                               "share_info": row["share_info"]})
            impl_cells.append({"trace": row["trace"], "utilization": row["utilization"],
                               "share_impl": row["share_impl"]})
        h15_1.append({
            "policy": policy, "cells": info_cells,
            "all_ge_threshold": all(item["share_info"] is not None
                                    and item["share_info"] >= H15_1_THRESHOLD for item in info_cells),
        })
        h15_2.append({
            "policy": policy, "cells": impl_cells,
            "all_ge_threshold": all(item["share_impl"] is not None
                                    and item["share_impl"] >= H15_2_THRESHOLD for item in impl_cells),
        })
    result["H15.1"] = h15_1
    result["H15.2"] = h15_2

    h15_3 = []
    h15_4 = []
    traces = sorted({row["trace"] for row in share_rows})
    for trace_name in traces:
        for policy in TIER_POLICIES:
            for utilization in UTILIZATIONS:
                tiered_counter = cell(counter_rows, trace_name, utilization, policy, "tiered")
                noisy_counter = cell(counter_rows, trace_name, utilization, policy, "tiered_noisy_1.0")
                key_ratio = (noisy_counter["distinct_keys"] / tiered_counter["distinct_keys"]
                             if tiered_counter["distinct_keys"] > 0 else None)
                tiered_rate = tiered_counter["global_fallback_rate"]
                noisy_rate = noisy_counter["global_fallback_rate"]
                fallback_ratio = (noisy_rate / tiered_rate
                                  if tiered_rate is not None and tiered_rate > 0 and noisy_rate is not None
                                  else None)
                keys_fragmented = key_ratio is not None and key_ratio >= H15_3_KEY_RATIO
                fallback_doubled = (tiered_rate is not None and noisy_rate is not None
                                    and noisy_rate >= H15_3_FALLBACK_RATIO * tiered_rate)
                h15_3.append({
                    "trace": trace_name, "policy": policy, "utilization": utilization,
                    "tiered_distinct_keys": tiered_counter["distinct_keys"],
                    "noisy_distinct_keys": noisy_counter["distinct_keys"],
                    "key_ratio": round(key_ratio, 4) if key_ratio is not None else None,
                    "tiered_fallback_rate": tiered_rate,
                    "noisy_fallback_rate": noisy_rate,
                    "fallback_ratio": round(fallback_ratio, 4) if fallback_ratio is not None else None,
                    "keys_fragmented": keys_fragmented,
                    "fallback_doubled": fallback_doubled,
                    "cell_satisfied": keys_fragmented and fallback_doubled,
                })
                slack = cell(share_rows, trace_name, utilization, policy, "tiered_slack1")
                noisy_share = cell(share_rows, trace_name, utilization, policy, "tiered_noisy_0.3")
                h15_4.append({
                    "trace": trace_name, "policy": policy, "utilization": utilization,
                    "share_slack1": slack["share"], "share_noisy_0.3": noisy_share["share"],
                    "slack1_ge_noisy": (slack["share"] is not None and noisy_share["share"] is not None
                                        and slack["share"] >= noisy_share["share"]),
                })
    result["H15.3"] = {"cells": h15_3, "satisfied": sum(1 for item in h15_3 if item["cell_satisfied"]),
                       "total": len(h15_3), "threshold": H15_3_CELLS,
                       "passed": sum(1 for item in h15_3 if item["cell_satisfied"]) >= H15_3_CELLS}
    result["H15.4"] = {"cells": h15_4, "satisfied": sum(1 for item in h15_4 if item["slack1_ge_noisy"]),
                       "total": len(h15_4), "threshold": H15_4_CELLS,
                       "degenerate": slack1_identical,
                       "verdict": "不可判定（构造退化）" if slack1_identical else None,
                       "passed": None if slack1_identical
                       else sum(1 for item in h15_4 if item["slack1_ge_noisy"]) >= H15_4_CELLS}

    h15_5 = []
    for trace_name in traces:
        low = next(row for row in decomposition_rows if row["trace"] == trace_name
                   and row["utilization"] == 1.0 and row["policy"] == "shortest")
        high = next(row for row in decomposition_rows if row["trace"] == trace_name
                    and row["utilization"] == 1.5 and row["policy"] == "shortest")
        h15_5.append({
            "trace": trace_name,
            "share_info_1.0": low["share_info"], "share_info_1.5": high["share_info"],
            "decreases_with_overload": (low["share_info"] is not None and high["share_info"] is not None
                                        and high["share_info"] < low["share_info"]),
        })
    result["H15.5"] = {"cells": h15_5,
                       "passed": all(item["decreases_with_overload"] for item in h15_5)}
    return result


def render(summary: Dict[str, Any]) -> str:
    lines = ["# E15 trace 上的信息上界与估计器实现损失", ""]
    lines.append("预注册：`docs-4v4/results-v2/PREREG_v2.md` §E15。")
    lines.append("口径：场景、档位语义与噪声随机源复用 E14，只在预测器这一维上变化；纯虚拟时间、确定性。")
    lines.append("")
    lines.append("## 一、与 E14 的逐位一致性校验")
    lines.append("")
    check = summary["e14_cross_check"]
    lines.append(f"- 逐行比对 {check['rows_compared']} 行、{check['values_compared']} 个数值；"
                 f"缺失 {len(check['missing_rows'])} 行、类型/文本不一致 {len(check['mismatched_values'])} 处；"
                 f"最大绝对差 {check['max_abs_diff']:.3e}（最差 {check['worst_at']}，容差 {TOLERANCE:.0e}）；"
                 f"通过={check['passed']}")
    consistency = summary["e14_share_consistency"]
    lines.append(f"- 份额口径比对：{consistency['cells_checked']} 格、{consistency['values_checked']} 个数值；"
                 f"最大绝对差 {consistency['max_abs_diff']:.3e}；不一致 {len(consistency['mismatched'])} 处；"
                 f"通过={consistency['passed']}")
    lines.append("")
    lines.append("## 二、构造自检")
    lines.append("")
    bucket = summary["bucket_identity"]
    lines.append(f"- 档位桶恒等式 `_max_tokens_bucket(n) == ceil_pow2(n)`：比对 {bucket['samples_checked']} 个样本，"
                 f"违例 {len(bucket['violations'])} 个；通过={bucket['passed']}")
    unbiased = summary["analytic_unbiasedness"]
    lines.append(f"- 解析预测无偏性：{unbiased['scenarios']} 个场景上 `mean(analytic/service)` 的均值 "
                 f"{unbiased['mean_ratio']}，单场景最大偏离 {unbiased['max_abs_deviation']}"
                 f"（最差 {unbiased['worst_at']}，容差 {unbiased['tolerance']}）；通过={unbiased['passed']}。"
                 f"注：`E[exp(σ²/2)/exp(σZ)] = exp(σ²) = {unbiased['expected_ratio']}`，"
                 f"因此均值比略大于 1 才是理论值，不是偏差。")
    identity = summary["decomposition"]
    lines.append(f"- 分解恒等式 `share_info × share_impl == share_tiered`：最大差 {identity['identity_max_gap']:.3e}，"
                 f"违例 {len(identity['identity_violations'])} 格；通过={identity['identity_passed']}")
    slack = summary["slack1_equivalence"]
    lines.append(f"- `tiered_slack1` 与 `tiered` 的等价性：比对 {slack['rows_compared']} 行、"
                 f"{slack['values_compared']} 个数值，不一致 {len(slack['mismatched'])} 处；"
                 f"逐位相同={slack['identical']}（只报告、不中止）。"
                 f"若逐位相同，则 H15.4 的判据退化为 `share(tiered) ≥ share(noisy_0.3)`，"
                 f"不是预注册要问的问题，记为不可判定。")
    lines.append("")
    lines.append(f"## 三、份额分解（{summary['design']['seeds']} 种子均值比）")
    lines.append("")
    lines.append("| trace | ρ | 策略 | flat 比 | tiered 比 | analytic 比 | oracle 比 | share_tiered | share_info | share_impl |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in identity["rows"]:
        lines.append(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['flat_ratio']} | "
                     f"{row['tiered_ratio']} | {row['analytic_ratio']} | {row['oracle_ratio']} | "
                     f"{row['share_tiered']} | {row['share_info']} | {row['share_impl']} |")
    lines.append("")
    lines.append("## 四、各模式可达份额")
    lines.append("")
    lines.append("| trace | ρ | 策略 | 模式 | flat 比 | 该模式比 | oracle 比 | 可达份额 | 逐种子份额中位 | 优于 flat 的种子数 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["share_rows"]:
        lines.append(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['mode']} | "
                     f"{row['flat_ratio']} | {row['mode_ratio']} | {row['oracle_ratio']} | {row['share']} | "
                     f"{row['share_seed_median']} | {row['seeds_better_than_flat']}/{row['seeds']} |")
    lines.append("")
    lines.append("## 五、预测器诊断（派发时刻预测值 vs 实测服务时间）")
    lines.append("")
    lines.append("| trace | ρ | 策略 | 模式 | MAE(ms) | Spearman |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for row in summary["predictor"]:
        lines.append(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['mode']} | "
                     f"{row['pred_mae_ms']} | {row['pred_spearman']} |")
    lines.append("")
    lines.append("## 六、预测器计数（键空间与回退）")
    lines.append("")
    lines.append("| trace | ρ | 策略 | 模式 | predict 调用 | distinct_keys | 分组命中率 | 全局回退率 | 冷启动率 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["counters"]:
        lines.append(f"| {row['trace']} | {row['utilization']} | {row['policy']} | {row['mode']} | "
                     f"{row['predict_calls']} | {row['distinct_keys']} | {row['key_hit_rate']} | "
                     f"{row['global_fallback_rate']} | {row['cold_start_rate']} |")
    lines.append("")
    lines.append("## 七、假设判定")
    lines.append("")
    for item in summary["verdicts"]["H15.1"]:
        cells = "、".join(f"{cell['trace']}@ρ={cell['utilization']}: {cell['share_info']}"
                          for cell in item["cells"])
        lines.append(f"- H15.1（验证性）`{item['policy']}`：share_info {cells}；"
                     f"4 格全部 ≥{H15_1_THRESHOLD}={item['all_ge_threshold']}。")
    for item in summary["verdicts"]["H15.2"]:
        cells = "、".join(f"{cell['trace']}@ρ={cell['utilization']}: {cell['share_impl']}"
                          for cell in item["cells"])
        lines.append(f"- H15.2（探索性）`{item['policy']}`：share_impl {cells}；"
                     f"4 格全部 ≥{H15_2_THRESHOLD}={item['all_ge_threshold']}。")
    h3 = summary["verdicts"]["H15.3"]
    lines.append(f"- H15.3（探索性，机制）键空间碎片化：{h3['satisfied']}/{h3['total']} 格同时满足"
                 f" distinct_keys 比 ≥{H15_3_KEY_RATIO} 且回退率 ≥{H15_3_FALLBACK_RATIO} 倍"
                 f"（门槛 {h3['threshold']}/16）；通过={h3['passed']}。")
    for item in h3["cells"]:
        lines.append(f"  - `{item['trace']}` / `{item['policy']}` / ρ={item['utilization']}："
                     f"distinct_keys {item['tiered_distinct_keys']} → {item['noisy_distinct_keys']}"
                     f"（比 {item['key_ratio']}），回退率 {item['tiered_fallback_rate']} → "
                     f"{item['noisy_fallback_rate']}（比 {item['fallback_ratio']}）；"
                     f"满足={item['cell_satisfied']}")
    h4 = summary["verdicts"]["H15.4"]
    lines.append(f"- H15.4（探索性，机制）`tiered_slack1` 对 `tiered_noisy_0.3`："
                 f"{h4['satisfied']}/{h4['total']} 格满足 slack1 份额 ≥ noisy_0.3 份额"
                 f"（门槛 {h4['threshold']}/16）；通过={h4['passed']}"
                 f"；构造退化={h4['degenerate']}；判定={h4['verdict'] or '按门槛判定'}。"
                 f"退化后该计数等价于 `share(tiered) ≥ share(noisy_0.3)`，不构成预注册问题的答案。")
    for item in h4["cells"]:
        lines.append(f"  - `{item['trace']}` / `{item['policy']}` / ρ={item['utilization']}："
                     f"slack1={item['share_slack1']}、noisy_0.3={item['share_noisy_0.3']}；"
                     f"满足={item['slack1_ge_noisy']}")
    h5 = summary["verdicts"]["H15.5"]
    cells = "、".join(f"{cell['trace']}: {cell['share_info_1.0']} → {cell['share_info_1.5']}"
                      for cell in h5["cells"])
    lines.append(f"- H15.5（探索性）share_info 随过载下降：{cells}；两条 trace 都成立={h5['passed']}。")
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/trace-tier-ceiling"))
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()

    traces = {name: read_trace(path) for name, path in TRACES.items()}
    reference = load_e14_runs(E14_RUNS)
    e14_summary = json.loads(E14_SUMMARY.read_text(encoding="utf-8"))

    scenarios = []
    for name, trace in traces.items():
        for utilization in UTILIZATIONS:
            for seed in range(args.seeds):
                requests, rate = make_scenario(trace, seed, args.requests, utilization, args.capacity)
                scenarios.append((name, utilization, seed, requests, rate))

    bucket = bucket_identity(traces)
    print(f"[e15] bucket identity: samples={bucket['samples_checked']} "
          f"violations={len(bucket['violations'])}")
    unbiased = analytic_unbiasedness(
        [(name, utilization, seed, requests) for name, utilization, seed, requests, _ in scenarios])
    print(f"[e15] analytic unbiasedness: mean_ratio={unbiased['mean_ratio']} "
          f"max_dev={unbiased['max_abs_deviation']} passed={unbiased['passed']}")
    if not bucket["passed"] or not unbiased["passed"]:
        raise SystemExit("[e15] 构造自检未通过，中止（未写出任何矩阵结果）")

    runs: List[Dict[str, Any]] = []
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
                "pred_mae_ms": mae, "pred_spearman": rho,
                "predict_calls": None, "key_hits": None, "global_fallbacks": None,
                "cold_starts": None, "distinct_keys": None, "observe_calls": None,
                "key_hit_rate": None, "global_fallback_rate": None, "cold_start_rate": None,
                **metrics,
            })
        for mode in ALL_MODES:
            mode_requests = build_requests(requests, mode, name, seed)
            for policy in TIER_POLICIES:
                records = []
                if mode == ANALYTIC_MODE:
                    predictor: Any = AnalyticPredictor()
                    kind = "analytic"
                else:
                    predictor = CountingPredictor(cold_start_ms=500.0, token_bucket=256)
                    kind = "duration"
                metrics = replay(mode_requests, policy, args.capacity, records=records,
                                 predictor=predictor)
                counters = predictor.counters() if kind == "duration" else {}
                mae, rho = diagnostics(records)
                runs.append({
                    "trace": name, "seed": seed, "utilization": utilization,
                    "arrival_rps": round(rate, 4), "capacity": args.capacity,
                    "policy": policy, "mode": mode, "predictor_kind": kind,
                    "pred_mae_ms": mae, "pred_spearman": rho,
                    "predict_calls": counters.get("predict_calls"),
                    "key_hits": counters.get("key_hits"),
                    "global_fallbacks": counters.get("global_fallbacks"),
                    "cold_starts": counters.get("cold_starts"),
                    "distinct_keys": counters.get("distinct_keys"),
                    "observe_calls": counters.get("observe_calls"),
                    "key_hit_rate": counters.get("key_hit_rate"),
                    "global_fallback_rate": counters.get("global_fallback_rate"),
                    "cold_start_rate": counters.get("cold_start_rate"),
                    **metrics,
                })

    check = cross_check(runs, reference)
    print(f"[e15] e14 cross-check: rows={check['rows_compared']} values={check['values_compared']} "
          f"missing={len(check['missing_rows'])} mismatched={len(check['mismatched_values'])} "
          f"max_diff={check['max_abs_diff']:.3e} passed={check['passed']}")
    if not check["passed"]:
        raise SystemExit("[e15] 与 E14 的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    consistency = share_consistency(runs, e14_summary)
    print(f"[e15] share consistency: cells={consistency['cells_checked']} "
          f"values={consistency['values_checked']} max_diff={consistency['max_abs_diff']:.3e} "
          f"passed={consistency['passed']}")
    if not consistency["passed"]:
        raise SystemExit("[e15] 份额口径与 E14 不一致，中止（未写出任何矩阵结果）")

    share_rows = share_table(runs)
    identity = decomposition(runs)
    print(f"[e15] decomposition identity: max_gap={identity['identity_max_gap']:.3e} "
          f"violations={len(identity['identity_violations'])}")
    if not identity["identity_passed"]:
        raise SystemExit("[e15] 分解恒等式未通过，中止（未写出任何矩阵结果）")

    counters = counter_table(runs)
    predictor_rows = predictor_table(runs)
    slack = slack1_equivalence(runs)
    print(f"[e15] slack1 equivalence: rows={slack['rows_compared']} values={slack['values_compared']} "
          f"mismatched={len(slack['mismatched'])} identical={slack['identical']}")
    summary: Dict[str, Any] = {
        "e14_cross_check": check,
        "e14_share_consistency": consistency,
        "bucket_identity": bucket,
        "analytic_unbiasedness": unbiased,
        "slack1_equivalence": slack,
        "decomposition": identity,
        "share_rows": [{key: value for key, value in row.items() if not key.startswith("_")}
                       for row in share_rows],
        "predictor": predictor_rows,
        "counters": counters,
        "design": {
            "traces": sorted(traces), "utilizations": list(UTILIZATIONS), "seeds": args.seeds,
            "requests_per_run": args.requests, "capacity": args.capacity,
            "duration_modes": list(DURATION_MODES), "analytic_mode": ANALYTIC_MODE,
            "tier_policies": list(TIER_POLICIES),
            "tier_independent_policies": list(TIER_INDEPENDENT),
            "runs": len(runs),
        },
    }
    summary["verdicts"] = verdicts(identity["rows"], summary["share_rows"], counters,
                                   slack["identical"])

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "runs.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(runs[0]))
        writer.writeheader()
        writer.writerows(runs)
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "summary.md").write_text(render(summary), encoding="utf-8")
    print(f"[e15] runs={len(runs)} -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
