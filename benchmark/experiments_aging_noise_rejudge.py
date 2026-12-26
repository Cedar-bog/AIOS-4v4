"""E3b-D3：用 E3b-2 的噪声带重判 E3 的 H3.1~H3.5（只读，不发起任何运行）。

口径全部来自 `PREREG_v2.md` §E3b「判据操作化」（在 E3b-2 出结果之前写定）。原判据结果来自
`docs-4v4/results-v2/aging/verdicts.json`，本脚本**不修改**它，也不修改 E3 的任何原始归档，
只写出 `docs-4v4/results-v2/aging-repeat/rejudge.json` / `rejudge.md`。

噪声带 `N(m)` 只由 E3b-2 的重复运行估计，与 E3 归档无关。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .aggregate_v2 import (
    WIN_JAIN_DROP_TOLERANCE,
    WIN_LONG_P99_TOLERANCE,
    WIN_MEAN_IMPROVEMENT,
    WIN_P95_TOLERANCE,
)
from .experiments_aging_verdicts import (
    AGING_LABELS,
    CROSS_SCENARIO,
    IDENTITY_KEYS,
    MAIN_SCENARIO,
    RATIO_LABELS,
    SCENARIOS,
    index_runs,
    load_raw,
    metric_columns,
    seeds_of,
)

ROOT = Path(__file__).resolve().parents[1]
AGING = ROOT / "docs-4v4" / "results-v2" / "aging"
REPEAT = ROOT / "docs-4v4" / "results-v2" / "aging-repeat"

H31_PAIRS = (("aging_5.0", "shortest"),)
H34_PAIRS = (("ratio_0", "hrrn"), ("ratio_inf", "shortest"))
H33_METRICS = (("response_mean", True), ("long_p99_queue_wait_ms", False))
H35_METRICS = ("overtake_pairs", "overtaken_requests", "max_overtaken")


def _float(value: Optional[str]) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def load_bands() -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    payload = json.loads((REPEAT / "summary.json").read_text(encoding="utf-8"))
    summary = payload["repeat_summary"]
    bands: Dict[str, Dict[str, Any]] = {}
    for group in summary["per_group"]:
        for column, spread in group["spread"].items():
            if column == "seed":
                continue
            entry = bands.setdefault(column, {"abs": 0.0, "rel": 0.0, "groups": 0,
                                              "at": None, "zero_groups": 0})
            entry["groups"] += 1
            if spread["range"] == 0.0:
                entry["zero_groups"] += 1
            if spread["range"] > entry["abs"]:
                entry["abs"] = float(spread["range"])
                entry["rel"] = float(spread["rel_range"] or 0.0)
                entry["at"] = f"seed{group['seed']}/{group['label']}"
    metrics = [name for name in summary["columns"] if name != "seed"]
    return bands, metrics


def _resolvable(delta: float, band: float) -> bool:
    return abs(delta) > band


def pair_rejudge(
    runs: Dict[Tuple[str, str, int], Dict[str, str]],
    scenario: str,
    left: str,
    right: str,
    seeds: Sequence[int],
    metrics: Sequence[str],
    bands: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    compared = 0
    resolvable: List[Dict[str, Any]] = []
    worst_ratio = 0.0
    worst: Optional[Dict[str, Any]] = None
    for seed in seeds:
        a = runs[(scenario, left, seed)]
        b = runs[(scenario, right, seed)]
        for column in metrics:
            va = _float(a.get(column))
            vb = _float(b.get(column))
            if va is None or vb is None:
                continue
            compared += 1
            band = bands[column]["abs"]
            delta = va - vb
            ratio = abs(delta) / band if band > 0 else (float("inf") if delta else 0.0)
            if ratio > worst_ratio:
                worst_ratio = ratio
                worst = {"seed": seed, "column": column, "left": va, "right": vb,
                         "delta": delta, "band": band}
            if _resolvable(delta, band):
                resolvable.append({"seed": seed, "column": column, "left": va, "right": vb,
                                   "delta": delta, "band": band})
    resolvable.sort(key=lambda item: -abs(item["delta"]))
    return {
        "scenario": scenario,
        "left": left,
        "right": right,
        "seeds": len(seeds),
        "metrics": len(metrics),
        "values_compared": compared,
        "resolvable": len(resolvable),
        "unresolvable": compared - len(resolvable),
        "verdict": "噪声带内等价" if not resolvable else "存在超出噪声带的差异",
        "worst": worst,
        "examples": resolvable[:8],
    }


def interval_rejudge(
    runs: Dict[Tuple[str, str, int], Dict[str, str]],
    scenario: str,
    labels: Sequence[str],
    column: str,
    seeds: Sequence[int],
    expect_decrease: bool,
    band: float,
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for left, right in zip(labels, labels[1:]):
        strict = 0
        reverse = 0
        unresolvable = 0
        deltas: List[float] = []
        for seed in seeds:
            a = _float(runs[(scenario, left, seed)][column])
            b = _float(runs[(scenario, right, seed)][column])
            if a is None or b is None:
                continue
            delta = b - a
            deltas.append(delta)
            if not _resolvable(delta, band):
                unresolvable += 1
            elif (delta < 0) == expect_decrease:
                strict += 1
            else:
                reverse += 1
        if strict == 0:
            verdict = "不可判定"
        elif reverse == 0:
            verdict = "方向一致"
        else:
            verdict = "方向冲突"
        rows.append({
            "left": left,
            "right": right,
            "column": column,
            "expect": "decrease" if expect_decrease else "increase",
            "n_seeds": len(deltas),
            "strict_expected": strict,
            "reverse": reverse,
            "unresolvable": unresolvable,
            "mean_delta": fmean(deltas) if deltas else None,
            "band": band,
            "verdict": verdict,
        })
    return rows


def verdict_rejudge(
    runs: Dict[Tuple[str, str, int], Dict[str, str]],
    scenario: str,
    label: str,
    seeds: Sequence[int],
    bands: Dict[str, Dict[str, Any]],
    original: str,
) -> Dict[str, Any]:
    """四个判据指标逐种子与 fifo 比较，给出可分辨种子数与重判类别。"""
    criteria = (
        ("response_mean", "mean_gain", WIN_MEAN_IMPROVEMENT),
        ("response_p95", "p95_not_worse", WIN_P95_TOLERANCE),
        ("long_p99_queue_wait_ms", "long_p99_not_worse", WIN_LONG_P99_TOLERANCE),
        ("jain_slowdown", "jain_not_worse", WIN_JAIN_DROP_TOLERANCE),
    )
    detail: List[Dict[str, Any]] = []
    any_all_unresolvable = False
    any_conflict = False
    for column, name, tolerance in criteria:
        band = bands.get(column, {"abs": 0.0})["abs"]
        support = 0
        violate = 0
        unresolvable = 0
        for seed in seeds:
            base = _float(runs[(scenario, "fifo", seed)][column])
            value = _float(runs[(scenario, label, seed)][column])
            if base is None or value is None:
                continue
            if name == "mean_gain":
                delta = base - value
                ok = delta > 0.0
            else:
                delta = value - base
                if name == "jain_not_worse":
                    ok = delta >= -tolerance
                else:
                    ok = delta <= tolerance * base
            if not _resolvable(delta, band):
                unresolvable += 1
            elif ok:
                support += 1
            else:
                violate += 1
        if unresolvable == len(seeds) and len(seeds) > 0:
            any_all_unresolvable = True
        if support > 0 and violate > 0:
            any_conflict = True
        detail.append({
            "criterion": name,
            "column": column,
            "tolerance": tolerance,
            "band": band,
            "support": support,
            "violate": violate,
            "unresolvable": unresolvable,
        })
    if any_all_unresolvable:
        rejudged = "不可判定"
    elif any_conflict:
        rejudged = "方向冲突"
    else:
        rejudged = original
    return {
        "scenario": scenario,
        "label": label,
        "original_verdict": original,
        "rejudged": rejudged,
        "criteria": detail,
    }


def _fmt(value: Optional[float], digits: int = 4) -> str:
    if value is None:
        return "—"
    if value == float("inf"):
        return "inf"
    return f"{value:.{digits}f}"


def main() -> int:
    rows = load_raw()
    runs = index_runs(rows)
    bands, repeat_metrics = load_bands()
    raw_metrics = metric_columns(rows)
    metrics = [name for name in repeat_metrics if name in raw_metrics]
    if not metrics:
        raise SystemExit("[rejudge] E3 与 E3b-2 没有共同的数值指标")

    original = json.loads((AGING / "verdicts.json").read_text(encoding="utf-8"))
    seeds_by_scenario = {scenario: seeds_of(rows, scenario) for scenario in SCENARIOS}

    h31 = [pair_rejudge(runs, scenario, left, right, seeds_by_scenario[scenario],
                        metrics, bands)
           for scenario in SCENARIOS for left, right in H31_PAIRS]
    h34 = [pair_rejudge(runs, scenario, left, right, seeds_by_scenario[scenario],
                        metrics, bands)
           for scenario in SCENARIOS for left, right in H34_PAIRS]

    h33: Dict[str, List[Dict[str, Any]]] = {}
    for scenario in SCENARIOS:
        for column, expect_decrease in H33_METRICS:
            h33[f"{scenario}/{column}"] = interval_rejudge(
                runs, scenario, RATIO_LABELS, column, seeds_by_scenario[scenario],
                expect_decrease, bands.get(column, {"abs": 0.0})["abs"])

    h35: Dict[str, List[Dict[str, Any]]] = {}
    for scenario in SCENARIOS:
        for column in H35_METRICS:
            h35[f"{scenario}/{column}"] = interval_rejudge(
                runs, scenario, RATIO_LABELS, column, seeds_by_scenario[scenario],
                False, bands.get(column, {"abs": 0.0})["abs"])

    original_verdicts = {(row["scenario"], row["label"]): row["verdict"]
                         for row in original["verdicts"]}
    h32 = [verdict_rejudge(runs, scenario, label, seeds_by_scenario[scenario], bands,
                           original_verdicts[(scenario, label)])
           for scenario in SCENARIOS
           for label in AGING_LABELS + RATIO_LABELS + ("shortest", "hrrn")]

    payload = {
        "metrics": metrics,
        "bands": bands,
        "original_passed": {
            name: original[name]["passed"] for name in ("H3.1", "H3.2", "H3.3", "H3.4", "H3.5")},
        "H3.1": h31,
        "H3.4": h34,
        "H3.3": h33,
        "H3.5": h35,
        "H3.2": h32,
    }
    (REPEAT / "rejudge.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3b-D3 噪声带重判（只读；2026-12-23）")
    lines.append("")
    lines.append("脚本 `benchmark/experiments_aging_noise_rejudge.py`；口径见 `PREREG_v2.md` "
                 "§E3b「判据操作化」（在 E3b-2 出结果前写定）。原判据结果保留在 "
                 "`docs-4v4/results-v2/aging/verdicts.md`，本文件不覆盖。")
    lines.append("")
    lines.append("## 一、噪声带（仅由 E3b-2 估计）")
    lines.append("")
    lines.append("| 指标 | N(m) 绝对 | N_rel(m) | 取最大值的组 | 零波动组数 / 总组数 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for column in metrics:
        band = bands[column]
        lines.append(f"| {column} | {_fmt(band['abs'])} | {_fmt(band['rel'])} | "
                     f"{band['at']} | {band['zero_groups']} / {band['groups']} |")
    lines.append("")
    lines.append(f"- 参与重判的指标 {len(metrics)} 个；E3b-2 覆盖指标 "
                 f"{len(repeat_metrics)} 个。")
    lines.append("")
    lines.append("## 二、H3.1 重判（`aging_5.0` vs `shortest`）")
    lines.append("")
    lines.append("| 场景 | 比较 | 种子 | 指标 | 比较值 | 超出噪声带 | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in h31:
        lines.append(f"| {item['scenario']} | {item['left']} vs {item['right']} | "
                     f"{item['seeds']} | {item['metrics']} | {item['values_compared']} | "
                     f"{item['resolvable']} | {item['verdict']} |")
    lines.append("")
    for item in h31:
        if item["worst"] is not None:
            worst = item["worst"]
            lines.append(f"- `{item['scenario']}` 最大相对噪声带比：seed{worst['seed']} "
                         f"`{worst['column']}` Δ={_fmt(worst['delta'])}、"
                         f"N={_fmt(worst['band'])}。")
    lines.append(f"- H3.1 原判据（逐位相等 + 最大排队 < 5000 ms）："
                 f"{'通过' if original['H3.1']['passed'] else '未通过'}；"
                 f"「最大排队」子条件与噪声带无关，原样保留："
                 f"主场景最大排队 {_fmt(original['H3.1']['max_queue_ms'], 1)} ms。")
    lines.append("")
    lines.append("## 三、H3.4 重判（`ratio_0` vs `hrrn`、`ratio_inf` vs `shortest`）")
    lines.append("")
    lines.append("| 场景 | 比较 | 种子 | 指标 | 比较值 | 超出噪声带 | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in h34:
        lines.append(f"| {item['scenario']} | {item['left']} vs {item['right']} | "
                     f"{item['seeds']} | {item['metrics']} | {item['values_compared']} | "
                     f"{item['resolvable']} | {item['verdict']} |")
    lines.append("")
    lines.append(f"- H3.4 原判据（逐位相等）："
                 f"{'通过' if original['H3.4']['passed'] else '未通过'}。")
    lines.append("")
    lines.append("## 四、H3.3 重判（ratio k 单调性）")
    lines.append("")
    lines.append("| 场景 | 指标 | 区间 | 可分辨·预期 | 可分辨·反向 | 不可分辨 | 均值差 | N(m) | 重判 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for key, items in h33.items():
        scenario, column = key.split("/", 1)
        for item in items:
            lines.append(f"| {scenario} | {column} | {item['left']} → {item['right']} | "
                         f"{item['strict_expected']} | {item['reverse']} | "
                         f"{item['unresolvable']} | {_fmt(item['mean_delta'], 3)} | "
                         f"{_fmt(item['band'])} | {item['verdict']} |")
    lines.append("")
    lines.append(f"- H3.3 原判据：{'通过' if original['H3.3']['passed'] else '未通过'}。")
    lines.append("")
    lines.append("## 五、H3.5 重判（超车单调性）")
    lines.append("")
    lines.append("| 场景 | 指标 | 区间 | 可分辨·预期 | 可分辨·反向 | 不可分辨 | 均值差 | N(m) | 重判 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for key, items in h35.items():
        scenario, column = key.split("/", 1)
        for item in items:
            lines.append(f"| {scenario} | {column} | {item['left']} → {item['right']} | "
                         f"{item['strict_expected']} | {item['reverse']} | "
                         f"{item['unresolvable']} | {_fmt(item['mean_delta'], 3)} | "
                         f"{_fmt(item['band'])} | {item['verdict']} |")
    lines.append("")
    lines.append(f"- H3.5 原判据：{'通过' if original['H3.5']['passed'] else '未通过'}。")
    lines.append("")
    lines.append("## 六、H3.2 重判（逐条件、逐判据指标）")
    lines.append("")
    lines.append("| 场景 | 条件 | 原判据 | mean 可分辨(支持/违反/不可分辨) | p95 | long_p99 | jain | 重判 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in h32:
        cells = []
        for criterion in item["criteria"]:
            cells.append(f"{criterion['support']}/{criterion['violate']}/"
                         f"{criterion['unresolvable']}")
        lines.append(f"| {item['scenario']} | {item['label']} | {item['original_verdict']} | "
                     f"{' | '.join(cells)} | {item['rejudged']} |")
    lines.append("")
    lines.append(f"- H3.2 原判据：{'通过' if original['H3.2']['passed'] else '未通过'}。")
    lines.append("")
    lines.append("## 七、汇总（原判据与重判并列）")
    lines.append("")
    lines.append("| 假设 | 原判据 | 噪声带重判 |")
    lines.append("| --- | --- | --- |")
    h31_all = all(item["verdict"] == "噪声带内等价" for item in h31)
    h34_all = all(item["verdict"] == "噪声带内等价" for item in h34)
    h33_verdicts = [item["verdict"] for items in h33.values() for item in items]
    h35_verdicts = [item["verdict"] for items in h35.values() for item in items]

    def _mix(verdicts: Sequence[str]) -> str:
        counts = {name: verdicts.count(name) for name in ("方向一致", "方向冲突", "不可判定")}
        return "、".join(f"{name} {counts[name]}" for name in counts if counts[name])

    lines.append(f"| H3.1 | {'通过' if original['H3.1']['passed'] else '未通过'} | "
                 f"{'全部噪声带内等价' if h31_all else '存在超出噪声带的差异'} |")
    lines.append(f"| H3.2 | {'通过' if original['H3.2']['passed'] else '未通过'} | "
                 f"不可判定 {sum(1 for item in h32 if item['rejudged'] == '不可判定')} 个条件、"
                 f"方向冲突 {sum(1 for item in h32 if item['rejudged'] == '方向冲突')} 个条件 |")
    lines.append(f"| H3.3 | {'通过' if original['H3.3']['passed'] else '未通过'} | {_mix(h33_verdicts)} |")
    lines.append(f"| H3.4 | {'通过' if original['H3.4']['passed'] else '未通过'} | "
                 f"{'全部噪声带内等价' if h34_all else '存在超出噪声带的差异'} |")
    lines.append(f"| H3.5 | {'通过' if original['H3.5']['passed'] else '未通过'} | {_mix(h35_verdicts)} |")
    lines.append("")
    (REPEAT / "rejudge.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[rejudge] metrics={len(metrics)}")
    for item in h31:
        print(f"[rejudge] H3.1 {item['scenario']} {item['left']} vs {item['right']}: "
              f"resolvable={item['resolvable']}/{item['values_compared']} {item['verdict']}")
    for item in h34:
        print(f"[rejudge] H3.4 {item['scenario']} {item['left']} vs {item['right']}: "
              f"resolvable={item['resolvable']}/{item['values_compared']} {item['verdict']}")
    print(f"[rejudge] H3.3 {_mix(h33_verdicts)}")
    print(f"[rejudge] H3.5 {_mix(h35_verdicts)}")
    print(f"[rejudge] H3.2 不可判定 "
          f"{sum(1 for item in h32 if item['rejudged'] == '不可判定')}/"
          f"{len(h32)} 条件")
    print(f"[rejudge] wrote {REPEAT / 'rejudge.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
