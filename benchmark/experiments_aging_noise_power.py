"""E3b 补充诊断：E3 的四个胜出阈值在实测噪声下是否可分辨（只读，事后，未预注册）。

**这是事后补充诊断，不是预注册内容**。它只读 E3 归档与 E3b-2 的噪声带，不发起任何运行、
不修改任何归档，只用于回答一个问题：E3 第二节的「多种子均值比值」胜出判定，在 E3 框架
自身的 run-to-run 噪声下，**阈值本身是否可分辨**。

做法：把 E3b-2 的绝对噪声带 `N(m)`（3 次重复的极差）换算成单次运行的标准差
`σ̂(m) = N(m) / d2(n=3)`（`d2 = 1.693`），再按「条件均值 − fifo 均值」的双样本口径给出
均值差的标准误 `se = √2 · σ̂ / √n` 与 95% 最小可分辨效应 `MDE = 1.96 · se`；比值型指标
再除以 fifo 均值换算成比值尺度。若 `MDE > |阈值 − 1|`（jain 为绝对差 0.05），则该阈值在
当前种子数下**不可分辨**，相应判定不得读作支持或违反。

两点必须写明的偏置方向：

1. `N(m)` 取 4 个组的极差最大值，除以 `d2` 后**略高估** σ（对 MDE 是保守方向）；
2. 但 `identity_noise` 显示 `I(m) > N(m)`（18/23 个指标），说明噪声尾比正态假设更厚，
   因此这里给出的 MDE 是**乐观下界**；真实所需种子数只会更多。

噪声带只在 `v2_continuous_overload`、条件 `shortest` / `ratio_inf` 上测得，套用到
`v2_continuous_long_heavy` 与其它条件属于**外推**，表中单独标注。

产物：`docs-4v4/results-v2/aging-repeat/noise_power.{json,md}`。
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence

from .aggregate_v2 import (
    WIN_JAIN_DROP_TOLERANCE,
    WIN_LONG_P99_TOLERANCE,
    WIN_MEAN_IMPROVEMENT,
    WIN_P95_TOLERANCE,
)
from .experiments_aging import CONDITIONS
from .experiments_aging_noise_rejudge import load_bands
from .experiments_aging_verdicts import (
    CROSS_SCENARIO,
    MAIN_SCENARIO,
    SCENARIOS,
    load_raw,
    seeds_of,
)

ROOT = Path(__file__).resolve().parents[1]
REPEAT = ROOT / "docs-4v4" / "results-v2" / "aging-repeat"

D2_N3 = 1.693
Z95 = 1.96

# (指标, 阈值类型, 阈值参数)。ratio 型：阈值本身是无量纲比值；abs 型：阈值是绝对差。
CRITERIA = (
    ("response_mean", "ratio", 1.0 - WIN_MEAN_IMPROVEMENT),
    ("response_p95", "ratio", WIN_P95_TOLERANCE),
    ("long_p99_queue_wait_ms", "ratio", WIN_LONG_P99_TOLERANCE),
    ("jain_slowdown", "abs", -WIN_JAIN_DROP_TOLERANCE),
)


def _float(value: Optional[str]) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def _mean(rows: Sequence[Dict[str, str]], scenario: str, label: str, column: str) -> Optional[float]:
    values = [
        _float(row.get(column))
        for row in rows
        if row["scenario"] == scenario and row["label"] == label
    ]
    clean = [value for value in values if value is not None]
    return fmean(clean) if clean else None


def main() -> int:
    rows = load_raw()
    bands, _ = load_bands()
    identity = json.loads((REPEAT / "identity_noise.json").read_text(encoding="utf-8"))
    identity_band = identity["archive_band"]

    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        seeds = seeds_of(rows, scenario)
        n = len(seeds)
        measured = scenario == MAIN_SCENARIO
        for column, kind, threshold in CRITERIA:
            band = bands[column]["abs"]
            sigma = band / D2_N3
            base = _mean(rows, scenario, "fifo", column)
            se = math.sqrt(2.0) * sigma / math.sqrt(n)
            mde = Z95 * se
            if kind == "ratio":
                if base in (None, 0.0):
                    continue
                mde_scaled = mde / base
                margin = abs(threshold - 1.0)
            else:
                mde_scaled = mde
                margin = abs(threshold)
            resolvable = mde_scaled < margin
            needed = None
            if kind == "ratio" and base:
                needed = math.ceil(((Z95 * math.sqrt(2.0) * sigma) / (base * margin)) ** 2)
            else:
                needed = math.ceil(((Z95 * math.sqrt(2.0) * sigma) / margin) ** 2)
            identity_abs = float(identity_band.get(column, {}).get("abs", 0.0))
            entries.append({
                "scenario": scenario,
                "metric": column,
                "kind": kind,
                "threshold": threshold,
                "seeds": n,
                "band_N": band,
                "sigma_hat": sigma,
                "fifo_mean": base,
                "se_diff": se,
                "mde": mde_scaled,
                "margin": margin,
                "threshold_resolvable": resolvable,
                "seeds_needed": needed,
                "identity_I": identity_abs,
                "I_over_N": (identity_abs / band) if band > 0 else None,
                "band_measured_on_scenario": measured,
            })

    mde_by_key = {(entry["scenario"], entry["metric"]): entry["mde"] for entry in entries}
    observed: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        for label, _policy, _params in CONDITIONS:
            if label == "fifo":
                continue
            for column, kind, threshold in CRITERIA:
                value = _mean(rows, scenario, label, column)
                base = _mean(rows, scenario, "fifo", column)
                if value is None or base is None:
                    continue
                if kind == "ratio":
                    if base == 0.0:
                        continue
                    stat = value / base
                    null = 1.0
                    passes = stat <= threshold
                else:
                    stat = value - base
                    null = 0.0
                    passes = stat >= threshold
                mde = mde_by_key[(scenario, column)]
                observed.append({
                    "scenario": scenario,
                    "label": label,
                    "metric": column,
                    "kind": kind,
                    "observed": stat,
                    "threshold": threshold,
                    "passes_threshold": passes,
                    "effect": abs(stat - null),
                    "mde": mde,
                    "effect_resolvable": abs(stat - null) > mde,
                })

    payload = {
        "d2_n3": D2_N3,
        "z95": Z95,
        "criteria": [
            {"metric": column, "kind": kind, "threshold": threshold}
            for column, kind, threshold in CRITERIA
        ],
        "entries": entries,
        "conditions": observed,
    }
    REPEAT.mkdir(parents=True, exist_ok=True)
    (REPEAT / "noise_power.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines: List[str] = []
    lines.append("# E3b 补充诊断：E3 胜出阈值在实测噪声下是否可分辨（只读；2026-12-23）")
    lines.append("")
    lines.append("**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_noise_power.py`。"
                 "只读 E3 归档与 E3b-2 噪声带，不发起任何运行，不修改任何归档。")
    lines.append("")
    lines.append("## 一、口径")
    lines.append("")
    lines.append(f"- 单次运行标准差 `σ̂(m) = N(m) / {D2_N3}`（`N(m)` 是 E3b-2 中 3 次重复的极差，"
                 f"`d2(n=3) = {D2_N3}`）。")
    lines.append("- 均值差标准误 `se = √2 · σ̂ / √n`（条件与 fifo 是两次独立运行）；"
                 f"最小可分辨效应 `MDE = {Z95} · se`。")
    lines.append("- 比值型指标把 MDE 除以 fifo 均值换算到比值尺度；jain 用绝对差尺度。")
    lines.append("- 判据：`MDE < |阈值 − 1|`（jain 为 `MDE < 0.05`）时该阈值**可分辨**，"
                 "否则该阈值在当前种子数下**不可分辨**。")
    lines.append("- 偏置方向：`N(m)` 取 4 组极差的最大值，除以 `d2` 后略高估 σ（对 MDE 保守）；"
                 "但 `identity_noise` 显示 `I(m) > N(m)`（18/23 指标），噪声尾比正态假设更厚，"
                 "故下表 MDE 是**乐观下界**。")
    lines.append("- 噪声带只在 `v2_continuous_overload` 的 `shortest` / `ratio_inf` 上测得；"
                 "`v2_continuous_long_heavy` 行属于**外推**。")
    lines.append("")
    lines.append("## 二、逐（场景, 判据指标）的可分辨性")
    lines.append("")
    lines.append("| 场景 | 指标 | 阈值 | 种子数 | N(m) | σ̂ | fifo 均值 | MDE | 阈值余量 | "
                 "可分辨 | 需要的种子数 | I(m)/N(m) | 噪声带实测于本场景 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for entry in entries:
        ratio = entry["I_over_N"]
        lines.append(
            f"| {entry['scenario']} | {entry['metric']} | {entry['threshold']} | "
            f"{entry['seeds']} | {entry['band_N']:.4f} | {entry['sigma_hat']:.4f} | "
            f"{entry['fifo_mean']:.4f} | {entry['mde']:.4f} | {entry['margin']:.4f} | "
            f"{'是' if entry['threshold_resolvable'] else '否'} | {entry['seeds_needed']} | "
            f"{('—' if ratio is None else f'{ratio:.2f}')} | "
            f"{'是' if entry['band_measured_on_scenario'] else '否（外推）'} |"
        )
    lines.append("")
    for scenario in SCENARIOS:
        subset = [entry for entry in entries if entry["scenario"] == scenario]
        resolvable = [entry for entry in subset if entry["threshold_resolvable"]]
        lines.append(f"- `{scenario}`：4 个胜出阈值中 **{len(resolvable)} 个可分辨**、"
                     f"{len(subset) - len(resolvable)} 个不可分辨"
                     f"（{'噪声带实测于本场景' if scenario == MAIN_SCENARIO else '噪声带为外推'}）。")
    lines.append("")
    lines.append("## 三、逐条件的观测效应 vs MDE")
    lines.append("")
    lines.append("「观测值」= 条件均值 ÷ fifo 均值（jain 为绝对差）；「效应」= |观测值 − 无效应值|；"
                 "「效应可分辨」= 效应 > MDE。")
    lines.append("")
    lines.append("| 场景 | 条件 | 指标 | 观测值 | 阈值 | 是否满足阈值 | 效应 | MDE | 效应可分辨 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in observed:
        lines.append(
            f"| {item['scenario']} | {item['label']} | {item['metric']} | "
            f"{item['observed']:.4f} | {item['threshold']} | "
            f"{'是' if item['passes_threshold'] else '否'} | {item['effect']:.4f} | "
            f"{item['mde']:.4f} | {'是' if item['effect_resolvable'] else '否'} |"
        )
    lines.append("")
    for scenario in SCENARIOS:
        subset = [item for item in observed if item["scenario"] == scenario]
        passing = [item for item in subset if item["passes_threshold"]]
        passing_resolvable = [item for item in passing if item["effect_resolvable"]]
        lines.append(f"- `{scenario}`：满足阈值的 (条件, 指标) 共 {len(passing)} 个，"
                     f"其中效应可分辨的只有 **{len(passing_resolvable)}** 个。")
    lines.append("")
    lines.append("## 四、读法")
    lines.append("")
    lines.append("- 阈值不可分辨**不是**「策略无差异」的证据，也**不是**「策略有差异」的证据；"
                 "它只说明在 E3 的墙钟框架与当前种子数下，该阈值无法与噪声区分，"
                 "相应判定只能记为**不可判定**。")
    lines.append("- 「需要的种子数」按正态假设与 `N(m)` 给出；由于 `I(m) > N(m)`，"
                 "实际需要更多，且增加种子数只能压低随机噪声，不能消除框架的系统性偏差。")
    lines.append("")
    (REPEAT / "noise_power.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[noise-power] entries={len(entries)}")
    for entry in entries:
        print(f"[noise-power] {entry['scenario']} {entry['metric']}: "
              f"MDE={entry['mde']:.4f} margin={entry['margin']:.4f} "
              f"resolvable={entry['threshold_resolvable']} "
              f"seeds_needed={entry['seeds_needed']}")
    print(f"[noise-power] wrote {REPEAT / 'noise_power.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
