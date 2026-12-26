"""E3b 补充诊断：E3 归档内部的「恒等对」噪声下限（只读，事后，未预注册）。

**这是事后补充诊断，不是预注册内容**。它只读 `docs-4v4/results-v2/aging/raw_runs.csv`，
不发起任何运行、不修改 E3 归档，只用于解释 E3b-D3 重判的结果。

用途：H3.1 / H3.4 比较的三对策略在 E3 口径下**决策恒等**（见下方论证），因此它们在 E3
归档里的实测差异就是 E3 墙钟框架自身的噪声下限 `I(m)`，可以与 E3b-2 独立估计的噪声带
`N(m)` 相互校验——若 `I(m) > N(m)`，说明 `N(m)` 低估了噪声尾，「超出噪声带」就不能读作
策略效应。

三对恒等关系（代码位置见 `aios/scheduler/policies.py`）：

- `ratio_0` vs `hrrn`：`make_hrrn` 取 `argmax(1 + wait*1000/pred)`，`make_ratio_threshold(k=0)`
  在 `ratio >= 0` 恒真时取 `argmax(wait*1000/pred)`。加常数不改变 argmax，两侧同用
  `max(1.0, predict)`、同分都取列表中最靠前的下标，故**对任意估计器恒等**。
- `ratio_inf` vs `shortest`：E3 用 `k = 1e9`（不是 `inf`）。比值上界为
  `max_wait_ms / min_pred_ms`；`CalibratedPredictor.prior/predict` 都以 `max(1.0, ...)` 收尾，
  故 `min_pred >= 1.0`，比值上界 `<= queue_max_ms`，远小于 `1e9`，比值分支永不触发，退回
  `argmin(max(1.0, predict))`。由于预测恒 `>= 1.0`，截断是恒等映射，与
  `make_shortest_first` 的 `argmin(predict)` 相同。
- `aging_5.0` vs `shortest`：`make_aging_shortest` 的非老化分支直接复用
  `make_shortest_first`。若该次运行的 `queue_max < 5000 ms`，则任何请求在任何选择时刻的
  等待都 `< 5 s`，老化分支永不触发，两者**决策恒等**；反之只能作为「可能不等价」处理。

产物：`docs-4v4/results-v2/aging-repeat/identity_noise.{json,md}`。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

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

KEY_METRICS = (
    "response_mean",
    "response_p95",
    "queue_mean",
    "queue_max",
    "long_p99_queue_wait_ms",
    "jain_slowdown",
    "overtake_pairs",
)
THETA_MS = 5000.0
K_UNREACHABLE = 1e9

PAIRS: Tuple[Tuple[str, str, str], ...] = (
    ("ratio_0", "hrrn", "analytic"),
    ("ratio_inf", "shortest", "analytic_k_unreachable"),
    ("aging_5.0", "shortest", "conditional_queue_max"),
)


def _float(value: Optional[str]) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def _identical(
    kind: str, left: Dict[str, str]
) -> Tuple[bool, str]:
    if kind == "analytic":
        return True, "argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred)"
    if kind == "analytic_k_unreachable":
        queue_max = _float(left.get("queue_max"))
        if queue_max is None:
            return False, "queue_max 缺失，无法确认 k 不可达"
        if queue_max < K_UNREACHABLE:
            return True, f"比值上界 {queue_max:.1f} << k=1e9，比值分支永不触发"
        return False, f"比值上界 {queue_max:.1f} 可能达到 k=1e9"
    if kind == "conditional_queue_max":
        queue_max = _float(left.get("queue_max"))
        if queue_max is None:
            return False, "queue_max 缺失"
        if queue_max < THETA_MS:
            return True, f"queue_max {queue_max:.1f} ms < θ=5000 ms，老化分支永不触发"
        return False, f"queue_max {queue_max:.1f} ms ≥ θ=5000 ms，老化分支可能触发"
    raise ValueError(f"未知的恒等类型: {kind}")


def main() -> int:
    rows = load_raw()
    runs = index_runs(rows)
    bands, repeat_metrics = load_bands()
    raw_metrics = metric_columns(rows)
    metrics = [name for name in repeat_metrics if name in raw_metrics]
    if not metrics:
        raise SystemExit("[identity-noise] E3 与 E3b-2 没有共同的数值指标")

    comparisons: List[Dict[str, Any]] = []
    archive_band: Dict[str, Dict[str, Any]] = {
        name: {"abs": 0.0, "at": None, "n": 0, "abs_values": [], "exceed": 0}
        for name in metrics
    }

    for scenario in SCENARIOS:
        seeds = seeds_of(rows, scenario)
        for left_label, right_label, kind in PAIRS:
            for seed in seeds:
                left = runs[(scenario, left_label, seed)]
                right = runs[(scenario, right_label, seed)]
                identical, reason = _identical(kind, left)
                differing = 0
                deltas: Dict[str, float] = {}
                for column in metrics:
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
                    "columns": len(metrics),
                    "differing_columns": differing,
                    "resolvable_vs_repeat_band": resolvable,
                    "worst_column": worst_column,
                    "worst_delta": worst_delta,
                    "key_deltas": {name: deltas.get(name) for name in KEY_METRICS},
                })

    for entry in archive_band.values():
        values = sorted(entry.pop("abs_values"))
        entry["median"] = values[len(values) // 2] if values else 0.0

    total_values = sum(entry["n"] for entry in archive_band.values())
    total_exceed = sum(entry["exceed"] for entry in archive_band.values())

    payload = {
        "metrics": metrics,
        "pairs": [{"left": left, "right": right, "kind": kind} for left, right, kind in PAIRS],
        "comparisons": comparisons,
        "archive_band": archive_band,
        "repeat_band": {name: bands[name]["abs"] for name in metrics},
        "totals": {
            "identical_comparisons": sum(1 for item in comparisons if item["provably_identical"]),
            "values": total_values,
            "exceed_repeat_band": total_exceed,
        },
    }
    REPEAT.mkdir(parents=True, exist_ok=True)
    (REPEAT / "identity_noise.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    def _fmt(value: Optional[float], digits: int = 3) -> str:
        if value is None:
            return "—"
        return f"{value:.{digits}f}"

    lines: List[str] = []
    lines.append("# E3b 补充诊断：E3 归档内的恒等对噪声下限（只读；2026-12-23）")
    lines.append("")
    lines.append("**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_identity_noise.py`。"
                 "只读 E3 归档，不发起任何运行，不修改 E3 归档。")
    lines.append("")
    lines.append("## 一、三对策略在 E3 口径下决策恒等的依据")
    lines.append("")
    lines.append("- `ratio_0` vs `hrrn`：`argmax(1 + wait*1000/pred)` 与 `argmax(wait*1000/pred)` "
                 "同解（加常数不改变 argmax），两侧同用 `max(1.0, predict)`，同分都取最靠前下标"
                 "——对任意估计器恒等。")
    lines.append("- `ratio_inf` vs `shortest`：E3 用 `k = 1e9`；比值上界 = 最大等待 ms / 最小预测 ms，"
                 "而 `CalibratedPredictor.prior/predict` 均以 `max(1.0, ...)` 收尾，故比值上界 "
                 "≤ `queue_max_ms` ≪ 1e9，比值分支永不触发，退回 `argmin(max(1.0, predict))`；"
                 "预测恒 ≥ 1.0 时截断是恒等映射，与 `make_shortest_first` 的 `argmin(predict)` 相同。")
    lines.append("- `aging_5.0` vs `shortest`：非老化分支直接复用 `make_shortest_first`；"
                 "当该次运行 `queue_max < 5000 ms` 时，任何请求在任何选择时刻的等待都 < 5 s，"
                 "老化分支永不触发。")
    lines.append("")
    lines.append("## 二、逐（场景, 比较, 种子）的实测差异")
    lines.append("")
    lines.append("| 场景 | 比较 | 种子 | 决策恒等 | 依据 | 不同列/总列 | 超出 E3b-2 噪声带 | "
                 "最大 |Δ| (指标) | response_mean Δ | queue_max Δ |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in comparisons:
        worst = (f"{_fmt(item['worst_delta'])} ({item['worst_column']})"
                 if item["worst_column"] else "—")
        lines.append(
            f"| {item['scenario']} | {item['left']} vs {item['right']} | {item['seed']} | "
            f"{'是' if item['provably_identical'] else '否'} | {item['reason']} | "
            f"{item['differing_columns']}/{item['columns']} | "
            f"{item['resolvable_vs_repeat_band']} | {worst} | "
            f"{_fmt(item['key_deltas'].get('response_mean'))} | "
            f"{_fmt(item['key_deltas'].get('queue_max'), 1)} |"
        )
    lines.append("")
    identical_count = sum(1 for item in comparisons if item["provably_identical"])
    lines.append(f"- 决策恒等的比较 {identical_count} / {len(comparisons)} 个；"
                 f"其中「不同列 = 0」的比较 "
                 f"{sum(1 for item in comparisons if item['provably_identical'] and item['differing_columns'] == 0)}"
                 f" 个。")
    lines.append("")
    lines.append("## 三、恒等对噪声 I(m) 与 E3b-2 噪声带 N(m)")
    lines.append("")
    lines.append("`I(m)` = 全部**决策恒等**比较中 `|Δ|` 的最大值；`N(m)` = E3b-2 重复运行的极差。")
    lines.append("")
    lines.append("| 指标 | I(m) | 中位 |Δ| | 超出 N(m) 的比较数 | 取最大值处 | N(m) | I(m) > N(m) |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    exceed = 0
    for column in metrics:
        entry = archive_band[column]
        band = bands[column]["abs"]
        flag = entry["abs"] > band
        exceed += 1 if flag else 0
        lines.append(f"| {column} | {_fmt(entry['abs'], 4)} | {_fmt(entry['median'], 4)} | "
                     f"{entry['exceed']} / {entry['n']} | {entry['at']} | "
                     f"{_fmt(band, 4)} | {'是' if flag else '否'} |")
    lines.append("")
    lines.append(f"- 决策恒等的比较值共 {total_values} 个，其中 **{total_exceed} 个**"
                 f"（{total_exceed / total_values * 100:.1f}%）超出 E3b-2 噪声带；"
                 f"`I(m) > N(m)` 的指标 {exceed} / {len(metrics)} 个。"
                 "因此 E3b-2 的噪声带低估了 E3 框架的噪声尾，"
                 "「超出噪声带」不得读作策略效应。")
    lines.append("")
    (REPEAT / "identity_noise.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[identity-noise] metrics={len(metrics)} comparisons={len(comparisons)} "
          f"identical={identical_count}")
    for item in comparisons:
        print(f"[identity-noise] {item['scenario']} {item['left']} vs {item['right']} "
              f"seed{item['seed']}: identical={item['provably_identical']} "
              f"differing={item['differing_columns']}/{item['columns']} "
              f"resolvable={item['resolvable_vs_repeat_band']}")
    print(f"[identity-noise] I(m) > N(m): {exceed}/{len(metrics)}")
    print(f"[identity-noise] identical values {total_values}, "
          f"exceeding repeat band {total_exceed}")
    print(f"[identity-noise] wrote {REPEAT / 'identity_noise.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
