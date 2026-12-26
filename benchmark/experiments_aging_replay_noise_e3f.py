"""E3g：用 E3f 的保真数据重新标定噪声并重放（预注册见 PREREG_v2.md §E3g）。

**不修改** `experiments_aging_replay_noise.py` 与 `experiments_aging_replay.py` 的任何代码，
以保持 E3d-repro 的逐字节可复现性；只复用其函数。

变体：`N0`（零噪声对照，1 次）与 `N1f`（注入 E3f 噪声，K=5 重复），合计 576 次确定性重放。
两个参照系并列：E3 归档与 E3f 本轮实盘。

产物：`docs-4v4/results-v2/aging-replay-noise-e3f/`。
"""

from __future__ import annotations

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
from .experiments_aging_replay_noise import (
    COMPARE_COLUMNS,
    EXTRA_COLUMNS,
    _aging_rate,
    _coerce,
    _fmt,
    _gate_j,
    _identity,
    _stats,
    _verdicts,
)
from .experiments_aging_verdicts import SCENARIOS

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs-4v4" / "results-v2"
OUT_ROOT = RESULTS / "aging-replay-noise-e3f"
TMP_ROOT = ROOT / ".v3_tmp_aging_replay_noise_e3f"
ARRIVAL_CSV = RESULTS / "aging-arrival" / "arrival.csv"
E3F_RUNS = RESULTS / "aging-arrival" / "runs.csv"
E3_RAW = RESULTS / "aging" / "raw_runs.csv"
E3D_RAW = RESULTS / "aging-replay-noise" / "raw_runs.csv"
E3C_RAW = RESULTS / "aging-replay" / "raw_runs.csv"

REPLICATES = 5
BUCKETS = 10
NOISE_PREFIX = "E3g"


def _read(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _to_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _num(row: Dict[str, str], name: str) -> Optional[float]:
    return _to_float(row.get(name))


# ---------------------------------------------------------------- 噪声


def _load_e3f_fidelity() -> List[Dict[str, float]]:
    """E3f 的逐请求保真记录；observe 通道用 §E3f-post2 V-0 验证过的近似式。"""
    records: List[Dict[str, float]] = []
    skipped = 0
    for row in _read(ARRIVAL_CSV):
        planned = _num(row, "planned_service_ms")
        service_error = _num(row, "service_error_ms")
        sched_wait = _num(row, "sched_wait_ms")
        notify_lag = _num(row, "notify_lag_ms")
        wakeup_gap = _num(row, "wakeup_gap_ms")
        if None in (planned, service_error, sched_wait, notify_lag, wakeup_gap):
            skipped += 1
            continue
        records.append({
            "planned": float(planned),
            "service_error": float(service_error),
            "observe_error": float(sched_wait) + float(service_error)
            + float(notify_lag) + float(wakeup_gap),
        })
    if skipped:
        print(f"[e3g] 跳过 {skipped} 行缺字段记录", flush=True)
    return records


def _build_buckets(records: Sequence[Dict[str, float]]) -> Tuple[List[List[Dict[str, float]]],
                                                                 List[float], float, float]:
    ordered = sorted(records, key=lambda item: item["planned"])
    size = len(ordered) // BUCKETS
    if size * BUCKETS != len(ordered):
        raise SystemExit(f"[e3g] 保真行数 {len(ordered)} 不能被 {BUCKETS} 整除")
    buckets = [ordered[index * size:(index + 1) * size] for index in range(BUCKETS)]
    edges = [bucket[-1]["planned"] for bucket in buckets]
    return buckets, edges, ordered[0]["planned"], ordered[-1]["planned"]


def _noise_table(rows: Sequence[Dict[str, Any]], buckets: Sequence[Sequence[Dict[str, float]]],
                 edges: Sequence[float], low: float, high: float,
                 scenario: str, seed: int, rep: int) -> Tuple[List[Tuple[float, float]],
                                                              Dict[str, Any]]:
    rng = random.Random(f"{NOISE_PREFIX}|{scenario}|{seed}|{rep}")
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


def _replay(variant: str, rep: int, scenario: str, seed: int, label: str, policy: str,
            selection_params: Dict[str, Any], rows: Sequence[Dict[str, Any]],
            config: Dict[str, Any], calibration: Dict[str, Any], params: Dict[str, Any],
            noise: Optional[Sequence[Tuple[float, float]]],
            range_counts: Dict[str, int],
            noise_means: Tuple[float, float]) -> Dict[str, Any]:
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


# ---------------------------------------------------------------- 自检


def _selfcheck_n0(n0_rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    archive = [{key: _coerce(value) for key, value in row.items()} for row in _read(E3C_RAW)]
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


# ---------------------------------------------------------------- 交叉核对


def _means_by_label(rows: Sequence[Dict[str, Any]], key: str = "response_mean"
                    ) -> Dict[Tuple[str, str], List[float]]:
    out: Dict[Tuple[str, str], List[float]] = {}
    for row in rows:
        value = _to_float(row.get(key))
        if value is None:
            continue
        out.setdefault((row["scenario"], row["label"]), []).append(value)
    return out


def _dev_table(model: Dict[Tuple[str, str], List[float]],
               reference: Dict[Tuple[str, str], List[float]]) -> Dict[str, Any]:
    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        per_label: List[Dict[str, Any]] = []
        for label, _policy, _params in CONDITIONS:
            model_values = model.get((scenario, label))
            ref_values = reference.get((scenario, label))
            if not model_values or not ref_values:
                continue
            model_mean = fmean(model_values)
            ref_mean = fmean(ref_values)
            ratio = model_mean / ref_mean if ref_mean else None
            per_label.append({
                "label": label,
                "model_mean": round(model_mean, 3),
                "ref_mean": round(ref_mean, 3),
                "ratio": round(ratio, 4) if ratio is not None else None,
                "abs_dev": abs(ratio - 1.0) if ratio is not None else None,
            })
        entries.append({
            "scenario": scenario,
            "cells": len(per_label),
            "per_label": per_label,
            "mean_abs_dev": round(fmean(item["abs_dev"] for item in per_label), 4)
            if per_label else None,
        })
    pooled = [item["abs_dev"] for entry in entries for item in entry["per_label"]]
    return {
        "entries": entries,
        "by_scenario": {entry["scenario"]: entry["mean_abs_dev"] for entry in entries},
        "pooled_mean_abs_dev": round(fmean(pooled), 4) if pooled else None,
        "pooled": round(fmean(pooled), 4) if pooled else None,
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
    hy = payload["hypotheses"]
    cross = payload["crosscheck"]
    aging = payload["aging_rate"]

    lines: List[str] = []
    lines.append("# E3g：用 E3f 保真数据重新标定噪声并重放（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3g（写于运行之前）；"
                 "脚本 `benchmark/experiments_aging_replay_noise_e3f.py`。")
    lines.append("**确定性模型实验，不重跑墙钟实验，不调用真实 API；"
                 "不修改 E3c / E3d / E3f 的任何归档与脚本。**")
    lines.append("")
    lines.append("## 零、自检")
    lines.append("")
    lines.append(f"- 门 (1) 补充诊断 J：population `{gate['population']}`、"
                 f"逐位一致 `{gate['r_columns_match_archive']}`、"
                 f"检查文件晚于 `_simulate` 模块 `{gate['check_newer_than_replay_module']}` "
                 f"→ 通过 = **{'是' if gate['passed'] else '否'}**。")
    lines.append(f"- 门 G-0 `N0` 复现 E3c：`{check['n0_rows']}` 行对归档 R0 主集 "
                 f"`{check['archived_rows']}` 行，比较 `{check['values_compared']}` 个值，"
                 f"不一致 `{check['mismatches']}` 处 → 通过 = **{'是' if check['passed'] else '否'}**。")
    if not (gate["passed"] and check["passed"]):
        lines.append("")
        lines.append("**自检未通过：本实验作废。**")
        (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    lines.append("")
    lines.append("## 一、范围与运行数")
    lines.append("")
    lines.append("- 场景 / 种子 / 条件与 E3c / E3d 主集完全相同："
                 "`v2_continuous_overload` 种子 0–4、`v2_continuous_long_heavy` 种子 0–2、12 个条件。")
    lines.append(f"- `N0` `{payload['runs']['N0']}` 次（零噪声对照）、"
                 f"`N1f` `{payload['runs']['N1f']}` 次（{REPLICATES} 个重复），"
                 f"合计 `{payload['runs']['total']}` 次确定性重放。")
    lines.append(f"- 噪声表 `{payload['noise_tables']}` 张，每张 `{payload['noise_draws_per_table']}` "
                 f"个请求；随机种子 `{NOISE_PREFIX}|{{scenario}}|{{seed}}|{{rep}}`，**不含条件**。")
    lines.append(f"- 条件自助抽样：按 `planned_service_ms` 十分位分 {BUCKETS} 桶，每桶 "
                 f"`{payload['bucket_size']}` 行；同一行同时取两个偏差。")
    lines.append("")
    lines.append("## 二、噪声来源与实际注入")
    lines.append("")
    lines.append("| 量 | 源分布（E3f 17280 行） | 实际注入（全部抽样） |")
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
    lines.append(f"- 计划服务越界：源覆盖 `[{_fmt(source['planned']['min'])}, "
                 f"{_fmt(source['planned']['max'])}]` ms；按 (场景, 种子) 去重后低于下界 "
                 f"`{payload['range_counts']['unique_below']}` 个、高于上界 "
                 f"`{payload['range_counts']['unique_above']}` 个"
                 f"（抽样层面 `{payload['range_counts']['below']}` / "
                 f"`{payload['range_counts']['above']}` 次）；越界按最近边缘桶抽样。")
    by_scenario = payload["range_counts_by_scenario"]
    lines.append("")
    lines.append("| 场景 | 去重后低于下界 | 去重后高于上界 | 抽样层面低于下界 | 抽样层面高于上界 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        unique = by_scenario["unique"].get(scenario, {"below": 0, "above": 0})
        sampled = by_scenario["sampled"].get(scenario, {"below": 0, "above": 0})
        lines.append(f"| {scenario} | {unique['below']} | {unique['above']} | "
                     f"{sampled['below']} | {sampled['above']} |")
    lines.append("")
    lines.append(f"- 截断：服务时长下限触发 `{clamping['service']}` 次"
                 f"（涉及 `{clamping['runs_with_service_clamp']}` 次运行）；"
                 f"估计器输入下限触发 `{clamping['observe']}` 次"
                 f"（涉及 `{clamping['runs_with_observe_clamp']}` 次运行）。")
    lines.append("- `observe_error` 用近似式 `sched_wait + service_error + notify_lag + wakeup_gap`；"
                 "该近似在 E3b-3 上经 §E3f-post2 的 V-0 验证（|差值| p95 0.000 ms、中位 0.000 ms、"
                 "均值 2.253 ms、最大 265 ms），即**系统性低估约 2.25 ms**，本轮无法测量 "
                 "return → release 段。")
    lines.append("")
    lines.append("## 三、两个参照系的交叉核对")
    lines.append("")
    lines.append("| 场景 | 参照系 | N0 平均 \\|比值−1\\| | N1f 平均 \\|比值−1\\| | E3d 的 N1 平均 \\|比值−1\\| |")
    lines.append("| --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        for ref_name, key in (("E3 归档", "archive"), ("E3f 本轮", "e3f")):
            lines.append(
                f"| {scenario} | {ref_name} | "
                f"{_fmt(cross['n0'][key]['by_scenario'][scenario], 4)} | "
                f"{_fmt(cross['n1f'][key]['by_scenario'][scenario], 4)} | "
                f"{_fmt(cross['e3d_n1'][key]['by_scenario'][scenario], 4)} |"
            )
    lines.append("")
    lines.append("合并两场景：")
    lines.append("")
    lines.append("| 参照系 | N0 | N1f | E3d 的 N1 |")
    lines.append("| --- | --- | --- | --- |")
    for ref_name, key in (("E3 归档", "archive"), ("E3f 本轮", "e3f")):
        lines.append(
            f"| {ref_name} | {_fmt(cross['n0'][key]['pooled'], 4)} | "
            f"{_fmt(cross['n1f'][key]['pooled'], 4)} | "
            f"{_fmt(cross['e3d_n1'][key]['pooled'], 4)} |"
        )
    lines.append("")
    lines.append("### 逐条件（本轮实盘参照）")
    lines.append("")
    lines.append("| 场景 | 条件 | N0 均值 | N1f 均值 | 实盘均值 | N0/实盘 | N1f/实盘 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for entry_n0, entry_n1 in zip(cross["n0"]["e3f"]["entries"], cross["n1f"]["e3f"]["entries"]):
        for item_n0, item_n1 in zip(entry_n0["per_label"], entry_n1["per_label"]):
            lines.append(
                f"| {entry_n0['scenario']} | {item_n0['label']} | {_fmt(item_n0['model_mean'], 2)} | "
                f"{_fmt(item_n1['model_mean'], 2)} | {_fmt(item_n0['ref_mean'], 2)} | "
                f"{_fmt(item_n0['ratio'], 4)} | {_fmt(item_n1['ratio'], 4)} |"
            )
    lines.append("")
    lines.append("## 四、判据")
    lines.append("")
    lines.append(
        f"- **H-G1（验证性，本轮参照，overload）**：N1f "
        f"{_fmt(hy['H-G1']['n1f'], 4)} vs N0 {_fmt(hy['H-G1']['n0'], 4)} → "
        f"**{'成立' if hy['H-G1']['passed'] else '不成立'}**。"
    )
    lines.append(
        f"- **H-G2（验证性，本轮参照，long_heavy）**：N1f "
        f"{_fmt(hy['H-G2']['n1f'], 4)} vs N0 {_fmt(hy['H-G2']['n0'], 4)} → "
        f"**{'成立' if hy['H-G2']['passed'] else '不成立'}**。"
    )
    lines.append("- **H-G3（探索性）**：与 E3d 的 N1 的对比见第三节表格，**不作判定**。")
    lines.append("- **H-G4（探索性）**：越界与截断计数见第二节，只记录。")
    lines.append("")
    lines.append("## 五、探索性重算（沿用 E3d 的同一函数）")
    lines.append("")
    lines.append(f"- 恒等性（{len(COMPARE_COLUMNS)} 列口径）：条目 `{hy['identity']['entries']}` 条、"
                 f"比较值 `{hy['identity']['values_compared']}` 个、不一致 "
                 f"`{hy['identity']['mismatches']}` 处。")
    lines.append(f"- `strict_win_over_fifo`：N1f `{hy['strict_wins']['n1f']}` 次 / "
                 f"`{hy['strict_wins']['verdicts']}` 个判定；N0 `{hy['strict_wins']['n0']}` 次。")
    lines.append(f"- `aging_5.0` 触发率：N0 `{_fmt(aging['N0']['rate'], 6)}`、"
                 f"N1f `{_fmt(aging['N1f']['rate'], 6)}`。")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.experiments_aging_replay_noise_e3f "
                 "2>&1 | tee docs-4v4/results-v2/aging_replay_noise_e3f_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- `N1f` 的结果**不替换** E3c / E3d 的任何结论，只用于界定其适用范围。")
    lines.append("- 噪声只覆盖服务时间与估计器输入；入队侧三条通道仍未注入。")
    lines.append("- E3f 与 E3b-3 一样是**单次会话**的测量；本实验把标定与参照换成同一会话，"
                 "并不等于换成了「正确的」标定，只等于换成了与参照同会话的标定。")
    lines.append(f"- {REPLICATES} 个重复只刻画噪声实现的抽样变异，不是实盘的运行间变异。")
    (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    gate = _gate_j()
    print(f"[e3g] 门 (1) 补充诊断 J：passed={gate['passed']}", flush=True)
    if not gate["passed"]:
        raise SystemExit("[e3g] 自检门 (1) 未通过：请先重跑 "
                         "`python -m benchmark.diagnostics_e3c_overtake_fidelity`")

    params = _variant_parameters()["R0"]
    records = _load_e3f_fidelity()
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
                        "N1f", rep, scenario, seed, label, policy, selection_params,
                        scenario_rows, config, calibration, params, table, counts, means,
                    ))
            print(f"[e3g] {scenario} seed{seed} 完成，累计 {len(rows_out)} 次重放", flush=True)

    shutil.rmtree(TMP_ROOT, ignore_errors=True)
    range_counts["unique_below"] = sum(item["below"] for item in unique_range.values())
    range_counts["unique_above"] = sum(item["above"] for item in unique_range.values())

    unique_by_scenario: Dict[str, Dict[str, int]] = {}
    for (scenario, _seed), counts in unique_range.items():
        slot = unique_by_scenario.setdefault(scenario, {"below": 0, "above": 0})
        slot["below"] += counts["below"]
        slot["above"] += counts["above"]
    sampled_by_scenario: Dict[str, Dict[str, int]] = {}
    for info in table_infos:
        slot = sampled_by_scenario.setdefault(info["scenario"], {"below": 0, "above": 0})
        slot["below"] += info["below_range"]
        slot["above"] += info["above_range"]

    n0_rows = [row for row in rows_out if row["variant"] == "N0"]
    n1_rows = [row for row in rows_out if row["variant"] == "N1f"]
    check = _selfcheck_n0(n0_rows)
    print(f"[e3g] 门 G-0 N0 复现 E3c：passed={check['passed']} "
          f"compared={check['values_compared']} mismatches={check['mismatches']}", flush=True)

    archive_means = _means_by_label(_read(E3_RAW))
    e3f_means = _means_by_label(_read(E3F_RUNS))
    e3d_n1_rows = [row for row in _read(E3D_RAW) if row["variant"] == "N1"]
    e3d_n1_means = _means_by_label(e3d_n1_rows)

    n0_means = _means_by_label(n0_rows)
    n1_means = _means_by_label(n1_rows)

    crosscheck = {
        "n0": {
            "archive": _dev_table(n0_means, archive_means),
            "e3f": _dev_table(n0_means, e3f_means),
        },
        "n1f": {
            "archive": _dev_table(n1_means, archive_means),
            "e3f": _dev_table(n1_means, e3f_means),
        },
        "e3d_n1": {
            "archive": _dev_table(e3d_n1_means, archive_means),
            "e3f": _dev_table(e3d_n1_means, e3f_means),
        },
    }

    identity = _identity(n1_rows, COMPARE_COLUMNS)
    n1_verdicts = _verdicts(n1_rows)
    n0_verdicts = _verdicts(n0_rows)
    strict_n1 = [item for item in n1_verdicts if item["verdict"] == "strict_win_over_fifo"]
    strict_n0 = [item for item in n0_verdicts if item["verdict"] == "strict_win_over_fifo"]

    aging = {
        "N0": _aging_rate([row for row in n0_rows if row["label"] == "aging_5.0"]),
        "N1f": _aging_rate([row for row in n1_rows if row["label"] == "aging_5.0"]),
    }

    clamping = {
        "service": sum(int(row["clamp_service"]) for row in n1_rows),
        "observe": sum(int(row["clamp_observe"]) for row in n1_rows),
        "runs_with_service_clamp": sum(1 for row in n1_rows if int(row["clamp_service"])),
        "runs_with_observe_clamp": sum(1 for row in n1_rows if int(row["clamp_observe"])),
        "n0_service": sum(int(row["clamp_service"]) for row in n0_rows),
        "n0_observe": sum(int(row["clamp_observe"]) for row in n0_rows),
    }

    overload = "v2_continuous_overload"
    long_heavy = "v2_continuous_long_heavy"
    h_g1 = {
        "type": "验证性",
        "n0": crosscheck["n0"]["e3f"]["by_scenario"][overload],
        "n1f": crosscheck["n1f"]["e3f"]["by_scenario"][overload],
    }
    h_g1["passed"] = bool(h_g1["n1f"] is not None and h_g1["n0"] is not None
                          and h_g1["n1f"] < h_g1["n0"])
    h_g2 = {
        "type": "验证性",
        "n0": crosscheck["n0"]["e3f"]["by_scenario"][long_heavy],
        "n1f": crosscheck["n1f"]["e3f"]["by_scenario"][long_heavy],
    }
    h_g2["passed"] = bool(h_g2["n1f"] is not None and h_g2["n0"] is not None
                          and h_g2["n1f"] < h_g2["n0"])

    payload = {
        "gate_j": gate,
        "selfcheck_n0": check,
        "runs": {"N0": len(n0_rows), "N1f": len(n1_rows), "total": len(rows_out)},
        "replicates": REPLICATES,
        "buckets": BUCKETS,
        "bucket_size": len(buckets[0]),
        "noise_tables": len(table_infos),
        "noise_draws_per_table": draws_per_table,
        "noise_draws_total": len(injected_service),
        "range_counts": range_counts,
        "range_counts_by_scenario": {
            "unique": unique_by_scenario,
            "sampled": sampled_by_scenario,
        },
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
        "crosscheck": crosscheck,
        "hypotheses": {
            "H-G1": h_g1,
            "H-G2": h_g2,
            "H-G3": {"type": "探索性", "note": "与 E3d 的 N1 对比，不作判定"},
            "H-G4": {"type": "探索性", "note": "越界与截断计数，只记录"},
            "identity": {
                "entries": len(identity),
                "values_compared": sum(item["values_compared"] for item in identity),
                "mismatches": sum(item["mismatches"] for item in identity),
            },
            "strict_wins": {
                "verdicts": len(n1_verdicts),
                "n1f": len(strict_n1),
                "n0": len(strict_n0),
            },
        },
    }
    _write_outputs(payload, rows_out)

    print(f"[e3g] runs N0={len(n0_rows)} N1f={len(n1_rows)} gate1={gate['passed']} "
          f"gate0={check['passed']}")
    print(f"[e3g] H-G1 overload: N1f={h_g1['n1f']} N0={h_g1['n0']} passed={h_g1['passed']}")
    print(f"[e3g] H-G2 long_heavy: N1f={h_g2['n1f']} N0={h_g2['n0']} passed={h_g2['passed']}")
    print(f"[e3g] identity mismatches={payload['hypotheses']['identity']['mismatches']}")
    print(f"[e3g] strict_win N1f={len(strict_n1)} N0={len(strict_n0)}")
    print(f"[e3g] wrote {OUT_ROOT}")
    return 0 if check["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
