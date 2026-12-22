"""E2a 机制诊断：常数档下 shortest/hrrn 的派发顺序是否等于 FIFO。

H2.5 的判据是"每次运行与同种子 FIFO 的响应均值差 ≤ 一个打点节拍"，它把两件事混在一起：
（1）常数预测下 `shortest` 与 `hrrn` 的派发顺序是否真的退化为 FIFO（机制）；
（2）两次独立执行之间的抖动，以及 E2 的 FIFO 参照是在与 E7 并行的污染窗口里跑的（测量）。

本脚本把两者拆开：同一场景同一种子下，E2a 内部的 `shortest` 与 `hrrn` 两次独立运行按构造
应当派发顺序完全相同，它们的逐请求响应差就是**纯执行抖动**；E2a 与 E2 FIFO 参照的逐请求
差则是"机制 + 抖动"。同时给出每次运行的保真度（实测服务 / 计划服务）用于识别被拖长的运行。

输出：
  docs-4v4/results-v2/info-constant/e2a_diagnosis.md
  docs-4v4/results-v2/info-constant/e2a_diagnosis.json
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Tuple

DEFAULT_OUT = Path("docs-4v4/results-v2/info-constant")
DEFAULT_REFERENCE = Path("docs-4v4/results-v2/info")


def _load(path: Path) -> Dict[str, Dict[str, Dict[str, float]]]:
    runs: Dict[str, Dict[str, Dict[str, float]]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            key = row["key"]
            bucket = runs.setdefault(key, {})
            bucket[row["request_id"]] = {
                "planned": float(row["planned_service_ms"]),
                "service": float(row["service_ms"]),
                "response": float(row["response_ms"]),
                "queue": float(row["queue_wait_ms"]),
            }
    return runs


def _fidelity(rows: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    ratios = [item["service"] / max(1e-9, item["planned"]) for item in rows.values()]
    return {
        "ratio_mean": round(fmean(ratios), 4),
        "ratio_max": round(max(ratios), 4),
        "n_over_1.05": sum(1 for value in ratios if value > 1.05),
    }


def _diff_stats(
    left: Dict[str, Dict[str, float]], right: Dict[str, Dict[str, float]]
) -> Dict[str, float]:
    shared = sorted(set(left) & set(right))
    if not shared:
        return {"n": 0}
    deltas = [left[item]["response"] - right[item]["response"] for item in shared]
    absolute = [abs(value) for value in deltas]
    return {
        "n": len(shared),
        "mean": round(fmean(deltas), 3),
        "median_abs": round(median(absolute), 3),
        "mean_abs": round(fmean(absolute), 3),
        "max_abs": round(max(absolute), 3),
        "n_over_tick": sum(1 for value in absolute if value > 15.625),
        "n_over_50ms": sum(1 for value in absolute if value > 50.0),
    }


def analyze(out_root: Path, reference_root: Path) -> Dict[str, Any]:
    constant = _load(out_root / "requests.csv")
    reference = _load(reference_root / "requests.csv")

    fifo: Dict[Tuple[str, int], Dict[str, Dict[str, float]]] = {}
    for key, rows in reference.items():
        parts = key.split("/")
        if len(parts) == 4 and parts[1] == "fifo":
            fifo[(parts[0], int(parts[3].replace("seed", "")))] = rows

    cells: List[Dict[str, Any]] = []
    for key, rows in sorted(constant.items()):
        parts = key.split("/")
        scenario, policy, seed_text = parts[0], parts[1], parts[3]
        seed = int(seed_text.replace("seed", ""))
        sibling = constant.get(f"{scenario}/{('hrrn' if policy == 'shortest' else 'shortest')}/constant/{seed_text}")
        base = fifo.get((scenario, seed))
        entry: Dict[str, Any] = {
            "key": key,
            "scenario": scenario,
            "policy": policy,
            "seed": seed,
            "fidelity": _fidelity(rows),
        }
        if sibling is not None:
            entry["vs_sibling"] = _diff_stats(rows, sibling)
        if base is not None:
            entry["vs_fifo"] = _diff_stats(rows, base)
            entry["fifo_fidelity"] = _fidelity(base)
        cells.append(entry)

    sibling_abs = [
        cell["vs_sibling"]["mean_abs"] for cell in cells if "vs_sibling" in cell
    ]
    fifo_abs = [cell["vs_fifo"]["mean_abs"] for cell in cells if "vs_fifo" in cell]
    return {
        "cells": cells,
        "pooled": {
            "sibling_mean_abs_median": round(median(sibling_abs), 3) if sibling_abs else None,
            "sibling_mean_abs_max": round(max(sibling_abs), 3) if sibling_abs else None,
            "fifo_mean_abs_median": round(median(fifo_abs), 3) if fifo_abs else None,
            "fifo_mean_abs_max": round(max(fifo_abs), 3) if fifo_abs else None,
        },
    }


def render(result: Dict[str, Any]) -> str:
    pooled = result["pooled"]
    lines = [
        "# E2a 机制诊断：常数档的派发顺序与执行抖动",
        "",
        "同场景同种子下，E2a 内部的 `shortest` 与 `hrrn` 两次独立运行按构造派发顺序相同"
        "（预测值全等时 `shortest` 取列表最前、`hrrn` 取等待最长者，两者都是最早到达的请求），"
        "因此它们的逐请求响应差是**纯执行抖动**；与 E2 的 FIFO 参照之差则是"
        "**机制 + 抖动**。两者量级相同即说明机制差异为零。",
        "",
        f"- 同种子 shortest↔hrrn 逐请求 |Δ响应| 的格内均值：中位 {pooled['sibling_mean_abs_median']} ms，"
        f"最大 {pooled['sibling_mean_abs_max']} ms",
        f"- 与 E2 FIFO 参照逐请求 |Δ响应| 的格内均值：中位 {pooled['fifo_mean_abs_median']} ms，"
        f"最大 {pooled['fifo_mean_abs_max']} ms",
        "",
        "| 运行 | 保真度均值/最大 | >1.05 请求数 | vs 同种子兄弟运行 均值/中位/最大 | vs E2 FIFO 均值/中位/最大 | FIFO 保真度均值/最大 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for cell in result["cells"]:
        fidelity = cell["fidelity"]
        sibling = cell.get("vs_sibling", {})
        fifo = cell.get("vs_fifo", {})
        fifo_fidelity = cell.get("fifo_fidelity", {})
        lines.append(
            "| {key} | {fm}/{fx} | {n} | {sm}/{sd}/{sx} | {gm}/{gd}/{gx} | {ffm}/{ffx} |".format(
                key=cell["key"],
                fm=fidelity["ratio_mean"],
                fx=fidelity["ratio_max"],
                n=fidelity["n_over_1.05"],
                sm=sibling.get("mean"),
                sd=sibling.get("median_abs"),
                sx=sibling.get("max_abs"),
                gm=fifo.get("mean"),
                gd=fifo.get("median_abs"),
                gx=fifo.get("max_abs"),
                ffm=fifo_fidelity.get("ratio_mean"),
                ffx=fifo_fidelity.get("ratio_max"),
            )
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--reference-root", type=Path, default=DEFAULT_REFERENCE)
    args = parser.parse_args()

    result = analyze(args.out, args.reference_root)
    (args.out / "e2a_diagnosis.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (args.out / "e2a_diagnosis.md").write_text(render(result), encoding="utf-8")
    print(f"[e2a-diagnose] -> {args.out}/e2a_diagnosis.md")


if __name__ == "__main__":
    main()
