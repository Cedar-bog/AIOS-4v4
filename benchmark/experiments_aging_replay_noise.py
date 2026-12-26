"""E3d：在 E3c 的确定性模型里注入 E3b-3 实测的服务时间与估计器输入偏差（预注册）。

**口径与判据见 `PREREG_v2.md` §E3d（在看到任何重放结果之前写定）。**

这是确定性模型实验，不是实盘复测。范围、种子、条件与统计口径与 E3c 主集完全相同；
变体 `N0`（= R0，零噪声对照）与 `N1`（注入实测噪声）。`N1` 的结果**不替换** E3c 的任何
结论，只用于界定其适用范围。

不修改 `aging-replay/` 的任何既有文件，不重跑墙钟实验，不调用任何真实 API。

产物：`docs-4v4/results-v2/aging-replay-noise/`。
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
from bisect import bisect_left
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .experiments_aging import CONDITIONS, RUN_COLUMNS, _extract_row
from .experiments_aging_replay import (
    MAIN_SEEDS,
    NUMERIC_COLUMNS,
    _run_replay,
    _scenario_cache,
    _variant_parameters,
)
from .experiments_aging_verdicts import SCENARIOS, monotone_pairs, verdict_row

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs-4v4" / "results-v2"
OUT_ROOT = RESULTS / "aging-replay-noise"
TMP_ROOT = ROOT / ".v3_tmp_aging_replay_noise"
E3C_ROOT = RESULTS / "aging-replay"
E3C_RAW = E3C_ROOT / "raw_runs.csv"
J_CHECK = E3C_ROOT / "overtake_fidelity_check.json"
REPLAY_MODULE = Path(__file__).resolve().parent / "experiments_aging_replay.py"
FIDELITY_CSV = RESULTS / "aging-fidelity" / "fidelity.csv"
E3_RAW = RESULTS / "aging" / "raw_runs.csv"

REPLICATES = 5
BUCKETS = 10
VOIDED = ("overtake_pairs", "overtaken_requests", "max_overtaken")
COMPARE_COLUMNS = tuple(name for name in NUMERIC_COLUMNS if name not in VOIDED)
EXTRA_COLUMNS = (
    "variant",
    "rep",
    "seed_set",
    "aging_fired",
    "aging_fired_requests",
    "ratio_fired",
    "ratio_fired_requests",
    "max_wait_at_selection_ms",
    "selection_calls",
    "branch_mismatch",
    "clamp_service",
    "clamp_observe",
    "noise_requests",
    "noise_below_range",
    "noise_above_range",
    "noise_service_mean_ms",
    "noise_observe_mean_ms",
)
RATIO_LABELS = ("ratio_0", "ratio_0.5", "ratio_1", "ratio_2", "ratio_4", "ratio_inf")
AGING_LABELS = ("aging_0.25", "aging_1.0", "aging_5.0")
IDENTITY_PAIRS = (("ratio_0", "hrrn"), ("ratio_inf", "shortest"))


def _coerce(value: Optional[str]) -> Any:
    if value is None or value == "":
        return value
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _pct(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = q * (len(ordered) - 1)
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    weight = position - low
    return ordered[low] * (1.0 - weight) + ordered[high] * weight


def _stats(values: Sequence[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {"n": 0, "mean": None, "median": None, "p05": None, "p95": None,
                "min": None, "max": None}
    return {
        "n": len(values),
        "mean": round(fmean(values), 3),
        "median": round(_pct(values, 0.5) or 0.0, 3),
        "p05": round(_pct(values, 0.05) or 0.0, 3),
        "p95": round(_pct(values, 0.95) or 0.0, 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


# ---------------------------------------------------------------- 自检门


def _gate_j() -> Dict[str, Any]:
    """自检门 (1)：补充诊断 J 必须在 `_simulate` 改动之后重跑且全部通过。

    判据：73 个 `fifo` 运行、口径 R 三列与 23 列全部逐位一致，且
    `overtake_fidelity_check.json` 的修改时间晚于 `experiments_aging_replay.py`。
    """
    payload = json.loads(J_CHECK.read_text(encoding="utf-8"))
    module_mtime = REPLAY_MODULE.stat().st_mtime
    check_mtime = J_CHECK.stat().st_mtime
    info = {
        "population": int(payload["population"]),
        "r_columns_match_archive": bool(payload["self_check"]["r_columns_match_archive"]),
        "column_mismatches": len(payload["self_check"]["column_mismatches"]),
        "r_mismatches": len(payload["self_check"]["mismatches"]),
        "check_newer_than_replay_module": check_mtime > module_mtime,
    }
    info["passed"] = bool(
        info["population"] == 73
        and info["r_columns_match_archive"]
        and info["column_mismatches"] == 0
        and info["r_mismatches"] == 0
        and info["check_newer_than_replay_module"]
    )
    return info


# ---------------------------------------------------------------- 噪声


def _load_fidelity() -> List[Dict[str, float]]:
    with FIDELITY_CSV.open(encoding="utf-8", newline="") as fh:
        records = []
        for row in csv.DictReader(fh):
            records.append({
                "planned": float(row["planned_service_ms"]),
                "service_error": float(row["service_error_ms"]),
                "observe_error": float(row["observe_error_ms"]),
            })
    return records


def _build_buckets(records: Sequence[Dict[str, float]]) -> Tuple[List[List[Dict[str, float]]],
                                                                 List[float], float, float]:
    ordered = sorted(records, key=lambda item: item["planned"])
    size = len(ordered) // BUCKETS
    if size * BUCKETS != len(ordered):
        raise SystemExit(f"[e3d] fidelity 行数 {len(ordered)} 不能被 {BUCKETS} 整除")
    buckets = [ordered[index * size:(index + 1) * size] for index in range(BUCKETS)]
    edges = [bucket[-1]["planned"] for bucket in buckets]
    return buckets, edges, ordered[0]["planned"], ordered[-1]["planned"]


def _noise_table(
    rows: Sequence[Dict[str, Any]],
    buckets: Sequence[Sequence[Dict[str, float]]],
    edges: Sequence[float],
    low: float,
    high: float,
    scenario: str,
    seed: int,
    rep: int,
) -> Tuple[List[Tuple[float, float]], Dict[str, Any]]:
    """按 (场景, 种子, 重复序号) 建表；种子**不含**条件，同一表被 12 个条件共享。"""
    rng = random.Random(f"E3d|{scenario}|{seed}|{rep}")
    table: List[Tuple[float, float]] = []
    below = 0
    above = 0
    for row in rows:
        planned = float(row["service_ms"])
        if planned < low:
            below += 1
        elif planned > high:
            above += 1
        index = bisect_left(edges, planned)
        if index >= BUCKETS:
            index = BUCKETS - 1
        bucket = buckets[index]
        pick = bucket[rng.randrange(len(bucket))]
        table.append((pick["service_error"], pick["observe_error"]))
    info = {
        "scenario": scenario,
        "seed": seed,
        "rep": rep,
        "requests": len(rows),
        "below_range": below,
        "above_range": above,
        "service_mean_ms": round(fmean(item[0] for item in table), 3),
        "observe_mean_ms": round(fmean(item[1] for item in table), 3),
    }
    return table, info


# ---------------------------------------------------------------- 重放


def _replay(
    variant: str,
    rep: int,
    scenario: str,
    seed: int,
    label: str,
    policy: str,
    selection_params: Dict[str, Any],
    rows: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    calibration: Dict[str, Any],
    params: Dict[str, Any],
    noise: Optional[Sequence[Tuple[float, float]]],
    range_counts: Dict[str, int],
    noise_means: Tuple[float, float],
) -> Dict[str, Any]:
    job_dir = TMP_ROOT / variant / f"rep{rep}" / scenario / f"{label}_seed{seed}"
    result = _run_replay(job_dir, rows, config, policy, selection_params, calibration,
                         params, noise)
    row = _extract_row(f"{variant}/rep{rep}/{scenario}/{label}/seed{seed}",
                       scenario, seed, label, policy, selection_params, result)
    row["variant"] = variant
    row["rep"] = rep
    row["seed_set"] = "main"
    row.update(result["instrumentation"])
    row["clamp_service"] = result["clamping"]["service"]
    row["clamp_observe"] = result["clamping"]["observe"]
    row["noise_requests"] = len(rows)
    row["noise_below_range"] = range_counts["below"]
    row["noise_above_range"] = range_counts["above"]
    row["noise_service_mean_ms"] = noise_means[0]
    row["noise_observe_mean_ms"] = noise_means[1]
    shutil.rmtree(job_dir, ignore_errors=True)
    return row


# ---------------------------------------------------------------- 判定


def _identity(rows: Sequence[Dict[str, Any]], columns: Sequence[str]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    for rep in sorted({int(row["rep"]) for row in rows}):
        subset = [row for row in rows if int(row["rep"]) == rep]
        index = {(row["scenario"], row["label"], int(row["seed"])): row for row in subset}
        for scenario in SCENARIOS:
            seeds = sorted({int(row["seed"]) for row in subset if row["scenario"] == scenario})
            for left, right in IDENTITY_PAIRS:
                compared = 0
                mismatches: List[Dict[str, Any]] = []
                for seed in seeds:
                    a = index.get((scenario, left, seed))
                    b = index.get((scenario, right, seed))
                    if a is None or b is None:
                        continue
                    for column in columns:
                        compared += 1
                        if a[column] != b[column]:
                            mismatches.append({"seed": seed, "column": column,
                                               "left": a[column], "right": b[column]})
                entries.append({
                    "rep": rep,
                    "scenario": scenario,
                    "left": left,
                    "right": right,
                    "seeds": len(seeds),
                    "values_compared": compared,
                    "mismatches": len(mismatches),
                    "examples": mismatches[:5],
                })
    return entries


def _aging_rate(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    fired = sum(int(row["aging_fired"]) for row in rows)
    calls = sum(int(row["selection_calls"]) for row in rows)
    return {
        "runs": len(rows),
        "aging_fired": fired,
        "selection_calls": calls,
        "rate": fired / calls if calls else None,
    }


def _verdicts(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    for rep in sorted({int(row["rep"]) for row in rows}):
        subset = [row for row in rows if int(row["rep"]) == rep]
        for scenario in SCENARIOS:
            scoped = [row for row in subset if row["scenario"] == scenario]
            if not scoped:
                continue
            for label, _policy, _params in CONDITIONS:
                if label == "fifo":
                    continue
                item = verdict_row(scoped, scenario, label)
                item["rep"] = rep
                entries.append(item)
    return entries


def _crosscheck(n0_rows: Sequence[Dict[str, Any]], n1_rows: Sequence[Dict[str, Any]],
                e3_rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        per_label: List[Dict[str, Any]] = []
        for label, _policy, _params in CONDITIONS:
            archived = [float(row["response_mean"]) for row in e3_rows
                        if row["scenario"] == scenario and row["label"] == label]
            n0 = [float(row["response_mean"]) for row in n0_rows
                  if row["scenario"] == scenario and row["label"] == label]
            n1 = [float(row["response_mean"]) for row in n1_rows
                  if row["scenario"] == scenario and row["label"] == label]
            if not archived or not n0 or not n1:
                continue
            e3_mean = fmean(archived)
            n0_mean = fmean(n0)
            n1_mean = fmean(n1)
            n0_ratio = n0_mean / e3_mean if e3_mean else None
            n1_ratio = n1_mean / e3_mean if e3_mean else None
            per_label.append({
                "label": label,
                "e3_mean": round(e3_mean, 3),
                "n0_mean": round(n0_mean, 3),
                "n1_mean": round(n1_mean, 3),
                "n0_ratio": round(n0_ratio, 4) if n0_ratio is not None else None,
                "n1_ratio": round(n1_ratio, 4) if n1_ratio is not None else None,
                "n0_abs_dev": abs(n0_ratio - 1.0) if n0_ratio is not None else None,
                "n1_abs_dev": abs(n1_ratio - 1.0) if n1_ratio is not None else None,
            })
        entries.append({
            "scenario": scenario,
            "cells": len(per_label),
            "per_label": per_label,
            "n0_mean_abs_dev": round(fmean(item["n0_abs_dev"] for item in per_label), 4),
            "n1_mean_abs_dev": round(fmean(item["n1_abs_dev"] for item in per_label), 4),
        })
    pooled_n0 = fmean(item["n0_abs_dev"] for entry in entries for item in entry["per_label"])
    pooled_n1 = fmean(item["n1_abs_dev"] for entry in entries for item in entry["per_label"])
    return {
        "entries": entries,
        "pooled_n0_mean_abs_dev": round(pooled_n0, 4),
        "pooled_n1_mean_abs_dev": round(pooled_n1, 4),
    }


def _monotone(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    for rep in sorted({int(row["rep"]) for row in rows}):
        subset = [row for row in rows if int(row["rep"]) == rep]
        for scenario in SCENARIOS:
            seeds = sorted({int(row["seed"]) for row in subset if row["scenario"] == scenario})
            if not seeds:
                continue
            runs = {(row["scenario"], row["label"], int(row["seed"])): row
                    for row in subset if row["scenario"] == scenario}
            for labels, column, expect_decrease in (
                (RATIO_LABELS, "response_mean", True),
                (AGING_LABELS, "long_p99_queue_wait_ms", False),
            ):
                for pair in monotone_pairs(runs, scenario, labels, column, seeds, expect_decrease):
                    pair["rep"] = rep
                    pair["scenario"] = scenario
                    pair["seeds"] = len(seeds)
                    entries.append(pair)
    return entries


def _selfcheck_n0(n0_rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """自检门 (2)：N0 的 96 行必须与归档 R0 主集在全部 23 列上逐位一致。"""
    with E3C_RAW.open(encoding="utf-8", newline="") as fh:
        archive = [{key: _coerce(value) for key, value in row.items()}
                   for row in csv.DictReader(fh)]
    index = {(row["scenario"], row["label"], int(row["seed"])): row
             for row in archive if row["variant"] == "R0" and row["seed_set"] == "main"}
    mismatches: List[Dict[str, Any]] = []
    compared = 0
    missing: List[str] = []
    for row in n0_rows:
        key = (row["scenario"], row["label"], int(row["seed"]))
        archived = index.get(key)
        if archived is None:
            missing.append(f"{key[0]}/{key[1]}/seed{key[2]}")
            continue
        for column in NUMERIC_COLUMNS:
            compared += 1
            if row[column] != archived[column]:
                mismatches.append({"key": f"{key[0]}/{key[1]}/seed{key[2]}",
                                   "column": column,
                                   "archived": archived[column], "replayed": row[column]})
    return {
        "n0_rows": len(n0_rows),
        "archived_rows": len(index),
        "values_compared": compared,
        "mismatches": len(mismatches),
        "missing": missing,
        "examples": mismatches[:10],
        "passed": bool(len(n0_rows) == 96 and len(index) == 96 and not missing
                       and not mismatches),
    }


# ---------------------------------------------------------------- 产物


def _write_outputs(payload: Dict[str, Any], rows: Sequence[Dict[str, Any]]) -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    fieldnames = list(RUN_COLUMNS) + list(EXTRA_COLUMNS)
    with (OUT_ROOT / "raw_runs.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    (OUT_ROOT / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    gate = payload["gate_j"]
    check = payload["selfcheck_n0"]
    source = payload["noise_source"]
    injected = payload["noise_injected"]
    clamping = payload["clamping"]
    hypotheses = payload["hypotheses"]
    aging = payload["aging_rate"]

    lines: List[str] = []
    lines.append("# E3d：在 E3c 确定性模型里注入 E3b-3 实测噪声（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3d（在看到任何重放结果之前写定）；"
                 "脚本 `benchmark/experiments_aging_replay_noise.py`。")
    lines.append("**这是确定性模型实验，不是实盘复测。** 不修改 `aging-replay/` 的任何既有文件，"
                 "不重跑墙钟实验，不调用任何真实 API。")
    lines.append("")
    lines.append("## 零、自检")
    lines.append("")
    lines.append(f"- 门 (1) 补充诊断 J：`{gate['population']}` 个 `fifo` 运行，"
                 f"口径 R 三列与 23 列全部逐位一致 = **{'是' if gate['r_columns_match_archive'] else '否'}**；"
                 f"检查文件晚于 `_simulate` 所在模块 = **{'是' if gate['check_newer_than_replay_module'] else '否'}**。")
    lines.append(f"- 门 (2) N0 复现 E3c：`{check['n0_rows']}` 行对归档 R0 主集 `{check['archived_rows']}` 行，"
                 f"比较 `{check['values_compared']}` 个值，不一致 `{check['mismatches']}` 处"
                 f"（缺失 `{len(check['missing'])}` 条）。")
    lines.append(f"- 门 (1) 通过 = **{'是' if gate['passed'] else '否'}**；"
                 f"门 (2) 通过 = **{'是' if check['passed'] else '否'}**。")
    if not (gate["passed"] and check["passed"]):
        lines.append("")
        lines.append("**自检未通过：本实验作废。**")
        (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    lines.append("")
    lines.append("## 一、范围与运行数")
    lines.append("")
    lines.append(f"- 场景 / 种子 / 条件与 E3c 主集完全相同："
                 f"`v2_continuous_overload` 种子 0–4、`v2_continuous_long_heavy` 种子 0–2，12 个条件。")
    lines.append(f"- N0 `{payload['runs']['N0']}` 次（零噪声对照）、"
                 f"N1 `{payload['runs']['N1']}` 次（{REPLICATES} 个重复），合计 `{payload['runs']['total']}` 次确定性重放。")
    lines.append(f"- 噪声表 `{payload['noise_tables']}` 张，每张 `{payload['noise_draws_per_table']}` 个请求，"
                 f"合计 `{payload['noise_draws_total']}` 次有放回抽样；"
                 f"随机种子只由 (场景, 种子, 重复序号) 决定，**不含条件**。")
    lines.append(f"- 条件自助抽样：按 `planned_service_ms` 十分位分 {BUCKETS} 桶，每桶 "
                 f"`{payload['bucket_size']}` 行；同一行同时取 `(service_error_ms, observe_error_ms)`。")
    lines.append("")
    lines.append("## 二、噪声来源与实际注入（全部如实报告）")
    lines.append("")
    lines.append("| 量 | 源分布（720 行） | 实际注入（全部抽样） |")
    lines.append("| --- | --- | --- |")
    for name, key in (("计划服务 ms", "planned"), ("服务偏差 ms", "service_error"),
                      ("估计器输入偏差 ms", "observe_error")):
        src = source[key]
        inj = injected.get(key)
        lines.append(f"| {name} | n={src['n']} 均值 {_fmt(src['mean'])} 中位 {_fmt(src['median'])} "
                     f"p05 {_fmt(src['p05'])} p95 {_fmt(src['p95'])} "
                     f"min {_fmt(src['min'])} max {_fmt(src['max'])} | "
                     + (f"n={inj['n']} 均值 {_fmt(inj['mean'])} 中位 {_fmt(inj['median'])} "
                        f"p05 {_fmt(inj['p05'])} p95 {_fmt(inj['p95'])} "
                        f"min {_fmt(inj['min'])} max {_fmt(inj['max'])} |"
                        if inj else "— |"))
    lines.append("")
    lines.append(f"- 计划服务越界：`fidelity.csv` 覆盖 `[{_fmt(source['planned']['min'])}"
                 f", {_fmt(source['planned']['max'])}]` ms；"
                 f"按 (场景, 种子) 去重后低于下界的请求 `{payload['range_counts']['unique_below']}` 个、"
                 f"高于上界的请求 `{payload['range_counts']['unique_above']}` 个"
                 f"（抽样层面分别为 `{payload['range_counts']['below']}` / "
                 f"`{payload['range_counts']['above']}` 次）；"
                 f"**越界请求按最近边缘桶抽样**（预注册未规定越界归属，此为实现约定，必须披露）。")
    lines.append(f"- 截断：实际服务时长下限 0.001 s 触发 `{clamping['service']}` 次"
                 f"（涉及 `{clamping['runs_with_service_clamp']}` 次运行）；"
                 f"估计器输入下限 0.0 ms 触发 `{clamping['observe']}` 次"
                 f"（涉及 `{clamping['runs_with_observe_clamp']}` 次运行）。")
    lines.append("- 注入分布的边际矩与源分布**不同是条件自助抽样的必然结果**：桶权重跟随目标场景的计划服务"
                 "分布，而不是源测量的分布；保留的是「偏差对服务长度的依赖」与两个偏差的配对相关性，"
                 "不是源分布的边际。")
    lines.append("")
    lines.append("## 三、H-N1（验证性）恒等性")
    lines.append("")
    lines.append(f"- 比较列 {len(COMPARE_COLUMNS)} 个（剔除三个作废越位列）；"
                 f"另有 23 列口径的计数供对照。")
    lines.append(f"- N1：条目 `{hypotheses['H-N1']['entries']}` 条、比较值 "
                 f"`{hypotheses['H-N1']['values_compared']}` 个、不一致 "
                 f"`{hypotheses['H-N1']['mismatches']}` 处（{len(COMPARE_COLUMNS)} 列口径）；"
                 f"23 列口径不一致 `{hypotheses['H-N1']['mismatches_23']}` 处。")
    lines.append(f"- **H-N1 {'成立' if hypotheses['H-N1']['passed'] else '不成立'}**。")
    lines.append("- 注：`hrrn` 与 `ratio_threshold(k=0)` 读取同一个估计器的 `predict`，"
                 "argmax 对加常数不变；`ratio_inf` 与 `shortest` 同为最短优先。"
                 "因此该恒等性是实现层面的代数等价，N1 检验的是噪声是否破坏它，"
                 "而不是一条新的经验发现。")
    lines.append(f"- 处置：{'无需改写。' if hypotheses['H-N1']['passed'] else '**报告 5.21 结果一必须收缩为「仅在零噪声模型内成立」，并在附录 C 新增一行。**'}")
    lines.append("")
    lines.append("## 四、H-N2（验证性）`aging_5.0` 老化分支触发率")
    lines.append("")
    lines.append("| 口径 | 运行数 | 触发次数 | 选择调用 | 触发率 |")
    lines.append("| --- | --- | --- | --- | --- |")
    lines.append(f"| N0 合并 | {aging['N0']['runs']} | {aging['N0']['aging_fired']} | "
                 f"{aging['N0']['selection_calls']} | {_fmt(aging['N0']['rate'], 6)} |")
    lines.append(f"| N1 合并（{REPLICATES} 重复） | {aging['N1']['runs']} | {aging['N1']['aging_fired']} | "
                 f"{aging['N1']['selection_calls']} | {_fmt(aging['N1']['rate'], 6)} |")
    for scenario in SCENARIOS:
        lines.append(f"| N0 / {scenario} | {aging['N0_by_scenario'][scenario]['runs']} | "
                     f"{aging['N0_by_scenario'][scenario]['aging_fired']} | "
                     f"{aging['N0_by_scenario'][scenario]['selection_calls']} | "
                     f"{_fmt(aging['N0_by_scenario'][scenario]['rate'], 6)} |")
        lines.append(f"| N1 / {scenario} | {aging['N1_by_scenario'][scenario]['runs']} | "
                     f"{aging['N1_by_scenario'][scenario]['aging_fired']} | "
                     f"{aging['N1_by_scenario'][scenario]['selection_calls']} | "
                     f"{_fmt(aging['N1_by_scenario'][scenario]['rate'], 6)} |")
    lines.append("")
    direction_text = {"higher": "N1 更高", "equal": "持平", "lower": "**N1 更低**"}
    direction_parts = [
        f"`{scenario}` {direction_text[direction]}"
        for scenario, direction in hypotheses["H-N2"]["per_scenario_direction"].items()
    ]
    lines.append("- 判据用的是**合并口径**（N1 高于 N0）；分场景方向："
                 + "；".join(direction_parts) + "。")
    lines.append(f"- 是否有场景出现**反向**（N1 低于 N0）："
                 f"**{'是，必须一并报告' if hypotheses['H-N2']['per_scenario_reversal'] else '否'}**"
                 f"（两边都是 0 触发记为持平，不算反向）。")
    lines.append(f"- **H-N2 {'成立' if hypotheses['H-N2']['passed'] else '不成立'}**。")
    lines.append(f"- 处置：{'「模型内触发率是实盘触发率的下界」这一表述获得支持。' if hypotheses['H-N2']['passed'] else '**「模型内触发率是实盘触发率的下界」必须撤回或改写为「未获本实验支持」。**'}")
    lines.append("")
    lines.append("## 五、H-N3（验证性）`strict_win_over_fifo`")
    lines.append("")
    lines.append(f"- N1 下 {hypotheses['H-N3']['verdicts']} 个 (重复, 场景, 条件) 判定中，"
                 f"`strict_win_over_fifo` 出现 `{hypotheses['H-N3']['strict_wins']}` 次。")
    if hypotheses["H-N3"]["examples"]:
        for item in hypotheses["H-N3"]["examples"]:
            lines.append(f"  - rep{item['rep']} `{item['scenario']}` `{item['label']}`："
                         f"mean 比值 {_fmt(item['mean_response_ratio'], 4)}、"
                         f"p95 比值 {_fmt(item['p95_response_ratio'], 4)}、"
                         f"long_p99 比值 {_fmt(item['long_p99_wait_ratio'], 4)}、"
                         f"jain 差 {_fmt(item['jain_slowdown_diff'], 4)}")
    lines.append(f"- N0 对照：`strict_win_over_fifo` 出现 `{hypotheses['H-N3']['n0_strict_wins']}` 次。")
    lines.append(f"- **H-N3 {'成立' if hypotheses['H-N3']['passed'] else '不成立'}**。")
    lines.append(f"- 处置：{'无需改写。' if hypotheses['H-N3']['passed'] else '**报告 5.21 结果四（H3c-7）的适用范围必须改写为「仅零噪声成立」，并在附录 C 新增一行。**'}")
    lines.append("")
    lines.append("## 六、H-N4（验证性）与 E3 归档的距离")
    lines.append("")
    lines.append("| 场景 | 条件数 | N0 平均 \\|比值−1\\| | N1 平均 \\|比值−1\\| |")
    lines.append("| --- | --- | --- | --- |")
    for entry in hypotheses["H-N4"]["entries"]:
        lines.append(f"| {entry['scenario']} | {entry['cells']} | "
                     f"{_fmt(entry['n0_mean_abs_dev'], 4)} | {_fmt(entry['n1_mean_abs_dev'], 4)} |")
    lines.append(f"| **合并** | {hypotheses['H-N4']['cells']} | "
                 f"{_fmt(hypotheses['H-N4']['pooled_n0'], 4)} | "
                 f"{_fmt(hypotheses['H-N4']['pooled_n1'], 4)} |")
    lines.append("")
    lines.append("| 场景 | 条件 | E3 均值 | N0 均值 | N1 均值 | N0/E3 | N1/E3 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for entry in hypotheses["H-N4"]["entries"]:
        for item in entry["per_label"]:
            lines.append(f"| {entry['scenario']} | {item['label']} | {_fmt(item['e3_mean'])} | "
                         f"{_fmt(item['n0_mean'])} | {_fmt(item['n1_mean'])} | "
                         f"{_fmt(item['n0_ratio'], 4)} | {_fmt(item['n1_ratio'], 4)} |")
    lines.append("")
    lines.append(f"- **H-N4 {'成立' if hypotheses['H-N4']['passed'] else '不成立'}**"
                 f"（判据：N1 的 |比值−1| 均值严格小于 N0）。")
    lines.append(f"- 处置：{'「E3c 系统性低于实盘源于缺失服务时间噪声」获得支持。' if hypotheses['H-N4']['passed'] else '**「E3c 系统性低于实盘源于缺失服务时间噪声」这一解释必须撤回或改写为「未获本实验支持」。**'}")
    lines.append("")
    lines.append("## 七、H-N5（探索性）单调性计数")
    lines.append("")
    lines.append("**探索性，只记录，不作判定**，不得用来加强或削弱任何验证性结论。")
    lines.append("")
    lines.append("| 变体 | 重复 | 条目数 | 方向一致 | 全部严格 | reverse 合计 | ties 合计 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in payload["monotone_counts"]:
        lines.append(f"| {item['variant']} | {item['rep']} | {item['entries']} | "
                     f"{item['direction_consistent']} | {item['all_strict']} | "
                     f"{item['reverse']} | {item['ties']} |")
    lines.append("")
    lines.append("## 八、判据汇总与适用范围")
    lines.append("")
    lines.append("| 假设 | 类型 | 结论 |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| H-N1 恒等性 | 验证性 | {'成立' if hypotheses['H-N1']['passed'] else '不成立'} |")
    lines.append(f"| H-N2 老化触发率 | 验证性 | {'成立' if hypotheses['H-N2']['passed'] else '不成立'} |")
    lines.append(f"| H-N3 无 strict_win | 验证性 | {'成立' if hypotheses['H-N3']['passed'] else '不成立'} |")
    lines.append(f"| H-N4 更接近 E3 | 验证性 | {'成立' if hypotheses['H-N4']['passed'] else '不成立'} |")
    lines.append("| H-N5 单调性 | 探索性 | 只记录，不作判定 |")
    lines.append("")
    lines.append("- **N1 的结果不替换 E3c 的任何结论，只用于界定其适用范围。**")
    lines.append("- 口径 R 的三列（`overtake_pairs` / `overtaken_requests` / `max_overtaken`）"
                 "在本归档中一律作废，仅为保持列结构而保留。")
    lines.append("- 两个口径的数字都已给出，不得只报有利的一侧。")
    lines.append("")
    lines.append("## 九、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("python -m benchmark.diagnostics_e3c_overtake_fidelity   # 门 (1)，须在改动 _simulate 之后重跑")
    lines.append("python -m benchmark.experiments_aging_replay_noise     # 门 (2) + 全部 576 次重放")
    lines.append("```")
    lines.append("")
    lines.append("## 十、局限")
    lines.append("")
    lines.append(f"- 噪声只覆盖服务时间与估计器输入；入队侧 `enqueue_gap` / `collector_delay` / "
                 f"`sched_wait` 未注入（R1 已用中位数 δ_c 建模）。")
    lines.append(f"- 噪声源只有 {source['planned']['n']} 行、来自 `v2_continuous_overload` 的实盘测量；"
                 f"`long_heavy` 的计划服务时间超出该范围 `{payload['range_counts']['unique_above']}` 个请求，"
                 f"其噪声幅度按最高桶抽样，可能低估长请求的绝对偏差。")
    lines.append(f"- 有放回抽样把同一行的两个偏差绑定，保留了相关性，但不保留时间结构（同一 run 内的先后依赖）。")
    lines.append(f"- {REPLICATES} 个重复只刻画噪声实现的抽样变异，不是实盘的运行间变异。")
    lines.append("")
    (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["full", "gate"], default="full")
    args = parser.parse_args(argv)

    gate = _gate_j()
    print(f"[e3d] 门 (1) 补充诊断 J：passed={gate['passed']} "
          f"population={gate['population']} column_mismatches={gate['column_mismatches']}",
          flush=True)
    if not gate["passed"]:
        raise SystemExit("[e3d] 自检门 (1) 未通过：本实验作废，请先重跑 "
                         "`python -m benchmark.diagnostics_e3c_overtake_fidelity`")
    if args.mode == "gate":
        print(json.dumps(gate, ensure_ascii=False, sort_keys=True))
        return 0

    params = _variant_parameters()["R0"]
    records = _load_fidelity()
    buckets, edges, low, high = _build_buckets(records)
    cache: Dict[Tuple[str, int], Any] = {}

    rows_out: List[Dict[str, Any]] = []
    table_infos: List[Dict[str, Any]] = []
    injected_service: List[float] = []
    injected_observe: List[float] = []
    range_counts = {"below": 0, "above": 0, "unique_below": 0, "unique_above": 0}
    unique_range: Dict[Tuple[str, int], Dict[str, int]] = {}
    draws_per_table = 0

    for scenario in SCENARIOS:
        for seed in MAIN_SEEDS[scenario]:
            key = (scenario, seed)
            if key not in cache:
                cache[key] = _scenario_cache(scenario, seed)
            scenario_rows, config, calibration = cache[key]
            draws_per_table = len(scenario_rows)

            for label, policy, selection_params in CONDITIONS:
                rows_out.append(_replay(
                    "N0", 0, scenario, seed, label, policy, selection_params,
                    scenario_rows, config, calibration, params, None,
                    {"below": 0, "above": 0}, (0.0, 0.0),
                ))

            for rep in range(REPLICATES):
                table, info = _noise_table(scenario_rows, buckets, edges, low, high,
                                           scenario, seed, rep)
                table_infos.append(info)
                range_counts["below"] += info["below_range"]
                range_counts["above"] += info["above_range"]
                unique_range.setdefault((scenario, seed),
                                        {"below": info["below_range"],
                                         "above": info["above_range"]})
                injected_service.extend(item[0] for item in table)
                injected_observe.extend(item[1] for item in table)
                means = (info["service_mean_ms"], info["observe_mean_ms"])
                counts = {"below": info["below_range"], "above": info["above_range"]}
                for label, policy, selection_params in CONDITIONS:
                    rows_out.append(_replay(
                        "N1", rep, scenario, seed, label, policy, selection_params,
                        scenario_rows, config, calibration, params, table, counts, means,
                    ))
            print(f"[e3d] {scenario} seed{seed} 完成，累计 {len(rows_out)} 次重放", flush=True)

    shutil.rmtree(TMP_ROOT, ignore_errors=True)
    range_counts["unique_below"] = sum(item["below"] for item in unique_range.values())
    range_counts["unique_above"] = sum(item["above"] for item in unique_range.values())

    n0_rows = [row for row in rows_out if row["variant"] == "N0"]
    n1_rows = [row for row in rows_out if row["variant"] == "N1"]
    check = _selfcheck_n0(n0_rows)
    print(f"[e3d] 门 (2) N0 复现 E3c：passed={check['passed']} "
          f"compared={check['values_compared']} mismatches={check['mismatches']}", flush=True)

    with E3_RAW.open(encoding="utf-8", newline="") as fh:
        e3_rows = list(csv.DictReader(fh))

    identity_20 = _identity(n1_rows, COMPARE_COLUMNS)
    identity_23 = _identity(n1_rows, NUMERIC_COLUMNS)

    n0_aging = [row for row in n0_rows if row["label"] == "aging_5.0"]
    n1_aging = [row for row in n1_rows if row["label"] == "aging_5.0"]
    aging = {
        "N0": _aging_rate(n0_aging),
        "N1": _aging_rate(n1_aging),
        "N0_by_scenario": {scenario: _aging_rate([row for row in n0_aging
                                                  if row["scenario"] == scenario])
                           for scenario in SCENARIOS},
        "N1_by_scenario": {scenario: _aging_rate([row for row in n1_aging
                                                  if row["scenario"] == scenario])
                           for scenario in SCENARIOS},
    }

    n1_verdicts = _verdicts(n1_rows)
    n0_verdicts = _verdicts(n0_rows)
    strict = [item for item in n1_verdicts if item["verdict"] == "strict_win_over_fifo"]
    n0_strict = [item for item in n0_verdicts if item["verdict"] == "strict_win_over_fifo"]

    crosscheck = _crosscheck(n0_rows, n1_rows, e3_rows)

    monotone_n0 = _monotone(n0_rows)
    monotone_n1 = _monotone(n1_rows)

    def _counts(entries: Sequence[Dict[str, Any]], variant: str, rep: int) -> Dict[str, Any]:
        return {
            "variant": variant,
            "rep": rep,
            "entries": len(entries),
            "direction_consistent": sum(1 for item in entries if item["direction_consistent"]),
            "all_strict": sum(1 for item in entries if item["all_strict"]),
            "reverse": sum(int(item["reverse"]) for item in entries),
            "ties": sum(int(item["ties"]) for item in entries),
        }

    monotone_counts = [_counts(monotone_n0, "N0", 0)]
    monotone_counts += [_counts([item for item in monotone_n1 if int(item["rep"]) == rep],
                                "N1", rep)
                        for rep in range(REPLICATES)]

    clamping = {
        "service": sum(int(row["clamp_service"]) for row in n1_rows),
        "observe": sum(int(row["clamp_observe"]) for row in n1_rows),
        "runs_with_service_clamp": sum(1 for row in n1_rows if int(row["clamp_service"])),
        "runs_with_observe_clamp": sum(1 for row in n1_rows if int(row["clamp_observe"])),
        "n0_service": sum(int(row["clamp_service"]) for row in n0_rows),
        "n0_observe": sum(int(row["clamp_observe"]) for row in n0_rows),
    }

    n1_rate = aging["N1"]["rate"]
    n0_rate = aging["N0"]["rate"]
    per_scenario_direction: Dict[str, str] = {}
    for scenario in SCENARIOS:
        n1_scenario = aging["N1_by_scenario"][scenario]["rate"] or 0.0
        n0_scenario = aging["N0_by_scenario"][scenario]["rate"] or 0.0
        if n1_scenario > n0_scenario:
            per_scenario_direction[scenario] = "higher"
        elif n1_scenario < n0_scenario:
            per_scenario_direction[scenario] = "lower"
        else:
            per_scenario_direction[scenario] = "equal"
    per_scenario_reversal = any(direction == "lower"
                                for direction in per_scenario_direction.values())

    hypotheses = {
        "H-N1": {
            "type": "验证性",
            "entries": len(identity_20),
            "values_compared": sum(item["values_compared"] for item in identity_20),
            "mismatches": sum(item["mismatches"] for item in identity_20),
            "mismatches_23": sum(item["mismatches"] for item in identity_23),
            "passed": all(item["mismatches"] == 0 for item in identity_20),
        },
        "H-N2": {
            "type": "验证性",
            "n0_rate": n0_rate,
            "n1_rate": n1_rate,
            "per_scenario_direction": per_scenario_direction,
            "per_scenario_reversal": per_scenario_reversal,
            "passed": bool(n1_rate is not None and n0_rate is not None and n1_rate > n0_rate),
        },
        "H-N3": {
            "type": "验证性",
            "verdicts": len(n1_verdicts),
            "strict_wins": len(strict),
            "n0_strict_wins": len(n0_strict),
            "examples": strict[:10],
            "passed": not strict,
        },
        "H-N4": {
            "type": "验证性",
            "entries": crosscheck["entries"],
            "cells": sum(entry["cells"] for entry in crosscheck["entries"]),
            "pooled_n0": crosscheck["pooled_n0_mean_abs_dev"],
            "pooled_n1": crosscheck["pooled_n1_mean_abs_dev"],
            "passed": bool(crosscheck["pooled_n1_mean_abs_dev"]
                           < crosscheck["pooled_n0_mean_abs_dev"]),
        },
        "H-N5": {"type": "探索性", "note": "只记录，不作判定"},
    }

    payload = {
        "gate_j": gate,
        "selfcheck_n0": check,
        "runs": {"N0": len(n0_rows), "N1": len(n1_rows), "total": len(rows_out)},
        "replicates": REPLICATES,
        "buckets": BUCKETS,
        "bucket_size": len(buckets[0]),
        "noise_tables": len(table_infos),
        "noise_draws_per_table": draws_per_table,
        "noise_draws_total": len(injected_service),
        "range_counts": range_counts,
        "noise_source": {
            "planned": _stats([item["planned"] for item in records]),
            "service_error": _stats([item["service_error"] for item in records]),
            "observe_error": _stats([item["observe_error"] for item in records]),
        },
        "noise_injected": {
            "service_error": _stats(injected_service),
            "observe_error": _stats(injected_observe),
        },
        "noise_tables_detail": table_infos,
        "clamping": clamping,
        "aging_rate": aging,
        "identity_n1_20": identity_20,
        "identity_n1_23": identity_23,
        "verdicts_n1": n1_verdicts,
        "verdicts_n0": n0_verdicts,
        "crosscheck": crosscheck,
        "monotone_n0": monotone_n0,
        "monotone_n1": monotone_n1,
        "monotone_counts": monotone_counts,
        "hypotheses": hypotheses,
        "voided_columns": list(VOIDED),
        "compare_columns": list(COMPARE_COLUMNS),
    }
    _write_outputs(payload, rows_out)

    print(f"[e3d] runs N0={len(n0_rows)} N1={len(n1_rows)} "
          f"gate1={gate['passed']} gate2={check['passed']}")
    for name in ("H-N1", "H-N2", "H-N3", "H-N4"):
        print(f"[e3d] {name}: passed={hypotheses[name]['passed']}")
    print(f"[e3d] wrote {OUT_ROOT}")
    return 0 if check["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
