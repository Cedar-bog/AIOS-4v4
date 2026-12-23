"""E3k：long_heavy 三次会话（S1/S2/S3）的逐单元稳定性清点（预注册见 PREREG_v2.md §E3k）。

**只读事后分析，不发起任何运行，不修改任何既有归档。**
数据源：S1 / S2 / S3 的 `runs.csv`（种子 0–2）与 E3g 归档
`aging-replay-noise-e3f/raw_runs.csv` 中 `variant == "N0"` 的行（种子 0–2，仅量 5）。
产物写到 `docs-4v4/results-v2/aging-long-heavy-sessions/`。

主量 `response_mean`；`d(A, B) = |x_A - x_B| / x_B`，B 为参考会话，
会话对固定为 (S2,S1)、(S3,S1)、(S3,S2)；对称口径 `d_sym` 只作敏感性记录。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
S3_RUNS = Path("docs-4v4/results-v2/aging-arrival-3/runs.csv")
MODEL_RAW = Path("docs-4v4/results-v2/aging-replay-noise-e3f/raw_runs.csv")
OUT_ROOT = Path("docs-4v4/results-v2/aging-long-heavy-sessions")

SCENARIO = "v2_continuous_long_heavy"
SEEDS = (0, 1, 2)
PAIRS = (("S2", "S1"), ("S3", "S1"), ("S3", "S2"))
MODEL_PAIRS = (("N0", "S1"), ("N0", "S2"), ("N0", "S3"))
THRESH_UNSTABLE = 0.10
THRESH_CELLS = 4
AUX_FIELDS = ("queue_mean", "idle_ratio", "waiting_ms", "arrival_dev_max_ms", "drift_ms_per_100")


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _p90(values: Sequence[float]) -> Optional[float]:
    """线性插值分位数（inclusive），values 需已排序。"""
    if not values:
        return None
    if len(values) == 1:
        return values[0]
    pos = 0.9 * (len(values) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(values) - 1)
    frac = pos - lo
    return values[lo] * (1.0 - frac) + values[hi] * frac


def _read_runs(path: Path, variant: Optional[str] = None) -> Dict[Tuple[str, int], Dict[str, Any]]:
    cells: Dict[Tuple[str, int], Dict[str, Any]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("scenario") != SCENARIO:
                continue
            if variant is not None and row.get("variant") != variant:
                continue
            seed = int(row["seed"])
            if seed not in SEEDS:
                continue
            value = _f(row.get("response_mean"))
            if value is None:
                continue
            record: Dict[str, Any] = {"response_mean": value}
            for field in AUX_FIELDS:
                record[field] = _f(row.get(field))
            cells[(row["label"], seed)] = record
    return cells


def _d(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or b == 0:
        return None
    return abs(a - b) / b


def _d_sym(a: Optional[float], b: Optional[float]) -> Optional[float]:
    if a is None or b is None or (a + b) == 0:
        return None
    return abs(a - b) / ((a + b) / 2.0)


def _dist(values: Sequence[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {"n": 0, "mean": None, "median": None, "p90": None, "max": None}
    ordered = sorted(values)
    return {"n": len(ordered), "mean": round(fmean(ordered), 6),
            "median": round(median(ordered), 6), "p90": round(_p90(ordered), 6),
            "max": round(ordered[-1], 6)}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    frames = {
        "S1": _read_runs(S1_RUNS),
        "S2": _read_runs(S2_RUNS),
        "S3": _read_runs(S3_RUNS),
        "N0": _read_runs(MODEL_RAW, variant="N0"),
    }
    labels = sorted({label for label, _ in frames["S3"]})
    cells = [(label, seed) for label in labels for seed in SEEDS]

    missing = {name: [f"{label}/seed{seed}" for label, seed in cells if (label, seed) not in frame]
               for name, frame in frames.items()}
    missing = {name: keys for name, keys in missing.items() if keys}
    if missing:
        print(f"[e3k] 缺少单元 {missing}")
        return 1

    # 量 1：逐单元偏差
    per_cell: List[Dict[str, Any]] = []
    pair_values: Dict[str, List[float]] = {f"{a}-{b}": [] for a, b in PAIRS}
    pair_sym: Dict[str, List[float]] = {f"{a}-{b}": [] for a, b in PAIRS}
    by_label: Dict[str, Dict[str, List[float]]] = {label: {f"{a}-{b}": [] for a, b in PAIRS}
                                               for label in labels}
    by_seed: Dict[int, Dict[str, List[float]]] = {seed: {f"{a}-{b}": [] for a, b in PAIRS}
                                                  for seed in SEEDS}
    for label, seed in cells:
        values = {name: frames[name][(label, seed)]["response_mean"] for name in ("S1", "S2", "S3")}
        row: Dict[str, Any] = {"label": label, "seed": seed, **values, "d": {}, "d_sym": {}}
        for a, b in PAIRS:
            key = f"{a}-{b}"
            d = _d(values[a], values[b])
            ds = _d_sym(values[a], values[b])
            row["d"][key] = None if d is None else round(d, 6)
            row["d_sym"][key] = None if ds is None else round(ds, 6)
            if d is not None:
                pair_values[key].append(d)
                by_label[label][key].append(d)
                by_seed[seed][key].append(d)
            if ds is not None:
                pair_sym[key].append(ds)
        per_cell.append(row)

    # 量 2：分布与清单
    dist = {key: _dist(values) for key, values in pair_values.items()}
    dist_sym = {key: _dist(values) for key, values in pair_sym.items()}
    flagged = [row for row in per_cell
               if any(v is not None and v > THRESH_UNSTABLE for v in row["d"].values())]
    n_flagged = {key: sum(1 for row in per_cell
                          if row["d"][key] is not None and row["d"][key] > THRESH_UNSTABLE)
                 for key in pair_values}

    # 量 3 / 量 4：按条件、按种子汇总
    label_means = {label: {key: (round(fmean(vals), 6) if vals else None)
                           for key, vals in by_label[label].items()} for label in labels}
    seed_means = {seed: {key: (round(fmean(vals), 6) if vals else None)
                         for key, vals in by_seed[seed].items()} for seed in SEEDS}
    label_max = {label: max([v for v in label_means[label].values() if v is not None], default=None)
                 for label in labels}
    seed_max = {seed: max([v for v in seed_means[seed].values() if v is not None], default=None)
                for seed in SEEDS}
    label_sorted = sorted((label for label in labels if label_max[label] is not None),
                          key=lambda label: -label_max[label])
    h_k2_max = max((v for v in label_max.values() if v is not None), default=None)
    h_k3_max = max((v for v in seed_max.values() if v is not None), default=None)

    # 量 5：模型侧（探索性）
    model_rows: List[Dict[str, Any]] = []
    model_values: Dict[str, List[float]] = {f"{a}-{b}": [] for a, b in MODEL_PAIRS}
    for label, seed in cells:
        n0 = frames["N0"][(label, seed)]["response_mean"]
        for a, b in MODEL_PAIRS:
            key = f"{a}-{b}"
            d = _d(n0, frames[b][(label, seed)]["response_mean"])
            model_values[key].append(d)
            model_rows.append({"label": label, "seed": seed, "pair": key,
                               "n0": n0, "ref": frames[b][(label, seed)]["response_mean"],
                               "d": None if d is None else round(d, 6)})
    model_dist = {key: _dist(values) for key, values in model_values.items()}
    model_flagged = {key: sum(1 for v in values if v > THRESH_UNSTABLE)
                     for key, values in model_values.items()}

    h_k1 = any(count >= THRESH_CELLS for count in n_flagged.values())
    h_k2 = bool(h_k2_max is not None and h_k2_max > THRESH_UNSTABLE)
    h_k3 = bool(h_k3_max is not None and h_k3_max > THRESH_UNSTABLE)

    aux_records = []
    for row in flagged:
        for name in ("S1", "S2", "S3"):
            record = frames[name][(row["label"], row["seed"])]
            aux_records.append({"label": row["label"], "seed": row["seed"], "session": name,
                                **{field: record[field] for field in AUX_FIELDS}})

    payload = {
        "scope": SCENARIO,
        "seeds": list(SEEDS),
        "labels": labels,
        "n_cells": len(cells),
        "pairs": [f"{a}-{b}" for a, b in PAIRS],
        "threshold_unstable": THRESH_UNSTABLE,
        "threshold_cells": THRESH_CELLS,
        "quantity_1_2_cells": per_cell,
        "quantity_2_distribution": dist,
        "quantity_2_distribution_sym_sensitivity": dist_sym,
        "quantity_2_flagged_cells": flagged,
        "quantity_2_flagged_counts": n_flagged,
        "quantity_2_flagged_auxiliary": aux_records,
        "quantity_3_by_label": label_means,
        "quantity_3_label_max": label_max,
        "quantity_3_label_sorted": label_sorted,
        "quantity_4_by_seed": seed_means,
        "quantity_4_seed_max": seed_max,
        "quantity_5_model_exploratory": {
            "pairs": [f"{a}-{b}" for a, b in MODEL_PAIRS],
            "distribution": model_dist,
            "n_flagged": model_flagged,
            "cells": model_rows,
            "note": "探索性；模型 N0 只有种子 0–2，不得用于任何验证性判定，不得改判 §E3h-post2 的 H-R2。",
        },
        "hypotheses": {
            "H-K1": {"type": "验证性", "threshold_cells": THRESH_CELLS,
                     "n_flagged": n_flagged, "passed": h_k1},
            "H-K2": {"type": "验证性", "threshold": THRESH_UNSTABLE,
                     "max_label_mean_d": h_k2_max, "passed": h_k2},
            "H-K3": {"type": "验证性", "threshold": THRESH_UNSTABLE,
                     "max_seed_mean_d": h_k3_max, "passed": h_k3},
            "H-K4": {"type": "探索性", "note": "量 2 清单与量 5 模型侧数字；只记录，不判定"},
        },
        "reading_note": "H-K2 / H-K3 取三对会话全部（条件 × 会话对）与（种子 × 会话对）均值中的最大值；"
                        "逐对数值同时列出。",
        "unchanged": "§E3h-post2 的 H-R1 成立、H-R2 不成立原样保留；"
                     "§E3h-post3、§E3i、§E3j 的数字原样保留。",
    }
    (out_root / "long_heavy_sessions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3k：long_heavy 三次会话（S1/S2/S3）的逐单元稳定性清点（预注册、只读）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3k（写于本节任何计算之前；"
                 "**披露**：本节动机来自 §E3j 数据的查看结果，不是盲设计）；"
                 "脚本 `benchmark/diagnostics_e3k_long_heavy_sessions.py`。")
    lines.append("**只读事后分析，不发起任何运行，不修改任何既有归档。**")
    lines.append("**本节不改变 §E3h-post2 的任何结论：H-R1 成立、H-R2 不成立原样保留；"
                 "§E3h-post3、§E3i、§E3j 的数字原样保留。**")
    lines.append("")
    lines.append("## 〇、覆盖")
    lines.append("")
    lines.append(f"- 单元 `(label, seed)`：{len(labels)} 个条件 × {len(SEEDS)} 个种子 = **{len(cells)}** 个；"
                 "S1 / S2 / S3 / 模型 N0 在这 36 个单元上全部齐全。")
    lines.append(f"- 不稳定阈值 `d > {THRESH_UNSTABLE}`（沿用 §E3h 的 H-P4）；"
                 f"`d(A,B) = |x_A − x_B| / x_B`，B 为参考会话。")
    lines.append("- 辅助记录字段按 §E3k 的实现前补记取 `queue_mean`、`idle_ratio`、`waiting_ms`、"
                 "`arrival_dev_max_ms`、`drift_ms_per_100`。")
    lines.append("")
    lines.append("## 一、量 1/2：逐对会话偏差分布")
    lines.append("")
    lines.append("| 会话对 | n | mean | median | p90 | max | d > 0.10 的单元数 | d_sym median（敏感性） |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for key in pair_values:
        info = dist[key]
        lines.append(f"| {key} | {info['n']} | {_fmt(info['mean'])} | {_fmt(info['median'])} | "
                     f"{_fmt(info['p90'])} | {_fmt(info['max'])} | {n_flagged[key]} | "
                     f"{_fmt(dist_sym[key]['median'])} |")
    lines.append("")
    lines.append("## 二、量 2：`d > 0.10` 的单元清单（完整）")
    lines.append("")
    if not flagged:
        lines.append("无。")
    else:
        lines.append("| 条件 | seed | S1 ms | S2 ms | S3 ms | d(S2,S1) | d(S3,S1) | d(S3,S2) |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in flagged:
            lines.append(f"| {row['label']} | {row['seed']} | {_fmt(row['S1'], 3)} | "
                         f"{_fmt(row['S2'], 3)} | {_fmt(row['S3'], 3)} | "
                         f"{_fmt(row['d']['S2-S1'])} | {_fmt(row['d']['S3-S1'])} | "
                         f"{_fmt(row['d']['S3-S2'])} |")
        lines.append("")
        lines.append("被标记单元的辅助记录：")
        lines.append("")
        lines.append("| 条件 | seed | 会话 | queue_mean | idle_ratio | waiting_ms | "
                     "arrival_dev_max_ms | drift_ms_per_100 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for rec in aux_records:
            lines.append(f"| {rec['label']} | {rec['seed']} | {rec['session']} | "
                         f"{_fmt(rec['queue_mean'], 3)} | {_fmt(rec['idle_ratio'])} | "
                         f"{_fmt(rec['waiting_ms'], 1)} | {_fmt(rec['arrival_dev_max_ms'], 3)} | "
                         f"{_fmt(rec['drift_ms_per_100'])} |")
    lines.append("")
    lines.append("## 三、量 3：按条件汇总（跨 3 个种子的 d 均值）")
    lines.append("")
    lines.append("| 条件 | d(S2,S1) | d(S3,S1) | d(S3,S2) | 最大值 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for label in label_sorted:
        info = label_means[label]
        lines.append(f"| {label} | {_fmt(info['S2-S1'])} | {_fmt(info['S3-S1'])} | "
                     f"{_fmt(info['S3-S2'])} | {_fmt(label_max[label])} |")
    lines.append("")
    lines.append(f"按最大值排序的前 3 个条件：{', '.join(label_sorted[:3])}。")
    lines.append("")
    lines.append("## 四、量 4：按种子汇总（跨 12 个条件的 d 均值）")
    lines.append("")
    lines.append("| seed | d(S2,S1) | d(S3,S1) | d(S3,S2) | 最大值 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for seed in SEEDS:
        info = seed_means[seed]
        lines.append(f"| {seed} | {_fmt(info['S2-S1'])} | {_fmt(info['S3-S1'])} | "
                     f"{_fmt(info['S3-S2'])} | {_fmt(seed_max[seed])} |")
    lines.append("")
    lines.append("## 五、判据")
    lines.append("")
    lines.append(f"- **H-K1（验证性）**：任一对会话 `d > {THRESH_UNSTABLE}` 的单元数 ≥ {THRESH_CELLS} → "
                 f"**{'成立（long_heavy 存在会话级不可复现单元）' if h_k1 else '不成立（三次会话逐单元可复现）'}**；"
                 f"实际 {n_flagged}。")
    lines.append(f"- **H-K2（验证性）**：条件平均 `d` 的最大值 ≤ {THRESH_UNSTABLE} → 不稳定不是条件特异的；"
                 f"**{'成立（存在条件特异的不稳定）' if h_k2 else '不成立（不是条件特异）'}**；"
                 f"最大值 {_fmt(h_k2_max)}。")
    lines.append(f"- **H-K3（验证性）**：种子平均 `d` 的最大值 ≤ {THRESH_UNSTABLE} → 不稳定不是种子特异的；"
                 f"**{'成立（存在种子特异的不稳定）' if h_k3 else '不成立（不是种子特异）'}**；"
                 f"最大值 {_fmt(h_k3_max)}。")
    lines.append("- **H-K4（探索性）**：量 2 清单与量 5；只记录，不判定。")
    lines.append("")
    lines.append("## 六、量 5：模型侧（探索性，不得用于任何验证性判定）")
    lines.append("")
    lines.append("| 会话对 | n | mean | median | p90 | max | d > 0.10 的单元数 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for key in model_values:
        info = model_dist[key]
        lines.append(f"| {key} | {info['n']} | {_fmt(info['mean'])} | {_fmt(info['median'])} | "
                     f"{_fmt(info['p90'])} | {_fmt(info['max'])} | {model_flagged[key]} |")
    lines.append("")
    lines.append("**模型 N0 只有种子 0–2；本表不得用来把 §E3h-post2 的 H-R2 改判为成立。**")
    lines.append("")
    lines.append("## 七、全部 36 个单元")
    lines.append("")
    lines.append("| 条件 | seed | S1 ms | S2 ms | S3 ms | d(S2,S1) | d(S3,S1) | d(S3,S2) |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in per_cell:
        lines.append(f"| {row['label']} | {row['seed']} | {_fmt(row['S1'], 3)} | "
                     f"{_fmt(row['S2'], 3)} | {_fmt(row['S3'], 3)} | "
                     f"{_fmt(row['d']['S2-S1'])} | {_fmt(row['d']['S3-S1'])} | "
                     f"{_fmt(row['d']['S3-S2'])} |")
    lines.append("")
    lines.append("## 八、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3k_long_heavy_sessions 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3k_long_heavy_sessions_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 九、局限")
    lines.append("")
    lines.append("- `d > 0.10` 是粗筛，不是显著性检验。")
    lines.append("- S1 / S2 / S3 是同一台机器上的三次会话，不构成跨机器参照；"
                 "本节不解释会话间差异的成因。")
    lines.append("- 模型侧只有种子 0–2，且只在量 5 出现。")
    lines.append("")
    (out_root / "long_heavy_sessions.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[e3k] flagged per pair={n_flagged} H-K1={h_k1}")
    print(f"[e3k] max label mean d={h_k2_max} H-K2={h_k2}")
    print(f"[e3k] max seed mean d={h_k3_max} H-K3={h_k3}")
    for key in model_values:
        print(f"[e3k] model {key} mean={model_dist[key]['mean']} "
              f"median={model_dist[key]['median']} flagged={model_flagged[key]}")
    print(f"[e3k] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
