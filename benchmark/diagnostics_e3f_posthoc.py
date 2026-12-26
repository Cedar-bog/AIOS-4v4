"""E3f-post：事后探索性诊断（只读，不重跑任何实验、不修改任何归档）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E3f-post；判据在该节写死，本脚本只做计算与报告。

- P1：E3 归档执行顺序（`aging/raw_runs.csv` 文件顺序，场景内编号）与本轮 `rel_dev_vs_e3` 的关系；
- P2：槽位利用率 `util = (Σ planned_service_ms / 1000 / max_concurrency) / makespan`，本轮用 `span_ms`、
      归档用 `total_completion_ms`；
- P3：把 E3d 的 N0 / N1 条件均值分别对「E3 归档实盘均值」与「本轮实盘均值」重算 |比值−1|。

产物：`docs-4v4/results-v2/aging-arrival-posthoc/{cells.csv,posthoc.json,posthoc.md}`。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .scenario import generate, load_config

NEW_ROOT = Path("docs-4v4/results-v2/aging-arrival")
ARCHIVE_ROOT = Path("docs-4v4/results-v2/aging")
NOISE_ROOT = Path("docs-4v4/results-v2/aging-replay-noise")
OUT_ROOT = Path("docs-4v4/results-v2/aging-arrival-posthoc")
CONFIG_DIR = Path("benchmark/configs")

SCENARIOS = ("v2_continuous_overload", "v2_continuous_long_heavy")
VARIANTS = ("N0", "N1")
H_P1_RHO = 0.30
H_P2_UTIL_GAP = 0.05


def _read(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _ranks(values: Sequence[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position
        while end + 1 < len(order) and values[order[end + 1]] == values[order[position]]:
            end += 1
        average = (position + end) / 2.0 + 1.0
        for index in range(position, end + 1):
            ranks[order[index]] = average
        position = end + 1
    return ranks


def _spearman(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    if len(xs) < 3:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mean_x, mean_y = fmean(rx), fmean(ry)
    numerator = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry))
    denominator = (
        sum((a - mean_x) ** 2 for a in rx) * sum((b - mean_y) ** 2 for b in ry)
    ) ** 0.5
    return round(numerator / denominator, 4) if denominator > 0 else None


def _describe(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return {"n": 0, "mean": None, "median": None, "min": None, "max": None}
    return {
        "n": len(clean),
        "mean": round(fmean(clean), 4),
        "median": round(median(clean), 4),
        "min": round(min(clean), 4),
        "max": round(max(clean), 4),
    }


def _fmt(value: Optional[float], digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def main() -> int:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    new_rows = _read(NEW_ROOT / "runs.csv")
    archive_rows = _read(ARCHIVE_ROOT / "raw_runs.csv")
    noise_rows = _read(NOISE_ROOT / "raw_runs.csv")
    request_rows = _read(NEW_ROOT / "arrival.csv")

    archive_by_key = {row["key"]: row for row in archive_rows}
    order_by_key: Dict[str, int] = {}
    per_scenario_counter: Dict[str, int] = {}
    for row in archive_rows:
        scenario = row["scenario"]
        order_by_key[row["key"]] = per_scenario_counter.get(scenario, 0)
        per_scenario_counter[scenario] = order_by_key[row["key"]] + 1

    planned_by_scenario_seed: Dict[Tuple[str, int], float] = {}
    concurrency_by_scenario: Dict[str, int] = {}
    for scenario in SCENARIOS:
        base = load_config(str(CONFIG_DIR / f"{scenario}.yaml"))
        concurrency_by_scenario[scenario] = int(base.get("max_concurrency", 4))
        seeds = sorted({int(row["seed"]) for row in archive_rows if row["scenario"] == scenario})
        for seed in seeds:
            config = dict(base)
            config["seed"] = seed
            planned_by_scenario_seed[(scenario, seed)] = sum(
                float(row["service_ms"]) for row in generate(config)
            )

    observed_planned: Dict[Tuple[str, int, str], float] = {}
    for row in request_rows:
        key = (row["scenario"], int(row["seed"]), row["label"])
        observed_planned[key] = observed_planned.get(key, 0.0) + float(row["planned_service_ms"])

    cells: List[Dict[str, Any]] = []
    for row in new_rows:
        scenario = row["scenario"]
        seed = int(row["seed"])
        label = row["label"]
        key = row["run_key"]
        archived = archive_by_key.get(key)
        if archived is None:
            raise SystemExit(f"[posthoc] 归档缺少 {key}")
        planned_ms = planned_by_scenario_seed[(scenario, seed)]
        observed_ms = observed_planned.get((scenario, seed, label))
        concurrency = concurrency_by_scenario[scenario]
        ideal_s = planned_ms / 1000.0 / concurrency

        span_ms = float(row["span_ms"]) if row["span_ms"] else None
        archived_span_ms = (
            float(archived["total_completion_ms"]) if archived.get("total_completion_ms") else None
        )
        util_new = ideal_s / (span_ms / 1000.0) if span_ms else None
        util_archive = ideal_s / (archived_span_ms / 1000.0) if archived_span_ms else None

        response_new = float(row["response_mean"])
        response_archive = float(archived["response_mean"])
        cells.append({
            "key": key,
            "scenario": scenario,
            "seed": seed,
            "label": label,
            "archive_order": order_by_key[key],
            "planned_service_ms": round(planned_ms, 4),
            "planned_service_ms_observed": None if observed_ms is None else round(observed_ms, 4),
            "planned_service_ms_match": (
                None if observed_ms is None else abs(observed_ms - planned_ms) < 1e-6
            ),
            "max_concurrency": concurrency,
            "ideal_busy_s": round(ideal_s, 4),
            "response_mean_new": round(response_new, 4),
            "response_mean_archive": round(response_archive, 4),
            "rel_dev_vs_e3": float(row["rel_dev_vs_e3"]) if row["rel_dev_vs_e3"] else None,
            "signed_dev_vs_e3": round((response_new - response_archive) / response_archive, 6),
            "span_ms_new": span_ms,
            "total_completion_ms_archive": archived_span_ms,
            "span_ratio_new_over_archive": (
                None if not span_ms or not archived_span_ms
                else round(span_ms / archived_span_ms, 6)
            ),
            "util_new": None if util_new is None else round(util_new, 6),
            "util_archive": None if util_archive is None else round(util_archive, 6),
            "util_diff": (
                None if util_new is None or util_archive is None else round(util_new - util_archive, 6)
            ),
            "idle_ratio": float(row["idle_ratio"]) if row["idle_ratio"] else None,
        })

    # P1：执行顺序 vs 相对偏差
    p1: Dict[str, Any] = {}
    for scenario in SCENARIOS:
        subset = [cell for cell in cells if cell["scenario"] == scenario]
        xs = [float(cell["archive_order"]) for cell in subset]
        ys = [float(cell["rel_dev_vs_e3"]) for cell in subset if cell["rel_dev_vs_e3"] is not None]
        signed = [float(cell["signed_dev_vs_e3"]) for cell in subset]
        p1[scenario] = {
            "n": len(subset),
            "spearman_order_vs_abs_rel_dev": _spearman(xs, ys),
            "spearman_order_vs_signed_dev": _spearman(xs, signed),
            "by_seed": {
                str(seed): {
                    "n": len([cell for cell in subset if cell["seed"] == seed]),
                    "abs_rel_dev": _describe(
                        [cell["rel_dev_vs_e3"] for cell in subset if cell["seed"] == seed]
                    ),
                    "signed_dev": _describe(
                        [cell["signed_dev_vs_e3"] for cell in subset if cell["seed"] == seed]
                    ),
                }
                for seed in sorted({cell["seed"] for cell in subset})
            },
        }

    rho_values = [
        p1[scenario]["spearman_order_vs_abs_rel_dev"]
        for scenario in SCENARIOS
        if p1[scenario]["spearman_order_vs_abs_rel_dev"] is not None
    ]
    h_p1 = bool(rho_values) and max(abs(value) for value in rho_values) >= H_P1_RHO

    # P2：槽位利用率
    p2: Dict[str, Any] = {}
    for scenario in SCENARIOS:
        subset = [cell for cell in cells if cell["scenario"] == scenario]
        util_new = [cell["util_new"] for cell in subset]
        util_archive = [cell["util_archive"] for cell in subset]
        diffs = [cell["util_diff"] for cell in subset]
        p2[scenario] = {
            "max_concurrency": concurrency_by_scenario[scenario],
            "util_new": _describe(util_new),
            "util_archive": _describe(util_archive),
            "util_diff_new_minus_archive": _describe(diffs),
            "span_ratio_new_over_archive": _describe(
                [cell["span_ratio_new_over_archive"] for cell in subset]
            ),
            "cells_new_higher": sum(1 for value in diffs if value is not None and value > 0),
            "cells": len(subset),
        }
    overload_gap = (
        (p2["v2_continuous_overload"]["util_new"]["median"] or 0.0)
        - (p2["v2_continuous_overload"]["util_archive"]["median"] or 0.0)
    )
    h_p2 = overload_gap >= H_P2_UTIL_GAP

    # P3：重锚
    model: Dict[Tuple[str, str, str], List[float]] = {}
    for row in noise_rows:
        if row["variant"] not in VARIANTS:
            continue
        key = (row["scenario"], row["variant"], row["label"])
        model.setdefault(key, []).append(float(row["response_mean"]))

    real_archive: Dict[Tuple[str, str], List[float]] = {}
    real_new: Dict[Tuple[str, str], List[float]] = {}
    for cell in cells:
        real_archive.setdefault((cell["scenario"], cell["label"]), []).append(
            cell["response_mean_archive"]
        )
        real_new.setdefault((cell["scenario"], cell["label"]), []).append(cell["response_mean_new"])

    labels = sorted({cell["label"] for cell in cells})
    p3: Dict[str, Any] = {}
    for scenario in SCENARIOS:
        per_label: List[Dict[str, Any]] = []
        for label in labels:
            entry: Dict[str, Any] = {"label": label}
            for variant in VARIANTS:
                values = model.get((scenario, variant, label), [])
                model_mean = fmean(values) if values else None
                archive_mean = fmean(real_archive.get((scenario, label), []))
                new_mean = fmean(real_new.get((scenario, label), []))
                entry[f"{variant}_model_mean"] = None if model_mean is None else round(model_mean, 4)
                entry["real_archive_mean"] = round(archive_mean, 4)
                entry["real_new_mean"] = round(new_mean, 4)
                entry[f"{variant}_ratio_archive"] = (
                    None if model_mean is None else round(model_mean / archive_mean, 4)
                )
                entry[f"{variant}_ratio_new"] = (
                    None if model_mean is None else round(model_mean / new_mean, 4)
                )
            per_label.append(entry)
        summary: Dict[str, Any] = {"labels": per_label}
        for variant in VARIANTS:
            archive_dev = [
                abs(entry[f"{variant}_ratio_archive"] - 1.0)
                for entry in per_label
                if entry[f"{variant}_ratio_archive"] is not None
            ]
            new_dev = [
                abs(entry[f"{variant}_ratio_new"] - 1.0)
                for entry in per_label
                if entry[f"{variant}_ratio_new"] is not None
            ]
            summary[variant] = {
                "mean_abs_dev_archive": round(fmean(archive_dev), 4) if archive_dev else None,
                "mean_abs_dev_new": round(fmean(new_dev), 4) if new_dev else None,
                "improved": (
                    bool(new_dev and archive_dev and fmean(new_dev) < fmean(archive_dev))
                ),
                "ratio_archive_range": [
                    round(min(entry[f"{variant}_ratio_archive"] for entry in per_label
                              if entry[f"{variant}_ratio_archive"] is not None), 4),
                    round(max(entry[f"{variant}_ratio_archive"] for entry in per_label
                              if entry[f"{variant}_ratio_archive"] is not None), 4),
                ],
                "ratio_new_range": [
                    round(min(entry[f"{variant}_ratio_new"] for entry in per_label
                              if entry[f"{variant}_ratio_new"] is not None), 4),
                    round(max(entry[f"{variant}_ratio_new"] for entry in per_label
                              if entry[f"{variant}_ratio_new"] is not None), 4),
                ],
            }
        p3[scenario] = summary

    h_p3 = bool(
        p3["v2_continuous_overload"]["N0"]["improved"]
        and p3["v2_continuous_overload"]["N1"]["improved"]
    )

    pooled_archive_n1 = [
        abs(entry["N1_ratio_archive"] - 1.0)
        for scenario in SCENARIOS
        for entry in p3[scenario]["labels"]
        if entry["N1_ratio_archive"] is not None
    ]
    pooled_new_n1 = [
        abs(entry["N1_ratio_new"] - 1.0)
        for scenario in SCENARIOS
        for entry in p3[scenario]["labels"]
        if entry["N1_ratio_new"] is not None
    ]

    payload = {
        "inputs": {
            "new": str(NEW_ROOT / "runs.csv"),
            "archive": str(ARCHIVE_ROOT / "raw_runs.csv"),
            "noise": str(NOISE_ROOT / "raw_runs.csv"),
            "cells": len(cells),
            "planned_service_match_all": all(
                cell["planned_service_ms_match"] for cell in cells
                if cell["planned_service_ms_match"] is not None
            ),
        },
        "P1": {"by_scenario": p1, "threshold_rho": H_P1_RHO, "H_P1_supported": h_p1},
        "P2": {
            "by_scenario": p2,
            "threshold_util_gap": H_P2_UTIL_GAP,
            "overload_median_gap": round(overload_gap, 6),
            "H_P2_supported": h_p2,
            "definition_note": (
                "本轮 makespan 用 span_ms（事件时间线首尾），归档用 total_completion_ms"
                "（min arrive → max return）；两者定义不同，本轮分母通常略大，"
                "因此本轮利用率被轻微低估，对 H-P2 是保守方向。"
                "利用率本身低于 1 不等于槽位空转：到达窗口尾段没有待派发工作时槽位也会空，"
                "该尾段效应在同一 (场景, 种子, 条件) 单元内对两次运行完全相同，"
                "因此只解读逐单元的差值，不解读利用率的绝对水平。"
            ),
        },
        "P3": {
            "by_scenario": p3,
            "pooled_N1_mean_abs_dev_archive": round(fmean(pooled_archive_n1), 4),
            "pooled_N1_mean_abs_dev_new": round(fmean(pooled_new_n1), 4),
            "H_P3_supported": h_p3,
        },
        "cells": cells,
    }
    (OUT_ROOT / "posthoc.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    fieldnames = list(cells[0].keys())
    with (OUT_ROOT / "cells.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for cell in cells:
            writer.writerow(cell)

    lines: List[str] = []
    lines.append("# E3f-post 事后探索性诊断（2026-12-23）")
    lines.append("")
    lines.append("预注册见 `PREREG_v2.md` §E3f-post（写于完整 96 次数据产出之前，但基于 5 次试运行的观察提出）。")
    lines.append("**全部为探索性**：不重跑任何实验、不修改任何归档，不单独用于加强或削弱任何验证性结论。")
    lines.append("脚本 `benchmark/diagnostics_e3f_posthoc.py`；复现命令：")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3f_posthoc")
    lines.append("```")
    lines.append("")
    lines.append(
        f"输入：本轮 {len(cells)} 个单元；`planned_service_ms` 与场景生成器逐单元一致："
        f"{payload['inputs']['planned_service_match_all']}。"
    )
    lines.append("")
    lines.append("## P1 归档执行顺序 vs 相对偏差（H-P1）")
    lines.append("")
    lines.append("| 场景 | n | Spearman(顺序, |相对偏差|) | Spearman(顺序, 带符号偏差) |")
    lines.append("| --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        item = p1[scenario]
        lines.append(
            f"| {scenario} | {item['n']} | {_fmt(item['spearman_order_vs_abs_rel_dev'])} | "
            f"{_fmt(item['spearman_order_vs_signed_dev'])} |"
        )
    lines.append("")
    lines.append("按种子（归档内每个种子是连续 12 次运行）：")
    lines.append("")
    lines.append("| 场景 | 种子 | 归档内起始序号 | |相对偏差| 中位 | 带符号偏差 中位 | 带符号偏差 最小 | 带符号偏差 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        for seed, item in sorted(p1[scenario]["by_seed"].items(), key=lambda pair: int(pair[0])):
            start = min(
                cell["archive_order"] for cell in cells
                if cell["scenario"] == scenario and cell["seed"] == int(seed)
            )
            lines.append(
                f"| {scenario} | {seed} | {start} | {_fmt(item['abs_rel_dev']['median'])} | "
                f"{_fmt(item['signed_dev']['median'])} | {_fmt(item['signed_dev']['min'])} | "
                f"{_fmt(item['signed_dev']['max'])} |"
            )
    lines.append("")
    lines.append(
        f"**H-P1（探索性）**：阈值 |ρ| ≥ {H_P1_RHO} → "
        f"{'支持「E3 归档受批次机器状态影响」' if h_p1 else '不支持'}。"
    )
    lines.append("")
    lines.append("## P2 槽位利用率（H-P2）")
    lines.append("")
    lines.append("| 场景 | 并发上限 | 本轮 util 中位 | 归档 util 中位 | 差值中位（本轮−归档） | 本轮更高的单元数 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        item = p2[scenario]
        lines.append(
            f"| {scenario} | {item['max_concurrency']} | {_fmt(item['util_new']['median'])} | "
            f"{_fmt(item['util_archive']['median'])} | "
            f"{_fmt(item['util_diff_new_minus_archive']['median'])} | "
            f"{item['cells_new_higher']}/{item['cells']} |"
        )
    lines.append("")
    lines.append("| 场景 | makespan 比值（本轮/归档）中位 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        item = p2[scenario]["span_ratio_new_over_archive"]
        lines.append(
            f"| {scenario} | {_fmt(item['median'])} | {_fmt(item['min'])} | {_fmt(item['max'])} |"
        )
    lines.append("")
    lines.append(f"口径说明：{payload['P2']['definition_note']}")
    lines.append("")
    lines.append(
        f"**H-P2（探索性）**：overload 场景中位差 ≥ {H_P2_UTIL_GAP} → "
        f"{'支持「归档运行期间槽位空转更多」' if h_p2 else '不支持'}"
        f"（实测 {_fmt(overload_gap, 6)}）。"
    )
    lines.append("")
    lines.append("## P3 重锚（H-P3）")
    lines.append("")
    lines.append("模型条件均值取自 `aging-replay-noise/raw_runs.csv`（N0 = 零噪声 R0，N1 = K=5 重复）。")
    lines.append("")
    for scenario in SCENARIOS:
        lines.append(f"### {scenario}")
        lines.append("")
        lines.append("| 条件 | N0 模型 | 实盘(归档) | 实盘(本轮) | N0/归档 | N0/本轮 | N1 模型 | N1/归档 | N1/本轮 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for entry in p3[scenario]["labels"]:
            lines.append(
                f"| {entry['label']} | {_fmt(entry['N0_model_mean'], 2)} | "
                f"{_fmt(entry['real_archive_mean'], 2)} | {_fmt(entry['real_new_mean'], 2)} | "
                f"{_fmt(entry['N0_ratio_archive'])} | {_fmt(entry['N0_ratio_new'])} | "
                f"{_fmt(entry['N1_model_mean'], 2)} | {_fmt(entry['N1_ratio_archive'])} | "
                f"{_fmt(entry['N1_ratio_new'])} |"
            )
        summary = p3[scenario]
        lines.append("")
        lines.append(
            f"- N0 平均 |比值−1|：归档口径 {_fmt(summary['N0']['mean_abs_dev_archive'])} → "
            f"本轮口径 {_fmt(summary['N0']['mean_abs_dev_new'])}"
            f"（{'改善' if summary['N0']['improved'] else '未改善'}）；"
            f"比值范围 归档 {summary['N0']['ratio_archive_range']} → 本轮 {summary['N0']['ratio_new_range']}。"
        )
        lines.append(
            f"- N1 平均 |比值−1|：归档口径 {_fmt(summary['N1']['mean_abs_dev_archive'])} → "
            f"本轮口径 {_fmt(summary['N1']['mean_abs_dev_new'])}"
            f"（{'改善' if summary['N1']['improved'] else '未改善'}）；"
            f"比值范围 归档 {summary['N1']['ratio_archive_range']} → 本轮 {summary['N1']['ratio_new_range']}。"
        )
        lines.append("")
    lines.append(
        f"合并两场景的 N1 平均 |比值−1|：归档口径 {_fmt(payload['P3']['pooled_N1_mean_abs_dev_archive'])}"
        f" → 本轮口径 {_fmt(payload['P3']['pooled_N1_mean_abs_dev_new'])}。"
    )
    lines.append("")
    lines.append(
        f"**H-P3（探索性）**：overload 上 N0 与 N1 的重锚偏差都小于原口径 → "
        f"{'支持「原口径的缺口被归档高位水平放大」' if h_p3 else '不支持'}。"
    )
    lines.append("")
    lines.append("## 适用范围")
    lines.append("")
    lines.append("- 重锚只回答「若以本轮实盘为参照，模型与实盘的距离会变成多少」，不推翻 E3c/E3d 按其预注册口径得到的判据。")
    lines.append("- 本轮实盘同样是单次运行，与归档一样带有机器状态噪声；两个口径的差值同时包含「归档偏高」与「本轮偏低」两种可能，本诊断不能区分。")
    lines.append("- 任何据此的结论收缩必须同时给出原口径与重锚口径两个数字。")
    (OUT_ROOT / "posthoc.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[posthoc] cells={len(cells)} planned_match={payload['inputs']['planned_service_match_all']}")
    for scenario in SCENARIOS:
        print(
            f"[posthoc] P1 {scenario} rho_abs={p1[scenario]['spearman_order_vs_abs_rel_dev']} "
            f"rho_signed={p1[scenario]['spearman_order_vs_signed_dev']}"
        )
        print(
            f"[posthoc] P2 {scenario} util_new={p2[scenario]['util_new']['median']} "
            f"util_archive={p2[scenario]['util_archive']['median']} "
            f"gap={p2[scenario]['util_diff_new_minus_archive']['median']}"
        )
        print(
            f"[posthoc] P3 {scenario} N1 dev archive={p3[scenario]['N1']['mean_abs_dev_archive']} "
            f"new={p3[scenario]['N1']['mean_abs_dev_new']}"
        )
    print(f"[posthoc] H-P1={h_p1} H-P2={h_p2} H-P3={h_p3}")
    print(f"[posthoc] wrote {OUT_ROOT / 'posthoc.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
