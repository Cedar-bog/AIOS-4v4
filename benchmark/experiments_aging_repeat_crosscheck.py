"""补充诊断 E：同一 (场景, 种子, 条件) 在 E3 归档、E3b-2 重复、E3b-3 重复之间的差异。

**事后补充诊断，只读，未预注册。** 不发起任何运行，只读三份已归档的结果：

- `docs-4v4/results-v2/aging/raw_runs.csv`（E3 归档，每个 (种子, 条件) 1 次）
- `docs-4v4/results-v2/aging-repeat/raw_runs.csv`（E3b-2，`shortest` / `ratio_inf` 各 3 次）
- `docs-4v4/results-v2/aging-fidelity/summary.json`（E3b-3，`fifo` / `shortest` 各 1 次）

用途：E3b-2 的噪声带 `N(m)` 只在 `shortest` / `ratio_inf` 上测得，E3b-3 意外提供了
`fifo` 的第二个独立样本。这里把同一配置下的所有独立运行放在一起，报告它们的极差，
并与 `N(m)` 比较——若某条件的极差超过 `N(m)`，说明噪声带不能跨条件外推。

产物：`docs-4v4/results-v2/aging-fidelity/repeat_crosscheck.{json,md}`。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence

from .experiments_aging_noise_rejudge import load_bands

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs-4v4" / "results-v2"
E3_RAW = RESULTS / "aging" / "raw_runs.csv"
E3B2_RAW = RESULTS / "aging-repeat" / "raw_runs.csv"
E3B3_SUMMARY = RESULTS / "aging-fidelity" / "summary.json"
OUT_ROOT = RESULTS / "aging-fidelity"

SCENARIO = "v2_continuous_overload"
METRIC = "response_mean"


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _float(value: Optional[str]) -> Optional[float]:
    if value is None or value == "":
        return None
    return float(value)


def main() -> int:
    e3_rows = _read_csv(E3_RAW)
    e3b2_rows = _read_csv(E3B2_RAW)
    e3b3 = json.loads(E3B3_SUMMARY.read_text(encoding="utf-8"))
    bands, _ = load_bands()
    band = bands[METRIC]["abs"]

    samples: Dict[tuple, List[Dict[str, Any]]] = {}

    for row in e3_rows:
        if row["scenario"] != SCENARIO:
            continue
        value = _float(row.get(METRIC))
        if value is None:
            continue
        samples.setdefault((int(row["seed"]), row["label"]), []).append(
            {"source": "E3", "detail": "seed", "value": value}
        )

    for row in e3b2_rows:
        if row["scenario"] != SCENARIO:
            continue
        value = _float(row.get(METRIC))
        if value is None:
            continue
        samples.setdefault((int(row["seed"]), row["label"]), []).append(
            {"source": "E3b-2", "detail": f"rep{row.get('rep')}", "value": value}
        )

    for run in e3b3["runs"]:
        value = run.get("response_mean")
        if value is None:
            continue
        samples.setdefault((int(run["seed"]), run["label"]), []).append(
            {"source": "E3b-3", "detail": f"order{run['order']}", "value": float(value)}
        )

    entries: List[Dict[str, Any]] = []
    for (seed, label), items in sorted(samples.items()):
        if len(items) < 2:
            continue
        values = [item["value"] for item in items]
        low, high = min(values), max(values)
        spread = high - low
        entries.append({
            "seed": seed,
            "label": label,
            "runs": len(items),
            "sources": [f"{item['source']}/{item['detail']}" for item in items],
            "values": [round(value, 3) for value in values],
            "min": round(low, 3),
            "max": round(high, 3),
            "spread": round(spread, 3),
            "mean": round(fmean(values), 3),
            "band_N": band,
            "exceeds_band": spread > band,
            "band_measured_on_this_label": label in ("shortest", "ratio_inf"),
        })

    payload = {
        "scenario": SCENARIO,
        "metric": METRIC,
        "band_N": band,
        "band_source": "E3b-2（仅 shortest / ratio_inf，3 次重复的极差最大值）",
        "entries": entries,
    }
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUT_ROOT / "repeat_crosscheck.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines: List[str] = []
    lines.append("# 补充诊断 E：同一配置的跨归档重复差异（只读、事后；2026-12-23）")
    lines.append("")
    lines.append("**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_repeat_crosscheck.py`。"
                 "不发起任何运行，只读 E3 归档、E3b-2 重复与 E3b-3 重复。")
    lines.append("")
    lines.append(f"指标 `{METRIC}`，场景 `{SCENARIO}`；`N(m) = {band:.3f}` 取自 E3b-2"
                 "（只在 `shortest` / `ratio_inf` 上测得）。")
    lines.append("")
    lines.append("| 种子 | 条件 | 独立运行数 | 各次取值 | 极差 | 均值 | N(m) | 极差 > N(m) | N(m) 实测于本条件 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for entry in entries:
        values = " / ".join(f"{value:.3f}" for value in entry["values"])
        lines.append(
            f"| {entry['seed']} | {entry['label']} | {entry['runs']} | {values} | "
            f"{entry['spread']:.3f} | {entry['mean']:.3f} | {entry['band_N']:.3f} | "
            f"{'是' if entry['exceeds_band'] else '否'} | "
            f"{'是' if entry['band_measured_on_this_label'] else '否（外推）'} |"
        )
    lines.append("")
    exceeding = [entry for entry in entries if entry["exceeds_band"]]
    lines.append(f"- 极差超过 `N(m)` 的 (种子, 条件) 共 **{len(exceeding)}** / {len(entries)} 个："
                 + ("、".join(f"{item['label']}/seed{item['seed']}" for item in exceeding) or "无")
                 + "。")
    lines.append("- 极差超过 `N(m)` **不是**策略效应：这些运行用的是同一份场景、同一份标定、"
                 "同一个策略与同一个种子，差异只可能来自框架的墙钟执行。")
    lines.append("- 因此 E3b-2 的噪声带**不能跨条件外推**；在 `N(m)` 未实测的条件下，"
                 "任何「超出噪声带」的判定都必须先补测该条件的重复运行。")
    lines.append("")
    (OUT_ROOT / "repeat_crosscheck.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[crosscheck] entries={len(entries)} band_N={band:.3f}")
    for entry in entries:
        print(f"[crosscheck] {entry['label']}/seed{entry['seed']}: runs={entry['runs']} "
              f"spread={entry['spread']:.3f} exceeds={entry['exceeds_band']}")
    print(f"[crosscheck] wrote {OUT_ROOT / 'repeat_crosscheck.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
