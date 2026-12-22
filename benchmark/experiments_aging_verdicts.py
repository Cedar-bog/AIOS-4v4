"""E3 判定：只读已归档的 aging 结果，按 PREREG_v2 §E3 的判据给出 H3.1~H3.5。

不新增任何运行、不修改任何已有产物，只写出 `verdicts.json` / `verdicts.md`。
胜出标准直接导入 `aggregate_v2` 的四个阈值常量，避免阈值在判定脚本里被复制后漂移。

判定口径（全部来自 PREREG §E3，未因结果修改）：
- 比值一律在多种子均值上计算（`mean(条件) / mean(fifo)`），`long_heavy` 只做比值比较、
  不做基于 CI 的推断；
- H3.1 / H3.4 用逐位相等判定：除 `key` / `label` / `policy` / `selection_params` 四个标识列
  之外的所有列按字符串完全相等；
- H3.3 / H3.5 的单调性用逐种子配对差的方向一致性判定。方向一致的定义（本脚本的显式解释，
  预注册只写了"方向一致性"）：相邻两档之间，**所有种子**的配对差都不朝反方向移动，且**至少
  一个种子**严格朝预期方向移动。同时给出"全部严格"的计数供对照。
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

ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "docs-4v4" / "results-v2" / "aging"
RAW = OUT_ROOT / "raw_runs.csv"
PAIRED = OUT_ROOT / "aging_paired.csv"
SUMMARY = OUT_ROOT / "aging_summary.csv"

MAIN_SCENARIO = "v2_continuous_overload"
CROSS_SCENARIO = "v2_continuous_long_heavy"
SCENARIOS = (MAIN_SCENARIO, CROSS_SCENARIO)

AGING_LABELS = ("aging_0.25", "aging_1.0", "aging_5.0")
RATIO_LABELS = ("ratio_0", "ratio_0.5", "ratio_1", "ratio_2", "ratio_4", "ratio_inf")
IDENTITY_KEYS = ("key", "label", "policy", "selection_params")
MONOTONE_TOLERANCE = 1e-9
CROSS_CHECK_TOLERANCE = 1e-3


def _float(value: Optional[str]) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def load_raw() -> List[Dict[str, str]]:
    with RAW.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_table(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def metric_columns(rows: Sequence[Dict[str, str]]) -> List[str]:
    return [name for name in rows[0].keys() if name not in IDENTITY_KEYS]


def index_runs(rows: Sequence[Dict[str, str]]) -> Dict[Tuple[str, str, int], Dict[str, str]]:
    return {(row["scenario"], row["label"], int(row["seed"])): row for row in rows}


def seeds_of(rows: Sequence[Dict[str, str]], scenario: str) -> List[int]:
    return sorted({int(row["seed"]) for row in rows if row["scenario"] == scenario})


def identity_diff(
    runs: Dict[Tuple[str, str, int], Dict[str, str]],
    scenario: str,
    left: str,
    right: str,
    seeds: Sequence[int],
    columns: Sequence[str],
) -> Dict[str, Any]:
    mismatches: List[Dict[str, Any]] = []
    compared = 0
    for seed in seeds:
        a = runs[(scenario, left, seed)]
        b = runs[(scenario, right, seed)]
        for column in columns:
            compared += 1
            if a[column] != b[column]:
                mismatches.append({"seed": seed, "column": column,
                                   "left": a[column], "right": b[column]})
    return {
        "scenario": scenario,
        "left": left,
        "right": right,
        "seeds": len(seeds),
        "values_compared": compared,
        "mismatches": len(mismatches),
        "examples": mismatches[:8],
    }


def mean_metric(rows: Sequence[Dict[str, str]], scenario: str, label: str,
                column: str) -> Optional[float]:
    values = [_float(row[column]) for row in rows
              if row["scenario"] == scenario and row["label"] == label]
    values = [value for value in values if value is not None]
    if not values:
        return None
    return fmean(values)


def verdict_row(rows: Sequence[Dict[str, str]], scenario: str, label: str) -> Dict[str, Any]:
    """按 v2 四个阈值在多种子均值上判定（与 `aggregate_v2._winner_row` 同一逻辑）。"""
    def ratio(column: str) -> Optional[float]:
        value = mean_metric(rows, scenario, label, column)
        base = mean_metric(rows, scenario, "fifo", column)
        if value is None or base in (None, 0.0):
            return None
        return value / base

    mean_ratio = ratio("response_mean")
    p95_ratio = ratio("response_p95")
    long_ratio = ratio("long_p99_queue_wait_ms")
    jain_row = mean_metric(rows, scenario, label, "jain_slowdown")
    jain_ref = mean_metric(rows, scenario, "fifo", "jain_slowdown")
    jain_diff = None if jain_row is None or jain_ref is None else jain_row - jain_ref

    mean_gain = mean_ratio is not None and mean_ratio <= 1.0 - WIN_MEAN_IMPROVEMENT
    p95_ok = p95_ratio is not None and p95_ratio <= WIN_P95_TOLERANCE
    long_ok = long_ratio is not None and long_ratio <= WIN_LONG_P99_TOLERANCE
    jain_ok = jain_diff is not None and jain_diff >= -WIN_JAIN_DROP_TOLERANCE
    if mean_gain and p95_ok and long_ok and jain_ok:
        verdict = "strict_win_over_fifo"
    elif mean_gain:
        verdict = "mean_oriented_conditional_win"
    elif (
        mean_ratio is not None and mean_ratio <= 1.02 and p95_ok and long_ok and jain_ok
        and (
            (p95_ratio is not None and p95_ratio < 0.98)
            or (jain_diff is not None and jain_diff > 0.02)
        )
    ):
        verdict = "tail_or_fairness_conditional_win"
    else:
        verdict = "no_clean_win"
    return {
        "scenario": scenario,
        "label": label,
        "mean_response_ratio": mean_ratio,
        "p95_response_ratio": p95_ratio,
        "long_p99_wait_ratio": long_ratio,
        "throughput_ratio": ratio("goodput_rps"),
        "jain_slowdown": jain_row,
        "jain_slowdown_diff": jain_diff,
        "verdict": verdict,
    }


def cross_check(rows: Sequence[Dict[str, str]], paired: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    """用已归档的 aging_paired.csv 复核本脚本的均值比值口径。"""
    worst = 0.0
    checked = 0
    for row in paired:
        label = row["label"]
        scenario = row["scenario"]
        metric = row["metric"]
        if metric not in ("response_mean", "response_p95", "long_p99_queue_wait_ms",
                          "goodput_rps", "jain_slowdown", "jain_response", "queue_mean",
                          "response_p99", "overtake_pairs", "max_overtaken"):
            continue
        value = mean_metric(rows, scenario, label, metric)
        base = mean_metric(rows, scenario, "fifo", metric)
        if value is None or base in (None, 0.0):
            continue
        mine = value / base
        archived = _float(row["ratio"])
        if archived is None:
            continue
        worst = max(worst, abs(mine - archived))
        checked += 1
    return {"cells": checked, "max_abs_diff": worst,
            "passed": worst <= CROSS_CHECK_TOLERANCE}


def monotone_pairs(
    runs: Dict[Tuple[str, str, int], Dict[str, str]],
    scenario: str,
    labels: Sequence[str],
    column: str,
    seeds: Sequence[int],
    expect_decrease: bool,
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for left, right in zip(labels, labels[1:]):
        strict = 0
        tie = 0
        reverse = 0
        deltas: List[float] = []
        for seed in seeds:
            a = _float(runs[(scenario, left, seed)][column])
            b = _float(runs[(scenario, right, seed)][column])
            if a is None or b is None:
                continue
            delta = b - a
            deltas.append(delta)
            if abs(delta) <= MONOTONE_TOLERANCE:
                tie += 1
            elif (delta < 0) == expect_decrease:
                strict += 1
            else:
                reverse += 1
        consistent = reverse == 0 and strict >= 1
        rows.append({
            "left": left,
            "right": right,
            "column": column,
            "expect": "decrease" if expect_decrease else "increase",
            "n_seeds": len(deltas),
            "strict_expected": strict,
            "ties": tie,
            "reverse": reverse,
            "mean_delta": fmean(deltas) if deltas else None,
            "direction_consistent": consistent,
            "all_strict": reverse == 0 and tie == 0 and strict >= 1,
        })
    return rows


def _fmt(value: Optional[float], digits: int = 4) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def main() -> int:
    rows = load_raw()
    paired = load_table(PAIRED)
    runs = index_runs(rows)
    columns = metric_columns(rows)

    seeds_by_scenario = {scenario: seeds_of(rows, scenario) for scenario in SCENARIOS}
    for scenario, seeds in seeds_by_scenario.items():
        expected = 5 if scenario == MAIN_SCENARIO else 3
        if len(seeds) != expected:
            raise SystemExit(f"[aging-verdict] {scenario} 种子数 {len(seeds)} != {expected}")
    if len(rows) != 96:
        raise SystemExit(f"[aging-verdict] 运行数 {len(rows)} != 96")

    gate = cross_check(rows, paired)

    # H3.1
    main_rows = [row for row in rows if row["scenario"] == MAIN_SCENARIO]
    worst_queue = max(main_rows, key=lambda row: _float(row["queue_max"]) or 0.0)
    max_queue_ms = _float(worst_queue["queue_max"])
    h31_identity = identity_diff(runs, MAIN_SCENARIO, "aging_5.0", "shortest",
                                 seeds_by_scenario[MAIN_SCENARIO], columns)
    h31 = {
        "max_queue_ms": max_queue_ms,
        "max_queue_at": {"label": worst_queue["label"], "seed": int(worst_queue["seed"])},
        "threshold_ms": 5000.0,
        "max_queue_below_threshold": max_queue_ms is not None and max_queue_ms < 5000.0,
        "identity": h31_identity,
        "passed": bool(max_queue_ms is not None and max_queue_ms < 5000.0
                       and h31_identity["mismatches"] == 0),
    }
    # 附加：跨负载场景下 5 s 阈值是否仍不触发（不属于 H3.1 判据，只报告）
    cross_rows = [row for row in rows if row["scenario"] == CROSS_SCENARIO]
    worst_cross = max(cross_rows, key=lambda row: _float(row["queue_max"]) or 0.0)
    h31_cross = {
        "max_queue_ms": _float(worst_cross["queue_max"]),
        "max_queue_at": {"label": worst_cross["label"], "seed": int(worst_cross["seed"])},
        "identity": identity_diff(runs, CROSS_SCENARIO, "aging_5.0", "shortest",
                                  seeds_by_scenario[CROSS_SCENARIO], columns),
    }

    # H3.2
    verdict_table = {(row["scenario"], row["label"]): row
                     for scenario in SCENARIOS
                     for row in (verdict_row(rows, scenario, label)
                                 for label in AGING_LABELS + RATIO_LABELS
                                 + ("shortest", "hrrn"))}
    aging_main_wins = [label for label in AGING_LABELS
                       if verdict_table[(MAIN_SCENARIO, label)]["verdict"] == "strict_win_over_fifo"]
    theta_star = aging_main_wins[0] if aging_main_wins else None
    h32 = {
        "aging_labels": list(AGING_LABELS),
        "main_strict_wins": aging_main_wins,
        "theta_star": theta_star,
        "theta_star_cross_verdict": (
            verdict_table[(CROSS_SCENARIO, theta_star)]["verdict"] if theta_star else None),
        "verdicts": {f"{scenario}/{label}": verdict_table[(scenario, label)]["verdict"]
                     for scenario in SCENARIOS for label in AGING_LABELS},
        "passed": bool(theta_star is not None
                       and verdict_table[(CROSS_SCENARIO, theta_star)]["verdict"]
                       != "strict_win_over_fifo"),
    }

    # H3.3
    monotone: Dict[str, List[Dict[str, Any]]] = {}
    for scenario in SCENARIOS:
        seeds = seeds_by_scenario[scenario]
        monotone[f"{scenario}/response_mean"] = monotone_pairs(
            runs, scenario, RATIO_LABELS, "response_mean", seeds, expect_decrease=True)
        monotone[f"{scenario}/long_p99_queue_wait_ms"] = monotone_pairs(
            runs, scenario, RATIO_LABELS, "long_p99_queue_wait_ms", seeds, expect_decrease=False)
    ratio_main_wins = [label for label in RATIO_LABELS
                       if verdict_table[(MAIN_SCENARIO, label)]["verdict"] == "strict_win_over_fifo"]
    ratio_both_wins = [label for label in RATIO_LABELS
                       if verdict_table[(MAIN_SCENARIO, label)]["verdict"] == "strict_win_over_fifo"
                       and verdict_table[(CROSS_SCENARIO, label)]["verdict"]
                       == "strict_win_over_fifo"]
    main_mean_ok = all(item["direction_consistent"]
                       for item in monotone[f"{MAIN_SCENARIO}/response_mean"])
    main_long_ok = all(item["direction_consistent"]
                       for item in monotone[f"{MAIN_SCENARIO}/long_p99_queue_wait_ms"])
    h33 = {
        "monotone": monotone,
        "main_response_mean_monotone": main_mean_ok,
        "main_long_p99_monotone": main_long_ok,
        "main_strict_wins": ratio_main_wins,
        "both_strict_wins": ratio_both_wins,
        "passed": bool(main_mean_ok and main_long_ok and ratio_both_wins),
    }

    # H3.4
    h34_identities = []
    for scenario in SCENARIOS:
        h34_identities.append(identity_diff(runs, scenario, "ratio_0", "hrrn",
                                            seeds_by_scenario[scenario], columns))
        h34_identities.append(identity_diff(runs, scenario, "ratio_inf", "shortest",
                                            seeds_by_scenario[scenario], columns))
    h34 = {
        "identities": h34_identities,
        "passed": all(item["mismatches"] == 0 for item in h34_identities),
    }

    # H3.5
    overtake: Dict[str, List[Dict[str, Any]]] = {}
    for scenario in SCENARIOS:
        seeds = seeds_by_scenario[scenario]
        for column in ("overtake_pairs", "overtaken_requests", "max_overtaken"):
            overtake[f"{scenario}/{column}"] = monotone_pairs(
                runs, scenario, RATIO_LABELS, column, seeds, expect_decrease=False)
    h35 = {
        "monotone": overtake,
        "passed": all(item["direction_consistent"]
                      for items in overtake.values() for item in items),
    }

    payload = {
        "gate_paired_cross_check": gate,
        "runs": len(rows),
        "metric_columns": columns,
        "thresholds": {
            "mean_improvement": WIN_MEAN_IMPROVEMENT,
            "p95_tolerance": WIN_P95_TOLERANCE,
            "long_p99_tolerance": WIN_LONG_P99_TOLERANCE,
            "jain_drop_tolerance": WIN_JAIN_DROP_TOLERANCE,
        },
        "verdicts": [verdict_table[(scenario, label)]
                     for scenario in SCENARIOS
                     for label in AGING_LABELS + RATIO_LABELS + ("shortest", "hrrn")],
        "H3.1": h31,
        "H3.1_cross_report_only": h31_cross,
        "H3.2": h32,
        "H3.3": h33,
        "H3.4": h34,
        "H3.5": h35,
    }
    (OUT_ROOT / "verdicts.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3 判定（只读已归档结果；2026-12-23）")
    lines.append("")
    lines.append("脚本 `benchmark/experiments_aging_verdicts.py`；判据来自 `PREREG_v2.md` §E3，"
                 "阈值常量直接导入 `benchmark/aggregate_v2.py`。不新增任何运行。")
    lines.append("")
    lines.append("## 一、复核")
    lines.append("")
    lines.append(f"- 运行数 {len(rows)}（预期 96）；比较列 {len(columns)} 个"
                 f"（除 {', '.join(IDENTITY_KEYS)}）。")
    lines.append(f"- 均值比值口径与已归档 `aging_paired.csv` 复核：cells={gate['cells']}、"
                 f"max_abs_diff={gate['max_abs_diff']:.3e}、passed={gate['passed']}。")
    lines.append("")
    lines.append("## 二、胜出判定（多种子均值比值）")
    lines.append("")
    lines.append("| 场景 | 条件 | mean 比值 | p95 比值 | long_p99 比值 | jain 差 | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        for label in AGING_LABELS + RATIO_LABELS + ("shortest", "hrrn"):
            row = verdict_table[(scenario, label)]
            lines.append(
                f"| {scenario} | {label} | {_fmt(row['mean_response_ratio'])} | "
                f"{_fmt(row['p95_response_ratio'])} | {_fmt(row['long_p99_wait_ratio'])} | "
                f"{_fmt(row['jain_slowdown_diff'])} | {row['verdict']} |")
    lines.append("")
    lines.append("## 三、H3.1（验证性）")
    lines.append("")
    lines.append(f"- 主场景最大排队时长 {_fmt(h31['max_queue_ms'], 1)} ms"
                 f"（{h31['max_queue_at']['label']} / seed{h31['max_queue_at']['seed']}），"
                 f"阈值 5000 ms：{'满足' if h31['max_queue_below_threshold'] else '不满足'}。")
    lines.append(f"- `aging_5.0` 与 `shortest` 逐位相等："
                 f"比较 {h31_identity['values_compared']} 个值、"
                 f"不一致 {h31_identity['mismatches']} 处。")
    lines.append(f"- **H3.1 判定：{'通过' if h31['passed'] else '未通过'}**。")
    lines.append(f"- 只报告（跨负载）：`{CROSS_SCENARIO}` 最大排队 "
                 f"{_fmt(h31_cross['max_queue_ms'], 1)} ms"
                 f"（{h31_cross['max_queue_at']['label']} / seed{h31_cross['max_queue_at']['seed']}）；"
                 f"`aging_5.0` 与 `shortest` 不一致 "
                 f"{h31_cross['identity']['mismatches']} / "
                 f"{h31_cross['identity']['values_compared']} 处。")
    lines.append("")
    lines.append("## 四、H3.2（验证性）")
    lines.append("")
    for key, value in h32["verdicts"].items():
        lines.append(f"- `{key}` → {value}")
    lines.append(f"- 主场景 strict_win 的绝对阈值：{h32['main_strict_wins'] or '无'}；"
                 f"θ* = {h32['theta_star']}；θ* 在跨负载场景的判定 = "
                 f"{h32['theta_star_cross_verdict']}。")
    lines.append(f"- **H3.2 判定：{'通过' if h32['passed'] else '未通过'}**。")
    lines.append("")
    lines.append("## 五、H3.3（验证性）")
    lines.append("")
    lines.append("| 场景 | 指标 | 区间 | 严格预期 | 平局 | 反向 | 均值差 | 方向一致 | 全部严格 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for key, items in monotone.items():
        scenario, column = key.split("/", 1)
        for item in items:
            lines.append(
                f"| {scenario} | {column} | {item['left']} → {item['right']} | "
                f"{item['strict_expected']} | {item['ties']} | {item['reverse']} | "
                f"{_fmt(item['mean_delta'], 3)} | {item['direction_consistent']} | "
                f"{item['all_strict']} |")
    lines.append("")
    lines.append(f"- 主场景 response_mean 单调：{h33['main_response_mean_monotone']}；"
                 f"主场景 long_p99 单调：{h33['main_long_p99_monotone']}。")
    lines.append(f"- 主场景 strict_win 的 k：{h33['main_strict_wins'] or '无'}；"
                 f"两个场景同时 strict_win 的 k：{h33['both_strict_wins'] or '无'}。")
    lines.append(f"- **H3.3 判定：{'通过' if h33['passed'] else '未通过'}**。")
    lines.append("")
    lines.append("## 六、H3.4（验证性）")
    lines.append("")
    for item in h34["identities"]:
        lines.append(f"- `{item['scenario']}` `{item['left']}` vs `{item['right']}`："
                     f"比较 {item['values_compared']} 个值、不一致 {item['mismatches']} 处。")
    lines.append(f"- **H3.4 判定：{'通过' if h34['passed'] else '未通过'}**。")
    lines.append("")
    lines.append("## 七、H3.5（验证性）")
    lines.append("")
    lines.append("| 场景 | 指标 | 区间 | 严格预期 | 平局 | 反向 | 均值差 | 方向一致 | 全部严格 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for key, items in overtake.items():
        scenario, column = key.split("/", 1)
        for item in items:
            lines.append(
                f"| {scenario} | {column} | {item['left']} → {item['right']} | "
                f"{item['strict_expected']} | {item['ties']} | {item['reverse']} | "
                f"{_fmt(item['mean_delta'], 3)} | {item['direction_consistent']} | "
                f"{item['all_strict']} |")
    lines.append("")
    lines.append(f"- **H3.5 判定：{'通过' if h35['passed'] else '未通过'}**。")
    lines.append("")
    lines.append("## 八、判定汇总")
    lines.append("")
    lines.append("| 假设 | 判定 |")
    lines.append("| --- | --- |")
    for name, block in (("H3.1", h31), ("H3.2", h32), ("H3.3", h33), ("H3.4", h34),
                        ("H3.5", h35)):
        lines.append(f"| {name} | {'通过' if block['passed'] else '未通过'} |")
    lines.append("")
    (OUT_ROOT / "verdicts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[aging-verdict] gate: cells={gate['cells']} max_abs_diff={gate['max_abs_diff']:.3e} "
          f"passed={gate['passed']}")
    for name, block in (("H3.1", h31), ("H3.2", h32), ("H3.3", h33), ("H3.4", h34),
                        ("H3.5", h35)):
        print(f"[aging-verdict] {name}: passed={block['passed']}")
    print(f"[aging-verdict] wrote {OUT_ROOT / 'verdicts.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
