"""E3m：E3l 敏感性结果的门槛稳健性与留一运行检验（预注册见 PREREG_v2.md §E3m）。

**只读事后分析，不发起任何运行，不修改任何既有归档。**
数据源：S3 = `aging-arrival-3/runs.csv` 的 `v2_continuous_long_heavy` 全部 120 次运行。
配对变换与分半口径复用 `benchmark/diagnostics_e3l_arrival_fidelity.py` 的实现，
保证与 §E3j / §E3l 逐字同口径。
产物写到 `docs-4v4/results-v2/aging-arrival-fidelity-thresholds/`。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Callable, Dict, List, Optional, Sequence

from .diagnostics_e3l_arrival_fidelity import (
    SESSIONS, SCENARIO_LONG_HEAVY, _fmt, _paired_summary, _read_runs,
)

OUT_ROOT = Path("docs-4v4/results-v2/aging-arrival-fidelity-thresholds")

MAX_GRID = (1000.0, 500.0, 200.0, 100.0, 50.0, 20.0, 10.0)
DRIFT_GRID = (100.0, 50.0, 20.0, 10.0, 5.0, 2.0, 1.0)
MEDIAN_GRID = (50.0, 20.0, 10.0, 5.0, 2.0, 1.0)
H_M1_GRID = (500.0, 200.0, 100.0, 50.0, 20.0, 10.0)
THRESH_SPEARMAN = 0.9
THRESH_DELTA = 0.1
THRESH_SHARE = 0.05
V1_MEDIAN = 5.0
V2_DRIFT = 5.0
V3_MAX = 50.0


def _dist(values: Sequence[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {"n": 0, "min": None, "median": None, "p90": None, "max": None}
    ordered = sorted(values)
    pos = 0.9 * (len(ordered) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    p90 = ordered[lo] * (1.0 - (pos - lo)) + ordered[hi] * (pos - lo)
    return {"n": len(ordered), "min": round(ordered[0], 6), "median": round(median(ordered), 6),
            "p90": round(p90, 6), "max": round(ordered[-1], 6)}


def _grid(runs: Sequence[Dict[str, Any]], rule: Callable[[Dict[str, Any], float], bool],
          grid: Sequence[float]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for threshold in grid:
        kept = [record for record in runs if not rule(record, threshold)]
        info = _paired_summary(kept)
        rows.append({"threshold": threshold, "n_dropped": len(runs) - len(kept), **info})
    return rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    runs: List[Dict[str, Any]] = []
    for session, path in SESSIONS:
        if session != "S3":
            continue
        runs.extend(record for record in _read_runs(path, session)
                    if record["scenario"] == SCENARIO_LONG_HEAVY)

    original = _paired_summary(runs)

    quantity_1 = {
        "abs_arrival_dev_median_ms": _dist([abs(r["arrival_dev_median_ms"]) for r in runs
                                             if r["arrival_dev_median_ms"] is not None]),
        "arrival_dev_p95_ms": _dist([r["arrival_dev_p95_ms"] for r in runs
                                     if r["arrival_dev_p95_ms"] is not None]),
        "arrival_dev_max_ms": _dist([r["arrival_dev_max_ms"] for r in runs
                                     if r["arrival_dev_max_ms"] is not None]),
        "abs_drift_ms_per_100": _dist([abs(r["drift_ms_per_100"]) for r in runs
                                       if r["drift_ms_per_100"] is not None]),
    }

    quantity_2 = {
        "max_family": _grid(runs, lambda r, t: r["arrival_dev_max_ms"] is not None
                            and r["arrival_dev_max_ms"] > t, MAX_GRID),
        "drift_family": _grid(runs, lambda r, t: r["drift_ms_per_100"] is not None
                              and abs(r["drift_ms_per_100"]) > t, DRIFT_GRID),
        "median_family": _grid(runs, lambda r, t: r["arrival_dev_median_ms"] is not None
                               and abs(r["arrival_dev_median_ms"]) > t, MEDIAN_GRID),
    }

    # 量 3：留一运行
    loo: List[Dict[str, Any]] = []
    for index, record in enumerate(runs):
        kept = [other for position, other in enumerate(runs) if position != index]
        info = _paired_summary(kept)
        rho = info["split_half_spearman"]
        delta = (None if rho is None or original["split_half_spearman"] is None
                 else round(abs(rho - original["split_half_spearman"]), 6))
        loo.append({"label": record["label"], "seed": record["seed"],
                    "arrival_dev_max_ms": record["arrival_dev_max_ms"],
                    "drift_ms_per_100": record["drift_ms_per_100"],
                    "split_half_spearman": rho,
                    "share_indistinguishable": info["share_indistinguishable"],
                    "delta_spearman": delta})
    deltas = [row["delta_spearman"] for row in loo if row["delta_spearman"] is not None]
    rhos = [row["split_half_spearman"] for row in loo if row["split_half_spearman"] is not None]
    n_ge = sum(1 for value in rhos if value >= THRESH_SPEARMAN)
    share_ge = n_ge / len(rhos) if rhos else None
    top5 = sorted((row for row in loo if row["delta_spearman"] is not None),
                  key=lambda row: -row["delta_spearman"])[:5]
    max_delta = max(deltas) if deltas else None

    # 量 4：被剔除运行（E3l 的 V1/V2/V3 规则）在其种子内的相对位置
    dropped = [record for record in runs
               if (record["arrival_dev_median_ms"] is not None
                   and abs(record["arrival_dev_median_ms"]) > V1_MEDIAN)
               or (record["drift_ms_per_100"] is not None
                   and abs(record["drift_ms_per_100"]) > V2_DRIFT)
               or (record["arrival_dev_max_ms"] is not None
                   and record["arrival_dev_max_ms"] > V3_MAX)]
    dropped_keys = {(record["label"], record["seed"]) for record in dropped}
    quantity_4: List[Dict[str, Any]] = []
    for record in dropped:
        seed = record["seed"]
        others = [other["response_mean"] for other in runs
                  if other["seed"] == seed and (other["label"], other["seed"]) not in dropped_keys
                  and other["response_mean"] is not None]
        kept_all = [other["response_mean"] for other in runs
                    if other["seed"] == seed and other["response_mean"] is not None
                    and (other["label"], other["seed"]) not in dropped_keys]
        base = fmean(kept_all) if kept_all else None
        ratio = None if base is None or not base else record["response_mean"] / base
        quantity_4.append({
            "label": record["label"], "seed": seed,
            "response_mean": record["response_mean"],
            "seed_mean_excluding_dropped": None if base is None else round(base, 6),
            "ratio_to_seed_mean": None if ratio is None else round(ratio, 6),
            "n_other_conditions": len(others),
            "note": "配对比值相对该种子其余条件均值的比；>1 表示该次运行的响应高于同种子其余条件。",
        })

    h_m1_values = [row["split_half_spearman"] for row in quantity_2["max_family"]
                   if row["threshold"] in H_M1_GRID and row["split_half_spearman"] is not None]
    h_m1 = bool(h_m1_values and min(h_m1_values) >= THRESH_SPEARMAN)
    h_m2 = bool(max_delta is not None and max_delta <= THRESH_DELTA)
    h_m3 = bool(share_ge is not None and share_ge <= THRESH_SHARE)

    payload = {
        "scope": SCENARIO_LONG_HEAVY,
        "n_runs": len(runs),
        "original": original,
        "quantity_1_fidelity_distribution": quantity_1,
        "quantity_2_threshold_grid": quantity_2,
        "quantity_3_leave_one_out": {
            "n": len(loo),
            "delta_spearman_distribution": _dist(deltas),
            "n_rho_ge_threshold": n_ge,
            "share_rho_ge_threshold": None if share_ge is None else round(share_ge, 6),
            "top5_by_delta": top5,
            "cells": loo,
        },
        "quantity_4_dropped_runs_exploratory": quantity_4,
        "hypotheses": {
            "H-M1": {"type": "验证性", "grid": list(H_M1_GRID), "threshold": THRESH_SPEARMAN,
                     "min_spearman": round(min(h_m1_values), 6) if h_m1_values else None,
                     "passed": h_m1},
            "H-M2": {"type": "验证性", "threshold_delta": THRESH_DELTA,
                     "max_delta_spearman": max_delta, "passed": h_m2},
            "H-M3": {"type": "验证性", "threshold_share": THRESH_SHARE,
                     "share_rho_ge_threshold": None if share_ge is None else round(share_ge, 6),
                     "passed": h_m3},
            "H-M4": {"type": "探索性", "note": "量 4；只记录，不判定"},
        },
        "unchanged": "不改判 §E3i 的 H-I1、§E3j 的 H-J1、§E3l 的 H-L2；"
                     "不删除任何归档运行；不改判 §E3h-post2 的 H-R1 / H-R2。",
    }
    (out_root / "arrival_fidelity_thresholds.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3m：E3l 敏感性结果的门槛稳健性与留一运行检验（预注册、只读）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3m（写于本节任何计算之前；"
                 "**披露**：本节动机来自 §E3l 的 H-L2 不成立，不是盲设计）；"
                 "脚本 `benchmark/diagnostics_e3m_arrival_fidelity_thresholds.py`。")
    lines.append("**只读事后分析，不发起任何运行，不修改任何既有归档；不删除任何归档运行。**")
    lines.append("**不改判 §E3i 的 H-I1、§E3j 的 H-J1、§E3l 的 H-L2，也不改判 §E3h-post2 的 H-R1 / H-R2。**")
    lines.append("")
    lines.append("## 〇、口径")
    lines.append("")
    lines.append(f"- 数据：S3 的 `v2_continuous_long_heavy` 全部 **{len(runs)}** 次运行。")
    lines.append(f"- 原口径（全部运行）：配对分半 Spearman = **{_fmt(original['split_half_spearman'])}**，"
                 f"配对 se 口径不可分辨对 {original['n_indistinguishable']}/{original['n_pairs']} = "
                 f"{_fmt(original['share_indistinguishable'])}。")
    lines.append("- 剔除后的重算一律沿用 §E3j / §E3l 的配对变换（`m_s` 取该种子剩余条件的均值）与奇偶分半。")
    lines.append("")
    lines.append("## 一、量 1：保真量分布（120 次运行）")
    lines.append("")
    lines.append("| 量 | n | min | median | p90 | max |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for name, info in quantity_1.items():
        lines.append(f"| {name} | {info['n']} | {_fmt(info['min'], 3)} | {_fmt(info['median'], 3)} | "
                     f"{_fmt(info['p90'], 3)} | {_fmt(info['max'], 3)} |")
    lines.append("")
    lines.append("## 二、量 2：门槛敏感性曲线（三个族，全部格点）")
    lines.append("")
    for title, key, unit in (("max 族（`arrival_dev_max_ms > T`）", "max_family", "ms"),
                             ("drift 族（`|drift_ms_per_100| > T`）", "drift_family", "ms/100"),
                             ("median 族（`|arrival_dev_median_ms| > T`）", "median_family", "ms")):
        lines.append(f"### {title}")
        lines.append("")
        lines.append(f"| T ({unit}) | 剔除运行数 | 分半 Spearman | 不可分辨对 | 占比 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for row in quantity_2[key]:
            lines.append(f"| {_fmt(row['threshold'], 1)} | {row['n_dropped']} | "
                         f"{_fmt(row['split_half_spearman'])} | "
                         f"{row['n_indistinguishable']}/{row['n_pairs']} | "
                         f"{_fmt(row['share_indistinguishable'])} |")
        lines.append("")
    lines.append("## 三、量 3：留一运行（120 次）")
    lines.append("")
    delta_dist = payload["quantity_3_leave_one_out"]["delta_spearman_distribution"]
    lines.append(f"- `|Δρ|` 分布：min {_fmt(delta_dist['min'])}、中位 {_fmt(delta_dist['median'])}、"
                 f"p90 {_fmt(delta_dist['p90'])}、max {_fmt(delta_dist['max'])}。")
    lines.append(f"- `ρ ≥ {THRESH_SPEARMAN}` 的次数：**{n_ge}/{len(rhos)}**"
                 f"（占比 {_fmt(share_ge)}）。")
    lines.append("")
    lines.append("`|Δρ|` 最大的前 5 个运行：")
    lines.append("")
    lines.append("| 条件 | seed | arrival_dev_max_ms | drift_ms_per_100 | 剔除后 ρ | Δρ | 剔除后不可分辨占比 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in top5:
        lines.append(f"| {row['label']} | {row['seed']} | {_fmt(row['arrival_dev_max_ms'], 3)} | "
                     f"{_fmt(row['drift_ms_per_100'])} | {_fmt(row['split_half_spearman'])} | "
                     f"{_fmt(row['delta_spearman'])} | {_fmt(row['share_indistinguishable'])} |")
    lines.append("")
    lines.append("## 四、判据")
    lines.append("")
    lines.append(f"- **H-M1（验证性）**：max 族 `T ∈ {list(H_M1_GRID)}` 六个格点上剔除后 ρ 的最小值 ≥ "
                 f"{THRESH_SPEARMAN} → "
                 f"**{'成立（结论对尾部门槛不敏感）' if h_m1 else '不成立（结论依赖门槛）'}**；"
                 f"最小值 {_fmt(min(h_m1_values) if h_m1_values else None)}。")
    lines.append(f"- **H-M2（验证性）**：留一 `|Δρ|` 最大值 ≤ {THRESH_DELTA} → "
                 f"**{'成立（原口径不依赖单个运行）' if h_m2 else '不成立（存在单个运行驱动结论）'}**；"
                 f"最大值 {_fmt(max_delta)}。")
    lines.append(f"- **H-M3（验证性）**：留一 `ρ ≥ {THRESH_SPEARMAN}` 占比 ≤ {THRESH_SHARE} → "
                 f"**{'成立（单次剔除不足以翻转结论）' if h_m3 else '不成立（原口径结论对单个运行高度敏感）'}**；"
                 f"占比 {_fmt(share_ge)}。")
    lines.append("- **H-M4（探索性）**：量 4；只记录，不判定。")
    lines.append("")
    lines.append("## 五、量 4：被剔除运行在其种子内的相对位置（探索性）")
    lines.append("")
    if not quantity_4:
        lines.append("无。")
    else:
        lines.append("| 条件 | seed | response_mean ms | 该种子其余条件均值 ms | 比值 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for row in quantity_4:
            lines.append(f"| {row['label']} | {row['seed']} | {_fmt(row['response_mean'], 3)} | "
                         f"{_fmt(row['seed_mean_excluding_dropped'], 3)} | "
                         f"{_fmt(row['ratio_to_seed_mean'])} |")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3m_arrival_fidelity_thresholds 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3m_arrival_fidelity_thresholds_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- 门槛网格是本节写定的粗筛网格，不是物理量；不得只引用其中某一格。")
    lines.append("- 留一运行只能检验「单个运行」的影响，不能检验运行之间的联合影响。")
    lines.append("- 本节不解释到达扰动的成因，也不删除任何归档运行。")
    lines.append("")
    (out_root / "arrival_fidelity_thresholds.md").write_text("\n".join(lines) + "\n",
                                                             encoding="utf-8")

    print(f"[e3m] original rho={original['split_half_spearman']} "
          f"share={original['share_indistinguishable']}")
    print(f"[e3m] H-M1 min rho over grid={min(h_m1_values) if h_m1_values else None} -> {h_m1}")
    print(f"[e3m] H-M2 max |delta|={max_delta} -> {h_m2}")
    print(f"[e3m] H-M3 share rho>=0.9 = {share_ge} ({n_ge}/{len(rhos)}) -> {h_m3}")
    print(f"[e3m] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
