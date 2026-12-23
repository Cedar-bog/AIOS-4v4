"""补充诊断 L（事后探索，未预注册）：E3d 结果的判定粒度与参考量不确定性复核。

只读。不重放、不调用真实 API、不修改任何既有归档；产物写入
`docs-4v4/results-v2/aging-replay-noise/posthoc_granularity_uncertainty.{json,md}`。

本诊断在看到 E3d 结果之后才写，因此**不是验证性实验**：它不改变 E3d 的任何判据结论，
只用于界定两条表述的适用范围：

1. 判定粒度：E3d 的 H-N3 用的是 (重复, 场景, 条件) 粒度（与 E3c 相同的 `verdict_row`）。
   本诊断补算「单次实现」粒度 (重复, 场景, 种子, 条件) 与「按种子合并 5 个重复」粒度，
   并与 E3 实盘归档的同粒度判定并列。
2. 参考量不确定性：E3d 的 H-N4 用 E3 归档的条件均值作分母。E3 归档每个 (场景, 条件)
   只有 3–5 次实盘运行，本诊断量化这些均值自身的抽样误差，并复核
   (a) N0 / N1 的条件均值是否落在 E3 均值的 95% 区间内；
   (b) 按种子配对后 N0 与 N1 的 |比值−1| 之差是否仍然同号；
   (c) 要把模型与实盘之间给定幅度的差异做到 80% 检验力需要多少个种子。
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from statistics import fmean, median, stdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .experiments_aging_verdicts import SCENARIOS, verdict_row

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs-4v4" / "results-v2"
E3D_RAW = RESULTS / "aging-replay-noise" / "raw_runs.csv"
E3_RAW = RESULTS / "aging" / "raw_runs.csv"
OUT_JSON = RESULTS / "aging-replay-noise" / "posthoc_granularity_uncertainty.json"
OUT_MD = RESULTS / "aging-replay-noise" / "posthoc_granularity_uncertainty.md"

T95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
    8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
    15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086,
    25: 2.060, 30: 2.042,
}
Z_ALPHA = 1.959964
Z_BETA = 0.841621


def _t95(df: int) -> float:
    if df <= 0:
        return float("nan")
    if df in T95:
        return T95[df]
    if df > 30:
        return 1.959964
    keys = sorted(T95)
    lower = max(k for k in keys if k < df)
    upper = min(k for k in keys if k > df)
    weight = (df - lower) / (upper - lower)
    return T95[lower] + weight * (T95[upper] - T95[lower])


def _read(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _mean_sd(values: Sequence[float]) -> Tuple[Optional[float], Optional[float], int]:
    clean = [value for value in values if value is not None]
    if not clean:
        return None, None, 0
    if len(clean) == 1:
        return fmean(clean), None, 1
    return fmean(clean), stdev(clean), len(clean)


def _labels(rows: Sequence[Dict[str, str]]) -> List[str]:
    return sorted({row["label"] for row in rows})


def _granularity(e3d_rows: Sequence[Dict[str, str]],
                 e3_rows: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    n0 = [row for row in e3d_rows if row["variant"] == "N0"]
    n1 = [row for row in e3d_rows if row["variant"] == "N1"]
    reps = sorted({int(row["rep"]) for row in n1})

    def per_seed_sets(rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for scenario in SCENARIOS:
            seeds = sorted({row["seed"] for row in rows if row["scenario"] == scenario})
            for seed in seeds:
                subset = [row for row in rows
                          if row["scenario"] == scenario and row["seed"] == seed]
                out.append({"scenario": scenario, "seed": seed, "rows": subset})
        return out

    def pool_counts(sets: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        counts: Dict[str, int] = {}
        strict: List[Dict[str, Any]] = []
        total = 0
        for item in sets:
            scenario = item["scenario"]
            subset = item["rows"]
            for label in _labels(subset):
                if label == "fifo":
                    continue
                verdict = verdict_row(subset, scenario, label)
                counts[verdict["verdict"]] = counts.get(verdict["verdict"], 0) + 1
                total += 1
                if verdict["verdict"] == "strict_win_over_fifo":
                    strict.append({
                        "scenario": scenario,
                        "seed": item.get("seed"),
                        "rep": item.get("rep"),
                        "label": label,
                        "mean_response_ratio": verdict["mean_response_ratio"],
                        "p95_response_ratio": verdict["p95_response_ratio"],
                        "long_p99_wait_ratio": verdict["long_p99_wait_ratio"],
                        "jain_slowdown_diff": verdict["jain_slowdown_diff"],
                    })
        return {"judgments": total, "counts": counts, "strict_wins": strict}

    single_realization: List[Dict[str, Any]] = []
    for rep in reps:
        for item in per_seed_sets([row for row in n1 if int(row["rep"]) == rep]):
            single_realization.append({**item, "rep": rep})

    n1_pooled_sets = per_seed_sets(n1)
    single_strict = pool_counts(single_realization)["strict_wins"]

    def scenario_sets(rows: Sequence[Dict[str, str]]) -> List[Dict[str, Any]]:
        return [{"scenario": scenario,
                 "rows": [row for row in rows if row["scenario"] == scenario]}
                for scenario in SCENARIOS]

    return {
        "n0_per_seed": pool_counts(per_seed_sets(n0)),
        "n1_per_seed_pooled_over_reps": pool_counts(n1_pooled_sets),
        "n1_single_realization": pool_counts(single_realization),
        "e3_archive_per_seed": pool_counts(per_seed_sets(e3_rows)),
        "n0_pooled_seeds": pool_counts(scenario_sets(n0)),
        "n1_pooled_seeds_and_reps": pool_counts(scenario_sets(n1)),
        "e3_archive_pooled_seeds": pool_counts(scenario_sets(e3_rows)),
        "realizations": {
            "n1_single": len(single_realization),
            "n1_single_with_strict": len({
                (item["scenario"], item["seed"], item["rep"]) for item in single_strict
            }),
        },
    }


def _reference_uncertainty(e3d_rows: Sequence[Dict[str, str]],
                           e3_rows: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    n0 = [row for row in e3d_rows if row["variant"] == "N0"]
    n1 = [row for row in e3d_rows if row["variant"] == "N1"]
    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        for label in _labels(e3_rows):
            archived = [_float(row["response_mean"]) for row in e3_rows
                        if row["scenario"] == scenario and row["label"] == label]
            mean, sd, count = _mean_sd(archived)
            if mean is None or sd is None or count < 2:
                continue
            se = sd / math.sqrt(count)
            half = _t95(count - 1) * se
            n0_values = [_float(row["response_mean"]) for row in n0
                         if row["scenario"] == scenario and row["label"] == label]
            n1_values = [_float(row["response_mean"]) for row in n1
                         if row["scenario"] == scenario and row["label"] == label]
            n0_mean, _n0_sd, n0_count = _mean_sd(n0_values)
            n1_mean, _n1_sd, n1_count = _mean_sd(n1_values)
            entries.append({
                "scenario": scenario,
                "label": label,
                "e3_n": count,
                "e3_mean": mean,
                "e3_sd": sd,
                "e3_se": se,
                "e3_cv": sd / mean,
                "e3_rel_se": se / mean,
                "ci_low": mean - half,
                "ci_high": mean + half,
                "n0_mean": n0_mean,
                "n0_n": n0_count,
                "n1_mean": n1_mean,
                "n1_n": n1_count,
                "n0_inside_ci": bool(n0_mean is not None and mean - half <= n0_mean <= mean + half),
                "n1_inside_ci": bool(n1_mean is not None and mean - half <= n1_mean <= mean + half),
            })
    summary: Dict[str, Any] = {}
    for scenario in SCENARIOS:
        scoped = [item for item in entries if item["scenario"] == scenario]
        if not scoped:
            continue
        summary[scenario] = {
            "cells": len(scoped),
            "n0_inside": sum(1 for item in scoped if item["n0_inside_ci"]),
            "n1_inside": sum(1 for item in scoped if item["n1_inside_ci"]),
            "rel_se_min": min(item["e3_rel_se"] for item in scoped),
            "rel_se_max": max(item["e3_rel_se"] for item in scoped),
            "rel_se_mean": fmean(item["e3_rel_se"] for item in scoped),
        }
    return {"entries": entries, "summary": summary}


def _paired(e3d_rows: Sequence[Dict[str, str]], e3_rows: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    n0 = [row for row in e3d_rows if row["variant"] == "N0"]
    n1 = [row for row in e3d_rows if row["variant"] == "N1"]
    e3_index = {(row["scenario"], row["label"], row["seed"]): _float(row["response_mean"])
                for row in e3_rows}
    n0_index = {(row["scenario"], row["label"], row["seed"]): _float(row["response_mean"])
                for row in n0}
    n1_index: Dict[Tuple[str, str, str], List[float]] = {}
    for row in n1:
        key = (row["scenario"], row["label"], row["seed"])
        value = _float(row["response_mean"])
        if value is not None:
            n1_index.setdefault(key, []).append(value)

    cells: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        seeds = sorted({row["seed"] for row in e3_rows if row["scenario"] == scenario})
        for seed in seeds:
            for label in _labels(e3_rows):
                if label == "fifo":
                    continue
                reference = e3_index.get((scenario, label, seed))
                model0 = n0_index.get((scenario, label, seed))
                model1_values = n1_index.get((scenario, label, seed), [])
                if not reference or not model0 or not model1_values:
                    continue
                model1 = fmean(model1_values)
                r0 = model0 / reference
                r1 = model1 / reference
                cells.append({
                    "scenario": scenario,
                    "seed": seed,
                    "label": label,
                    "e3": reference,
                    "n0": model0,
                    "n1": model1,
                    "ratio_n0": r0,
                    "ratio_n1": r1,
                    "abs_dev_n0": abs(r0 - 1.0),
                    "abs_dev_n1": abs(r1 - 1.0),
                    "delta_abs_dev": abs(r0 - 1.0) - abs(r1 - 1.0),
                    "log_ratio_n0": math.log(r0),
                    "log_ratio_n1": math.log(r1),
                })

    per_scenario: Dict[str, Any] = {}
    for scenario in SCENARIOS:
        scoped = [item for item in cells if item["scenario"] == scenario]
        if not scoped:
            continue
        seeds = sorted({item["seed"] for item in scoped})
        seed_delta = []
        seed_log = []
        for seed in seeds:
            subset = [item for item in scoped if item["seed"] == seed]
            seed_delta.append(fmean(item["delta_abs_dev"] for item in subset))
            seed_log.append(fmean(item["log_ratio_n0"] for item in subset))
        delta_mean, delta_sd, delta_n = _mean_sd(seed_delta)
        log_mean, log_sd, log_n = _mean_sd(seed_log)
        delta_se = (delta_sd / math.sqrt(delta_n)) if delta_sd is not None and delta_n > 1 else None
        log_se = (log_sd / math.sqrt(log_n)) if log_sd is not None and log_n > 1 else None
        delta_half = _t95(delta_n - 1) * delta_se if delta_se is not None else None
        log_half = _t95(log_n - 1) * log_se if log_se is not None else None
        log_pooled_sd = stdev([item["log_ratio_n0"] for item in scoped]) if len(scoped) > 1 else None
        per_scenario[scenario] = {
            "seeds": len(seeds),
            "cells": len(scoped),
            "seed_delta_mean": delta_mean,
            "seed_delta_sd": delta_sd,
            "seed_delta_ci_low": (delta_mean - delta_half) if delta_half is not None else None,
            "seed_delta_ci_high": (delta_mean + delta_half) if delta_half is not None else None,
            "delta_ci_excludes_zero": bool(
                delta_half is not None and (delta_mean - delta_half > 0 or delta_mean + delta_half < 0)
            ),
            "seed_log_ratio_n0_mean": log_mean,
            "seed_log_ratio_n0_sd": log_sd,
            "geometric_ratio_n0": math.exp(log_mean) if log_mean is not None else None,
            "log_ci_low": (log_mean - log_half) if log_half is not None else None,
            "log_ci_high": (log_mean + log_half) if log_half is not None else None,
            "ratio_ci_excludes_one": bool(
                log_half is not None and (log_mean - log_half > 0 or log_mean + log_half < 0)
            ),
            "cells_ratio_n0_above_one": sum(1 for item in scoped if item["ratio_n0"] > 1.0),
            "cells_ratio_n1_above_one": sum(1 for item in scoped if item["ratio_n1"] > 1.0),
            "pooled_log_sd_cells": log_pooled_sd,
            "seeds_for_20pct": _power_n(log_sd, math.log(1 / 0.8)),
            "seeds_for_10pct": _power_n(log_sd, math.log(1 / 0.9)),
            "seeds_for_20pct_cell_sd": _power_n(log_pooled_sd, math.log(1 / 0.8)),
            "seeds_for_10pct_cell_sd": _power_n(log_pooled_sd, math.log(1 / 0.9)),
        }

    seed_delta_all = []
    for scenario in SCENARIOS:
        scoped = [item for item in cells if item["scenario"] == scenario]
        for seed in sorted({item["seed"] for item in scoped}):
            subset = [item for item in scoped if item["seed"] == seed]
            seed_delta_all.append(fmean(item["delta_abs_dev"] for item in subset))
    pooled_mean, pooled_sd, pooled_n = _mean_sd(seed_delta_all)
    pooled_se = (pooled_sd / math.sqrt(pooled_n)) if pooled_sd is not None and pooled_n > 1 else None
    pooled_half = _t95(pooled_n - 1) * pooled_se if pooled_se is not None else None
    return {
        "cells": cells,
        "per_scenario": per_scenario,
        "pooled": {
            "seeds": pooled_n,
            "seed_delta_mean": pooled_mean,
            "seed_delta_sd": pooled_sd,
            "seed_delta_ci_low": (pooled_mean - pooled_half) if pooled_half is not None else None,
            "seed_delta_ci_high": (pooled_mean + pooled_half) if pooled_half is not None else None,
            "delta_ci_excludes_zero": bool(
                pooled_half is not None
                and (pooled_mean - pooled_half > 0 or pooled_mean + pooled_half < 0)
            ),
        },
    }


def _power_n(sd: Optional[float], delta: float) -> Optional[int]:
    if sd is None or sd <= 0 or delta <= 0:
        return None
    return int(math.ceil(((Z_ALPHA + Z_BETA) * sd / delta) ** 2))


def _seed_variance(e3d_rows: Sequence[Dict[str, str]],
                   e3_rows: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    """每个 (场景, 条件) 在种子之间的 response_mean 变异：实盘 vs N0 vs N1。"""
    n0 = [row for row in e3d_rows if row["variant"] == "N0"]
    n1 = [row for row in e3d_rows if row["variant"] == "N1"]
    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        for label in _labels(e3_rows):
            e3_values = [_float(row["response_mean"]) for row in e3_rows
                         if row["scenario"] == scenario and row["label"] == label]
            n0_values = [_float(row["response_mean"]) for row in n0
                         if row["scenario"] == scenario and row["label"] == label]
            n1_by_seed: Dict[str, List[float]] = {}
            n1_by_rep: Dict[str, Dict[str, float]] = {}
            for row in n1:
                if row["scenario"] != scenario or row["label"] != label:
                    continue
                value = _float(row["response_mean"])
                if value is None:
                    continue
                n1_by_seed.setdefault(row["seed"], []).append(value)
                n1_by_rep.setdefault(row["rep"], {})[row["seed"]] = value
            n1_values = [fmean(values) for values in n1_by_seed.values()]
            rep_cvs: List[float] = []
            for rep_values in n1_by_rep.values():
                rep_mean, rep_sd, rep_count = _mean_sd(list(rep_values.values()))
                if rep_sd is not None and rep_mean and rep_count > 1:
                    rep_cvs.append(rep_sd / rep_mean)
            row_entry: Dict[str, Any] = {"scenario": scenario, "label": label}
            for name, values in (("e3", e3_values), ("n0", n0_values), ("n1", n1_values)):
                mean, sd, count = _mean_sd(values)
                row_entry[f"{name}_n"] = count
                row_entry[f"{name}_mean"] = mean
                row_entry[f"{name}_cv"] = (sd / mean) if sd is not None and mean else None
            row_entry["n1_cv_single_rep_median"] = median(rep_cvs) if rep_cvs else None
            entries.append(row_entry)

    summary: Dict[str, Any] = {}
    for scenario in SCENARIOS:
        scoped = [item for item in entries if item["scenario"] == scenario]
        if not scoped:
            continue
        item_summary: Dict[str, Any] = {"cells": len(scoped)}
        for name in ("e3", "n0", "n1"):
            values = [entry[f"{name}_cv"] for entry in scoped if entry[f"{name}_cv"] is not None]
            item_summary[f"{name}_cv_median"] = median(values) if values else None
        single_rep = [entry["n1_cv_single_rep_median"] for entry in scoped
                      if entry["n1_cv_single_rep_median"] is not None]
        item_summary["n1_cv_single_rep_median"] = median(single_rep) if single_rep else None
        ratios_n1 = [entry["n1_cv_single_rep_median"] / entry["e3_cv"] for entry in scoped
                     if entry["n1_cv_single_rep_median"] is not None and entry["e3_cv"]]
        ratios_n0 = [entry["n0_cv"] / entry["e3_cv"] for entry in scoped
                     if entry["n0_cv"] is not None and entry["e3_cv"]]
        item_summary["n1_over_e3_cv_median"] = median(ratios_n1) if ratios_n1 else None
        item_summary["n0_over_e3_cv_median"] = median(ratios_n0) if ratios_n0 else None
        fifo = next((entry for entry in scoped if entry["label"] == "fifo"), None)
        if fifo:
            item_summary["fifo"] = {key: fifo[key] for key in
                                    ("e3_cv", "n0_cv", "n1_cv", "n1_cv_single_rep_median",
                                     "e3_mean", "n0_mean", "n1_mean")}
        summary[scenario] = item_summary
    return {"entries": entries, "summary": summary}


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "是" if value else "否"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _markdown(payload: Dict[str, Any]) -> str:
    gran = payload["granularity"]
    ref = payload["reference_uncertainty"]
    paired = payload["paired"]
    seed_var = payload["seed_variance"]
    lines: List[str] = []
    lines.append("# 补充诊断 L（事后探索，未预注册）：E3d 的判定粒度与参考量不确定性")
    lines.append("")
    lines.append("脚本 `benchmark/diagnostics_e3d_posthoc.py`。**只读**：不重放、不调用真实 API、"
                 "不修改任何既有归档。本诊断在看到 E3d 结果之后才写，因此不是验证性实验，"
                 "**不改变 E3d 的任何判据结论**，只用于界定两条表述的适用范围。")
    lines.append("")
    lines.append("## 一、判定粒度：H-N3 成立的是哪一个粒度")
    lines.append("")
    lines.append("| 集合 | 粒度 | 判定数 | no_clean_win | mean_oriented | tail_or_fairness | strict_win |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    rows_meta = [
        ("N0（零噪声）", "单次实现 (场景, 种子, 条件)", gran["n0_per_seed"]),
        ("N1（注入噪声）", "单次实现 (重复, 场景, 种子, 条件)", gran["n1_single_realization"]),
        ("N1（注入噪声）", "按种子合并 5 个重复", gran["n1_per_seed_pooled_over_reps"]),
        ("E3 实盘归档", "单次实现 (场景, 种子, 条件)", gran["e3_archive_per_seed"]),
        ("N0（零噪声）", "按种子取均值 (场景, 条件)", gran["n0_pooled_seeds"]),
        ("N1（注入噪声）", "合并全部重复与种子 (场景, 条件)", gran["n1_pooled_seeds_and_reps"]),
        ("E3 实盘归档", "按种子取均值 (场景, 条件)", gran["e3_archive_pooled_seeds"]),
    ]
    for name, grain, item in rows_meta:
        counts = item["counts"]
        lines.append(
            f"| {name} | {grain} | {item['judgments']} | "
            f"{counts.get('no_clean_win', 0)} | {counts.get('mean_oriented_conditional_win', 0)} | "
            f"{counts.get('tail_or_fairness_conditional_win', 0)} | "
            f"{counts.get('strict_win_over_fifo', 0)} |"
        )
    lines.append("")
    lines.append("- E3d 的 H-N3 判据是 (重复, 场景, 条件) 粒度（与 E3c 相同的 `verdict_row`，在种子上取均值），"
                 "该粒度上 N1 的 `strict_win_over_fifo` 为 0（见 E3d `summary.md` 第五节）。")
    single = gran["n1_single_realization"]
    pooled_strict = sum(
        gran[key]["counts"].get("strict_win_over_fifo", 0)
        for key in ("n0_pooled_seeds", "n1_pooled_seeds_and_reps", "e3_archive_pooled_seeds")
    )
    if single["strict_wins"]:
        lines.append(f"- 但在**单次实现**粒度上，N1 的 {single['judgments']} 个判定里出现 "
                     f"{len(single['strict_wins'])} 个 `strict_win_over_fifo`；"
                     f"零噪声的 N0 与 E3 实盘归档在同粒度上分别为 "
                     f"{len(gran['n0_per_seed']['strict_wins'])} 与 "
                     f"{len(gran['e3_archive_per_seed']['strict_wins'])} 个。")
        lines.append("")
        lines.append("| 重复 | 场景 | 种子 | 条件 | mean 比值 | p95 比值 | long_p99 比值 | jain 差 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for item in single["strict_wins"]:
            lines.append(
                f"| {item['rep']} | {item['scenario']} | {item['seed']} | {item['label']} | "
                f"{_fmt(item['mean_response_ratio'])} | {_fmt(item['p95_response_ratio'])} | "
                f"{_fmt(item['long_p99_wait_ratio'])} | {_fmt(item['jain_slowdown_diff'])} |"
            )
    lines.append("")
    if single["strict_wins"]:
        lines.append(f"- 这 {len(single['strict_wins'])} 个判定落在 "
                     f"{gran['realizations']['n1_single_with_strict']} / "
                     f"{gran['realizations']['n1_single']} 个 (重复, 场景, 种子) 实现上"
                     "（同一实现内的多个条件高度相关，不能当作独立事件计数）。")
    lines.append("- 按种子取均值后，三个集合的 `strict_win_over_fifo` 合计 "
                 f"{pooled_strict} 个（N0 {gran['n0_pooled_seeds']['counts'].get('strict_win_over_fifo', 0)}、"
                 f"N1 {gran['n1_pooled_seeds_and_reps']['counts'].get('strict_win_over_fifo', 0)}、"
                 f"E3 {gran['e3_archive_pooled_seeds']['counts'].get('strict_win_over_fifo', 0)}）。")
    lines.append("- 结论：H-N3 的「模型内没有 strict win」只在**按种子取均值之后**成立。"
                 "注入实测噪声后，单次实现层面可以出现表面上的 strict win；"
                 "这与「单次实盘读数不可单独引用」是同一件事的模型内版本。")
    lines.append("")
    lines.append("## 二、E3 参考均值自身的抽样不确定性")
    lines.append("")
    lines.append("E3d 的 H-N4 用 E3 归档的条件均值作分母。E3 归档每个 (场景, 条件) 只有 3–5 次实盘运行，"
                 "其均值的相对标准误如下（t 分布 95% 区间）。")
    lines.append("")
    lines.append("| 场景 | 条件 | n | E3 均值 | sd | cv | 相对 se | 95% 区间 | N0 均值在区间内 | N1 均值在区间内 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in ref["entries"]:
        lines.append(
            f"| {item['scenario']} | {item['label']} | {item['e3_n']} | {_fmt(item['e3_mean'], 1)} | "
            f"{_fmt(item['e3_sd'], 1)} | {_fmt(item['e3_cv'], 3)} | {_fmt(item['e3_rel_se'], 3)} | "
            f"[{_fmt(item['ci_low'], 1)}, {_fmt(item['ci_high'], 1)}] | "
            f"{_fmt(item['n0_inside_ci'])} | {_fmt(item['n1_inside_ci'])} |"
        )
    lines.append("")
    for scenario, item in ref["summary"].items():
        lines.append(
            f"- `{scenario}`：{item['cells']} 个条件中，N0 均值落在 E3 95% 区间内 {item['n0_inside']} 个、"
            f"N1 {item['n1_inside']} 个；相对标准误 {item['rel_se_min']:.3f}–{item['rel_se_max']:.3f}"
            f"（均值 {item['rel_se_mean']:.3f}）。"
        )
    lines.append("")
    lines.append("## 三、按种子配对后，N0 与 N1 的 |比值−1| 之差")
    lines.append("")
    lines.append("条件均值口径下 N0 与 N1 用的是**同一个** E3 分母，因此把比较改成按种子配对"
                 "（每个 (场景, 种子) 先在条件上取平均，再在种子上取平均与区间）可以消掉 E3 的运行间噪声。")
    lines.append("")
    lines.append("| 场景 | 种子数 | Δ|比值−1| 均值（N0 − N1） | 95% 区间 | 区间不含 0 | N0 几何比值 | 比值区间不含 1 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for scenario, item in paired["per_scenario"].items():
        lines.append(
            f"| {scenario} | {item['seeds']} | {_fmt(item['seed_delta_mean'])} | "
            f"[{_fmt(item['seed_delta_ci_low'])}, {_fmt(item['seed_delta_ci_high'])}] | "
            f"{_fmt(item['delta_ci_excludes_zero'])} | {_fmt(item['geometric_ratio_n0'])} | "
            f"{_fmt(item['ratio_ci_excludes_one'])} |"
        )
    pooled = paired["pooled"]
    lines.append(
        f"| 合并 | {pooled['seeds']} | {_fmt(pooled['seed_delta_mean'])} | "
        f"[{_fmt(pooled['seed_delta_ci_low'])}, {_fmt(pooled['seed_delta_ci_high'])}] | "
        f"{_fmt(pooled['delta_ci_excludes_zero'])} | — | — |"
    )
    lines.append("")
    for scenario, item in paired["per_scenario"].items():
        lines.append(
            f"- `{scenario}`：{item['cells']} 个 (种子, 条件) 单元中，N0 比值 > 1 的有 "
            f"{item['cells_ratio_n0_above_one']} 个、N1 比值 > 1 的有 {item['cells_ratio_n1_above_one']} 个。"
            f"单次运行口径的 log 比值标准差 {_fmt(item['pooled_log_sd_cells'])}，"
            f"要把**单个条件**的均值与实盘的 20%（10%）差异做到 80% 检验力、双侧 5%，"
            f"需要每条件约 {item['seeds_for_20pct_cell_sd']}（{item['seeds_for_10pct_cell_sd']}）个种子，"
            f"E3 归档实有 {item['seeds']} 个。"
            f"若先在条件上取平均再按种子比较（假设同一实现内各条件独立，乐观），"
            f"种子级标准差 {_fmt(item['seed_log_ratio_n0_sd'])}，所需种子数降为 "
            f"{item['seeds_for_20pct']}（{item['seeds_for_10pct']}）。"
        )
    lines.append("")
    cond_ratios: Dict[str, List[Tuple[str, float]]] = {}
    for item in ref["entries"]:
        if item["n1_mean"] is None or not item["e3_mean"]:
            continue
        cond_ratios.setdefault(item["scenario"], []).append(
            (item["label"], item["n1_mean"] / item["e3_mean"]))
    above_one = {scenario: [(label, value) for label, value in pairs if value > 1.0]
                 for scenario, pairs in cond_ratios.items()}
    cond_notes = []
    for scenario, pairs in cond_ratios.items():
        exceptions = "、".join(f"`{label}` {_fmt(value)}" for label, value in above_one[scenario])
        note = (f"`{scenario}` 的 {len(pairs)} 个条件里有 {len(above_one[scenario])} 个大于 1"
                + (f"（{exceptions}）" if exceptions else ""))
        cond_notes.append(note)
    lines.append("- **聚合方式敏感性**：按种子配对时，N1 在多数单元里已经**高于**实盘"
                 "（见上表「N1 比值 > 1」的单元数），而按条件均值算出的 N1/E3 中，"
                 + "；".join(cond_notes)
                 + "。两者不矛盾：E3 的单次运行分布右偏，少数很慢的运行把条件均值拉高。"
                   "这说明 H-N4 的 |比值−1| 对聚合方式敏感，不能只报其中一个口径。")
    lines.append("")
    lines.append("## 四、运行间变异：模型能复现实盘的多少")
    lines.append("")
    lines.append("同一 (场景, 条件) 在不同种子之间的 `response_mean` 变异系数（种子是独立的重放单位）。"
                 "N1 的「单次实现」列取每个重复各自算出的 cv 的中位数，与 N0 / E3 的单次运行口径可比；"
                 "N1 的「合并 5 重复」列先在种子内对 5 个重复取均值，会压低噪声分量，仅供对照。")
    lines.append("")
    lines.append("| 场景 | 条件 | E3 实盘 cv | N0 cv | N1 单次实现 cv | N1 合并 5 重复 cv |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in seed_var["entries"]:
        lines.append(
            f"| {item['scenario']} | {item['label']} | {_fmt(item['e3_cv'], 3)} | "
            f"{_fmt(item['n0_cv'], 3)} | {_fmt(item['n1_cv_single_rep_median'], 3)} | "
            f"{_fmt(item['n1_cv'], 3)} |"
        )
    lines.append("")
    for scenario, item in seed_var["summary"].items():
        lines.append(
            f"- `{scenario}`：cv 中位数 E3 {_fmt(item['e3_cv_median'], 3)}、"
            f"N0 {_fmt(item['n0_cv_median'], 3)}、"
            f"N1 单次实现 {_fmt(item['n1_cv_single_rep_median'], 3)}；"
            f"模型/实盘 的 cv 比值中位数 N0 {_fmt(item['n0_over_e3_cv_median'], 3)}、"
            f"N1 {_fmt(item['n1_over_e3_cv_median'], 3)}。"
        )
        fifo = item.get("fifo")
        if fifo:
            lines.append(
                f"  - `fifo` 基线：E3 cv {_fmt(fifo['e3_cv'], 3)}（均值 {_fmt(fifo['e3_mean'], 1)} ms）、"
                f"N0 cv {_fmt(fifo['n0_cv'], 3)}、N1 单次实现 cv {_fmt(fifo['n1_cv_single_rep_median'], 3)}。"
            )
    lines.append("")
    for scenario, item in seed_var["summary"].items():
        ratio = item["n1_over_e3_cv_median"]
        verdict = ("仍明显小于实盘" if ratio is not None and ratio < 0.75
                   else "与实盘同量级" if ratio is not None and ratio < 1.25
                   else "大于实盘")
        lines.append(
            f"- `{scenario}`：注入 E3b-3 实测的服务时间与估计器输入偏差后，"
            f"模型的种子间 cv 相对实盘的比值中位数为 {_fmt(ratio, 3)}（{verdict}）。"
        )
    lines.append("- 结论：E3b-3 测到的服务时间噪声**不是** `v2_continuous_overload` 实盘运行间波动的"
                 "主要来源（模型只能复现约一半）；在 `v2_continuous_long_heavy` 上模型本就能复现"
                 "实盘的种子间变异，注入同一套噪声后略低。")
    lines.append("")
    lines.append("## 五、可以与不可以声称的结论")
    lines.append("")
    total_cells = sum(item["cells"] for item in ref["summary"].values())
    total_n0_inside = sum(item["n0_inside"] for item in ref["summary"].values())
    total_n1_inside = sum(item["n1_inside"] for item in ref["summary"].values())
    e3_single = gran["e3_archive_per_seed"]
    n0_single = gran["n0_per_seed"]
    lines.append("- **可以声称**：在 (重复, 场景, 条件) 粒度上，注入实测服务时间噪声后模型内仍无 "
                 "`strict_win_over_fifo`（E3d H-N3 成立，判据未变）。")
    lines.append("- **可以声称**：恒等对在噪声下逐位一致（H-N1），且这是实现层面的代数等价而非经验发现。")
    lines.append("- **可以声称**：单次实现粒度上 `strict_win_over_fifo` 的出现率为 "
                 f"实盘 E3 {len(e3_single['strict_wins'])}/{e3_single['judgments']}、"
                 f"模型注入噪声 {len(single['strict_wins'])}/{single['judgments']}、"
                 f"模型零噪声 {len(n0_single['strict_wins'])}/{n0_single['judgments']}；"
                 f"按种子取均值后三者合计 {pooled_strict} 个。"
                 "这是「单次实盘读数不可单独引用」的量化版本。")
    lines.append("- **需要限定**：「模型内触发率是实盘触发率的下界」获得的是**方向**支持（H-N2），"
                 "触发率本身仍是模型内数字，不是实盘数字。")
    lines.append("- **需要限定**：H-N4 的方向在分场景上不一致（overload 改善、long_heavy 恶化），"
                 "且噪声源只来自 `v2_continuous_overload` 的 720 行测量，long_heavy 没有保真度数据。")
    paired_notes = []
    for scenario, item in paired["per_scenario"].items():
        state = "区间不含 0" if item["delta_ci_excludes_zero"] else "区间含 0"
        direction = "N1 更差" if (item["seed_delta_mean"] or 0.0) < 0 else "N1 更好"
        paired_notes.append(
            f"`{scenario}` 的 Δ|比值−1| {state}（均值 {_fmt(item['seed_delta_mean'])}，{direction}）"
        )
    lines.append("- **需要限定**：H-N4 按预注册口径（条件均值比值）合并成立，但按本诊断的配对口径，"
                 + "；".join(paired_notes)
                 + "。因此预注册判据的通过**不足以**支撑「噪声解释了模型偏低」这一解释。")
    lines.append("- **不能声称**：不能把 E3d 的 |比值−1| 当作「噪声解释了 X% 的差距」的定量结论——"
                 "分母 E3 均值自身的相对标准误与效应量同量级（见第二节）。")
    lines.append(f"- **不能声称**：不能用 E3 归档的 3–5 个种子支撑「模型系统性低于实盘」这一类 "
                 f"20–30% 量级的断言：{total_cells} 个 (场景, 条件) 单元里，N0 的条件均值有 "
                 f"{total_n0_inside} 个、N1 有 {total_n1_inside} 个落在 E3 均值的 95% 区间内。")
    lines.append("- **不能声称**：E3b-3 测到的服务时间与估计器输入偏差是实盘运行间波动的主要来源——"
                 "在 overload 上注入后模型的种子间 cv 仍只有实盘的一半左右（见第四节）。")
    e3_pooled = gran["e3_archive_pooled_seeds"]
    model_pooled = (gran["n0_pooled_seeds"]["counts"].get("strict_win_over_fifo", 0)
                    + gran["n1_pooled_seeds_and_reps"]["counts"].get("strict_win_over_fifo", 0))
    lines.append(f"- **不能声称**：H-N3 的通过不能读作「模型与实盘一致」——按种子取均值后实盘 E3 有 "
                 f"{e3_pooled['counts'].get('strict_win_over_fifo', 0)}/{e3_pooled['judgments']} 个 "
                 f"`strict_win_over_fifo`，模型两个变体合计 {model_pooled} 个。"
                 "模型复现不出实盘的 strict win 计数，这是模型保真度的缺口，不是对实盘结论的确认。")
    lines.append("- **阅读约定**：本诊断不修改 E3d 的 `summary.md`（它是预注册实验的原始产物），"
                 "但其第六节「『E3c 系统性低于实盘源于缺失服务时间噪声』获得支持」这一处置句"
                 "**不得单独引用**，必须与本节一并阅读。")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("python -m benchmark.diagnostics_e3d_posthoc")
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    e3d_rows = _read(E3D_RAW)
    e3_rows = _read(E3_RAW)
    granularity = _granularity(e3d_rows, e3_rows)
    reference = _reference_uncertainty(e3d_rows, e3_rows)
    paired = _paired(e3d_rows, e3_rows)
    seed_var = _seed_variance(e3d_rows, e3_rows)
    payload = {
        "note": "事后探索诊断（补充诊断 L），未预注册；只读；不改变 E3d 的任何判据结论。",
        "inputs": {"e3d_raw": str(E3D_RAW), "e3_raw": str(E3_RAW)},
        "granularity": granularity,
        "reference_uncertainty": reference,
        "paired": paired,
        "seed_variance": seed_var,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    OUT_MD.write_text(_markdown(payload), encoding="utf-8")
    single = granularity["n1_single_realization"]
    print(f"[diag-L] N0 单次实现 strict={len(granularity['n0_per_seed']['strict_wins'])}"
          f"/{granularity['n0_per_seed']['judgments']}；"
          f"N1 单次实现 strict={len(single['strict_wins'])}/{single['judgments']}；"
          f"N1 按种子合并 strict={len(granularity['n1_per_seed_pooled_over_reps']['strict_wins'])}"
          f"/{granularity['n1_per_seed_pooled_over_reps']['judgments']}；"
          f"E3 实盘单次实现 strict={len(granularity['e3_archive_per_seed']['strict_wins'])}"
          f"/{granularity['e3_archive_per_seed']['judgments']}")
    for scenario, item in reference["summary"].items():
        print(f"[diag-L] {scenario} N0 落在 E3 95% 区间 {item['n0_inside']}/{item['cells']}，"
              f"N1 {item['n1_inside']}/{item['cells']}，相对 se {item['rel_se_min']:.3f}-{item['rel_se_max']:.3f}")
    for scenario, item in paired["per_scenario"].items():
        print(f"[diag-L] {scenario} 配对 Δ|比值-1|={item['seed_delta_mean']:.4f} "
              f"区间 [{item['seed_delta_ci_low']:.4f}, {item['seed_delta_ci_high']:.4f}] "
              f"不含0={item['delta_ci_excludes_zero']}；N0 几何比值 {item['geometric_ratio_n0']:.4f} "
              f"区间不含1={item['ratio_ci_excludes_one']}；"
              f"分辨 20%（10%）差异所需种子数：单条件口径 sd={item['pooled_log_sd_cells']:.4f} "
              f"需 {item['seeds_for_20pct_cell_sd']}（{item['seeds_for_10pct_cell_sd']}）个，"
              f"种子级（条件上取平均，乐观）sd={item['seed_log_ratio_n0_sd']:.4f} "
              f"需 {item['seeds_for_20pct']}（{item['seeds_for_10pct']}）个")
    for scenario, item in seed_var["summary"].items():
        print(f"[diag-L] {scenario} 种子间 cv 中位数 E3={item['e3_cv_median']:.3f} "
              f"N0={item['n0_cv_median']:.3f} "
              f"N1 单次实现={item['n1_cv_single_rep_median']:.3f} "
              f"（N1 合并 5 重复={item['n1_cv_median']:.3f}）；"
              f"模型/实盘 cv 比 N0={item['n0_over_e3_cv_median']:.3f} "
              f"N1 单次实现={item['n1_over_e3_cv_median']:.3f}")
    print(f"[diag-L] wrote {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
