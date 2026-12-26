"""只读诊断：剔除三个已作废越位列后，重算 E3b 恒等对噪声下限。

**事后修正，未预注册**。补充诊断 F（`benchmark/diagnostics_dispatch_reconstruction.py`）
已确认 E3 / E3b 归档的 `overtake_pairs` / `overtaken_requests` / `max_overtaken` 三列
来自有缺陷的派发重建（口径 R：`dispatch = 计划到达 + queue_wait_ms`，参考顺序 = 计划到达），
已整体作废。`docs-4v4/results-v2/aging-repeat/identity_noise.{json,md}` 的聚合数字
（`I(m) > N(m)` 的指标数、恒等比较值总数、超出噪声带的个数、每比较的「不同列数」）都把这三列
算了进去，因此需要重算。

本脚本：
- 只读 E3 归档 `docs-4v4/results-v2/aging/raw_runs.csv` 与 E3b-2 噪声带；
- 不发起任何运行，不修改 `identity_noise.{json,md}`（原归档保持原样，便于对照）；
- 产物写到 `docs-4v4/results-v2/aging-repeat/identity_noise_no_overtake.{json,md}`。

「决策恒等」的判定只依赖 `queue_max`（等待时间口径，不受派发重建缺陷影响），因此剔除越位列
不改变任何比较的 `provably_identical` 结论。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .experiments_aging_identity_noise import KEY_METRICS, PAIRS, _float, _identical
from .experiments_aging_noise_rejudge import load_bands
from .experiments_aging_verdicts import (
    SCENARIOS,
    index_runs,
    load_raw,
    metric_columns,
    seeds_of,
)

ROOT = Path(__file__).resolve().parents[1]
REPEAT = ROOT / "docs-4v4" / "results-v2" / "aging-repeat"

VOIDED_METRICS = ("overtake_pairs", "overtaken_requests", "max_overtaken")


def main() -> int:
    rows = load_raw()
    runs = index_runs(rows)
    bands, repeat_metrics = load_bands()
    raw_metrics = metric_columns(rows)
    metrics = [name for name in repeat_metrics if name in raw_metrics]
    kept = [name for name in metrics if name not in VOIDED_METRICS]
    dropped = [name for name in metrics if name in VOIDED_METRICS]
    if not kept:
        raise SystemExit("[identity-noise-2] 剔除越位列后没有剩余指标")

    archive_band: Dict[str, Dict[str, Any]] = {
        name: {"abs": 0.0, "at": None, "n": 0, "abs_values": [], "exceed": 0}
        for name in kept
    }

    comparisons: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        seeds = seeds_of(rows, scenario)
        for left_label, right_label, kind in PAIRS:
            for seed in seeds:
                left = runs[(scenario, left_label, seed)]
                right = runs[(scenario, right_label, seed)]
                identical, reason = _identical(kind, left)
                differing = 0
                deltas: Dict[str, float] = {}
                for column in kept:
                    if left.get(column) != right.get(column):
                        differing += 1
                    va = _float(left.get(column))
                    vb = _float(right.get(column))
                    if va is None or vb is None:
                        continue
                    delta = va - vb
                    deltas[column] = delta
                    if not identical:
                        continue
                    entry = archive_band[column]
                    entry["n"] += 1
                    entry["abs_values"].append(abs(delta))
                    if abs(delta) > bands[column]["abs"]:
                        entry["exceed"] += 1
                    if abs(delta) > entry["abs"]:
                        entry["abs"] = abs(delta)
                        entry["at"] = f"{scenario}/{left_label} vs {right_label}/seed{seed}"
                worst_column = None
                worst_delta = 0.0
                for column, delta in deltas.items():
                    if abs(delta) > abs(worst_delta):
                        worst_delta = delta
                        worst_column = column
                resolvable = sum(
                    1 for column, delta in deltas.items()
                    if abs(delta) > bands[column]["abs"]
                )
                comparisons.append({
                    "scenario": scenario,
                    "left": left_label,
                    "right": right_label,
                    "kind": kind,
                    "seed": seed,
                    "provably_identical": identical,
                    "reason": reason,
                    "columns": len(kept),
                    "differing_columns": differing,
                    "resolvable_vs_repeat_band": resolvable,
                    "worst_column": worst_column,
                    "worst_delta": worst_delta,
                    "key_deltas": {
                        name: deltas.get(name) for name in KEY_METRICS if name not in VOIDED_METRICS
                    },
                })

    for entry in archive_band.values():
        values = sorted(entry.pop("abs_values"))
        entry["median"] = values[len(values) // 2] if values else 0.0

    total_values = sum(entry["n"] for entry in archive_band.values())
    total_exceed = sum(entry["exceed"] for entry in archive_band.values())
    identical_count = sum(1 for item in comparisons if item["provably_identical"])
    flags = {name: archive_band[name]["abs"] > bands[name]["abs"] for name in kept}
    flag_count = sum(1 for flag in flags.values() if flag)
    differing_counts = [item["differing_columns"] for item in comparisons]
    differing_identical = [
        item["differing_columns"] for item in comparisons if item["provably_identical"]
    ]

    payload = {
        "voided_metrics": list(VOIDED_METRICS),
        "metrics": kept,
        "pairs": [{"left": left, "right": right, "kind": kind} for left, right, kind in PAIRS],
        "comparisons": comparisons,
        "archive_band": archive_band,
        "repeat_band": {name: bands[name]["abs"] for name in kept},
        "totals": {
            "identical_comparisons": identical_count,
            "values": total_values,
            "exceed_repeat_band": total_exceed,
            "metrics": len(kept),
            "i_gt_n": flag_count,
            "differing_columns_min": min(differing_counts) if differing_counts else 0,
            "differing_columns_max": max(differing_counts) if differing_counts else 0,
            "differing_columns_identical_min": (
                min(differing_identical) if differing_identical else 0
            ),
            "differing_columns_identical_max": (
                max(differing_identical) if differing_identical else 0
            ),
        },
    }
    REPEAT.mkdir(parents=True, exist_ok=True)
    (REPEAT / "identity_noise_no_overtake.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    def _fmt(value: Optional[float], digits: int = 3) -> str:
        if value is None:
            return "—"
        return f"{value:.{digits}f}"

    lines: List[str] = []
    lines.append("# E3b 补充诊断（修正版）：剔除作废越位列后的恒等对噪声下限")
    lines.append("")
    lines.append("**事后修正，未预注册**；脚本 `benchmark/diagnostics_identity_noise_no_overtake.py`。")
    lines.append("只读 E3 归档，不发起任何运行，不修改 `identity_noise.{json,md}`。")
    lines.append("")
    lines.append("修正原因：补充诊断 F 确认 E3 / E3b 归档的以下三列由有缺陷的派发重建（口径 R）"
                 "产生，已整体作废：")
    lines.append("")
    for name in VOIDED_METRICS:
        present = "已剔除" if name in dropped else "本就不在指标集内"
        lines.append(f"- `{name}`（{present}）")
    lines.append("")
    lines.append(f"指标数 {len(metrics)} → **{len(kept)}**；恒等比较值 {len(metrics) * identical_count}"
                 f" → **{total_values}**。")
    lines.append("")
    lines.append("## 一、逐（场景, 比较, 种子）")
    lines.append("")
    lines.append("| 场景 | 比较 | 种子 | 决策恒等 | 不同列/总列 | 超出噪声带 | 最大 |Δ| (指标) | "
                 "response_mean Δ | queue_max Δ |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in comparisons:
        worst = (f"{_fmt(item['worst_delta'])} ({item['worst_column']})"
                 if item["worst_column"] else "—")
        lines.append(
            f"| {item['scenario']} | {item['left']} vs {item['right']} | {item['seed']} | "
            f"{'是' if item['provably_identical'] else '否'} | "
            f"{item['differing_columns']}/{item['columns']} | "
            f"{item['resolvable_vs_repeat_band']} | {worst} | "
            f"{_fmt(item['key_deltas'].get('response_mean'))} | "
            f"{_fmt(item['key_deltas'].get('queue_max'), 1)} |"
        )
    lines.append("")
    zero_diff = sum(
        1 for item in comparisons
        if item["provably_identical"] and item["differing_columns"] == 0
    )
    lines.append(f"- 决策恒等的比较 {identical_count} / {len(comparisons)} 个；"
                 f"其中「不同列 = 0」的比较 {zero_diff} 个。")
    lines.append(f"- 每比较「不同列数」取值范围 {min(differing_counts)}–{max(differing_counts)}"
                 f"（仅决策恒等的比较：{min(differing_identical)}–{max(differing_identical)}）。")
    lines.append("")
    lines.append("## 二、I(m) 与 N(m)（剔除越位列后）")
    lines.append("")
    lines.append("| 指标 | I(m) | 中位 |Δ| | 超出 N(m) 的比较数 | 取最大值处 | N(m) | I(m) > N(m) |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for column in kept:
        entry = archive_band[column]
        band = bands[column]["abs"]
        lines.append(f"| {column} | {_fmt(entry['abs'], 4)} | {_fmt(entry['median'], 4)} | "
                     f"{entry['exceed']} / {entry['n']} | {entry['at']} | "
                     f"{_fmt(band, 4)} | {'是' if flags[column] else '否'} |")
    lines.append("")
    lines.append(f"- 决策恒等的比较值共 {total_values} 个，其中 **{total_exceed} 个**"
                 f"（{total_exceed / total_values * 100:.1f}%）超出 E3b-2 噪声带；"
                 f"`I(m) > N(m)` 的指标 **{flag_count} / {len(kept)}** 个。")
    lines.append("")
    (REPEAT / "identity_noise_no_overtake.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[identity-noise-2] metrics {len(metrics)} -> {len(kept)} "
          f"(dropped {dropped})")
    print(f"[identity-noise-2] identical comparisons {identical_count}/{len(comparisons)}")
    print(f"[identity-noise-2] I(m) > N(m): {flag_count}/{len(kept)}")
    print(f"[identity-noise-2] identical values {total_values}, exceeding {total_exceed} "
          f"({total_exceed / total_values * 100:.1f}%)")
    print(f"[identity-noise-2] differing columns range {min(differing_counts)}-"
          f"{max(differing_counts)} (identical-only "
          f"{min(differing_identical)}-{max(differing_identical)})")
    print(f"[identity-noise-2] wrote {REPEAT / 'identity_noise_no_overtake.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
