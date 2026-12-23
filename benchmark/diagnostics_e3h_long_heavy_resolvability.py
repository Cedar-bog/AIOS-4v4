"""E3h-post3：long_heavy 的 H-R2 不成立，是「模型失真」还是「参照本身不可分辨」（预注册见 PREREG_v2.md §E3h-post3）。

**只读事后分析，全部探索性。** 读取 E3 归档、S1、S2 与 E3g 归档的 `N0`；
产物写到 `docs-4v4/results-v2/aging-long-heavy-resolvability/`；
不改写任何既有归档与脚本，不发起任何运行，不修改 §E3h-post2 的任何结论。
"""

from __future__ import annotations

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import fmean, median, pstdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

MODEL_RAW = Path("docs-4v4/results-v2/aging-replay-noise-e3f/raw_runs.csv")
E3_RAW = Path("docs-4v4/results-v2/aging/raw_runs.csv")
S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
OUT_ROOT = Path("docs-4v4/results-v2/aging-long-heavy-resolvability")

SCENARIO = "v2_continuous_long_heavy"
EXCLUDED_LABEL = "ratio_4"
THRESH_SPEARMAN = 0.9


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _quantile(values: Sequence[float], q: float) -> Optional[float]:
    ordered = sorted(values)
    if not ordered:
        return None
    if len(ordered) == 1:
        return ordered[0]
    pos = q * (len(ordered) - 1)
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    frac = pos - low
    return ordered[low] * (1.0 - frac) + ordered[high] * frac


def _ranks(values: Sequence[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _spearman(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    if len(a) != len(b) or len(a) < 2:
        return None
    ra, rb = _ranks(a), _ranks(b)
    ma, mb = fmean(ra), fmean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    da = sum((x - ma) ** 2 for x in ra)
    db = sum((y - mb) ** 2 for y in rb)
    if da == 0 or db == 0:
        return None
    return num / ((da * db) ** 0.5)


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _read_cells(path: Path, variant: Optional[str] = None) -> Dict[Tuple[str, str], Dict[int, float]]:
    cells: Dict[Tuple[str, str], Dict[int, float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("scenario") != SCENARIO:
                continue
            if variant is not None and row.get("variant") != variant:
                continue
            value = _f(row.get("response_mean"))
            if value is None:
                continue
            key = (row["scenario"], row["label"])
            cells.setdefault(key, {})[int(row["seed"])] = value
    return cells


def _spread(values: Sequence[float]) -> Dict[str, Optional[float]]:
    if not values:
        return {"n": 0, "median": None, "range_over_median": None, "iqr_over_median": None}
    med = median(values)
    q25 = _quantile(values, 0.25)
    q75 = _quantile(values, 0.75)
    return {
        "n": len(values),
        "median": round(med, 6),
        "range_over_median": None if not med else round((max(values) - min(values)) / med, 6),
        "iqr_over_median": None if not med or q25 is None or q75 is None else round((q75 - q25) / med, 6),
    }


def _condition_stats(cells: Dict[Tuple[str, str], Dict[int, float]],
                     labels: Sequence[str]) -> Dict[str, Dict[str, Optional[float]]]:
    stats: Dict[str, Dict[str, Optional[float]]] = {}
    for label in labels:
        per_seed = cells.get((SCENARIO, label), {})
        values = [per_seed[seed] for seed in sorted(per_seed)]
        if not values:
            stats[label] = {"n_seeds": 0, "mean": None, "sd": None, "cv": None}
            continue
        mean = fmean(values)
        sd = pstdev(values) if len(values) > 1 else 0.0
        stats[label] = {
            "n_seeds": len(values),
            "mean": round(mean, 6),
            "sd": round(sd, 6),
            "cv": None if not mean else round(sd / mean, 6),
        }
    return stats


def _indistinguishable_pairs(stats: Dict[str, Dict[str, Optional[float]]],
                             labels: Sequence[str]) -> Dict[str, Any]:
    total = 0
    indist = 0
    details: List[Dict[str, Any]] = []
    for left, right in combinations(labels, 2):
        a, b = stats[left], stats[right]
        if a["mean"] is None or b["mean"] is None or a["sd"] is None or b["sd"] is None:
            continue
        total += 1
        sd_pooled = ((a["sd"] ** 2 + b["sd"] ** 2) / 2.0) ** 0.5
        threshold = (2.0 ** 0.5) * sd_pooled
        gap = abs(a["mean"] - b["mean"])
        flag = gap < threshold
        if flag:
            indist += 1
        details.append({
            "left": left,
            "right": right,
            "gap_ms": round(gap, 6),
            "threshold_ms": round(threshold, 6),
            "indistinguishable": bool(flag),
        })
    return {
        "n_pairs": total,
        "n_indistinguishable": indist,
        "share_indistinguishable": None if not total else round(indist / total, 6),
        "pairs": details,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    frames = {
        "e3": _read_cells(E3_RAW),
        "s1": _read_cells(S1_RUNS),
        "s2": _read_cells(S2_RUNS),
        "n0": _read_cells(MODEL_RAW, variant="N0"),
    }

    labels = sorted({key[1] for key in frames["n0"]})
    missing = [label for label in labels
               if any((SCENARIO, label) not in frames[name] for name in frames)]
    if missing:
        print(f"[resolv] 缺少条件 {missing}")
        return 1

    stats = {name: _condition_stats(frame, labels) for name, frame in frames.items()}
    means = {name: [stats[name][label]["mean"] for label in labels] for name in stats}

    rho_s1_s2 = _spearman(means["s1"], means["s2"])
    rho_e3_s1 = _spearman(means["e3"], means["s1"])
    rho_e3_s2 = _spearman(means["e3"], means["s2"])
    rho_n0_s1 = _spearman(means["n0"], means["s1"])
    rho_n0_s2 = _spearman(means["n0"], means["s2"])

    h_s1_supports_r_b = bool(rho_s1_s2 is not None and rho_s1_s2 <= THRESH_SPEARMAN)

    kept = [label for label in labels if label != EXCLUDED_LABEL]
    rho_n0_s1_ex = _spearman([stats["n0"][label]["mean"] for label in kept],
                             [stats["s1"][label]["mean"] for label in kept])
    rho_n0_s2_ex = _spearman([stats["n0"][label]["mean"] for label in kept],
                             [stats["s2"][label]["mean"] for label in kept])
    rho_s1_s2_ex = _spearman([stats["s1"][label]["mean"] for label in kept],
                             [stats["s2"][label]["mean"] for label in kept])

    spreads = {name: _spread(means[name]) for name in means}
    pair_s1 = _indistinguishable_pairs(stats["s1"], labels)
    pair_s2 = _indistinguishable_pairs(stats["s2"], labels)

    cvs = {name: [stats[name][label]["cv"] for label in labels
                  if stats[name][label]["cv"] is not None] for name in stats}

    payload = {
        "scope": SCENARIO,
        "labels": labels,
        "quantity_1_reference_consistency": {
            "spearman_s1_s2": rho_s1_s2,
            "spearman_e3_s1": rho_e3_s1,
            "spearman_e3_s2": rho_e3_s2,
            "spearman_n0_s1": rho_n0_s1,
            "spearman_n0_s2": rho_n0_s2,
        },
        "quantity_2_spread": spreads,
        "quantity_3_cv": {
            "per_condition": {name: {label: stats[name][label]["cv"] for label in labels}
                              for name in stats},
            "median_cv": {name: (round(median(values), 6) if values else None)
                          for name, values in cvs.items()},
            "note": "每个条件只有 3 个种子，CV 自由度为 2，只能作粗估。",
        },
        "quantity_4_indistinguishable_pairs": {
            "s1": {key: value for key, value in pair_s1.items() if key != "pairs"},
            "s2": {key: value for key, value in pair_s2.items() if key != "pairs"},
            "s1_pairs": pair_s1["pairs"],
            "s2_pairs": pair_s2["pairs"],
            "note": "粗筛，不是显著性检验。",
        },
        "quantity_5_excluding_ratio_4": {
            "excluded": EXCLUDED_LABEL,
            "n_labels": len(kept),
            "spearman_n0_s1": rho_n0_s1_ex,
            "spearman_n0_s2": rho_n0_s2_ex,
            "spearman_s1_s2": rho_s1_s2_ex,
            "note": "敏感性分析，不是排除异常值。",
        },
        "hypotheses": {
            "H-S1": {"type": "探索性", "threshold": THRESH_SPEARMAN,
                     "spearman_s1_s2": rho_s1_s2,
                     "supports_reading": "R-b" if h_s1_supports_r_b else "R-a 至少部分成立",
                     "passed": h_s1_supports_r_b},
            "H-S2": {"type": "探索性", "note": "只记录，不判定"},
            "H-S3": {"type": "探索性", "note": "只记录，不判定"},
        },
        "unchanged": "§E3h-post2 的 H-R1 成立、H-R2 不成立原样保留；本节不改判。",
    }
    (out_root / "long_heavy_resolvability.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3h-post3：long_heavy 的 H-R2 不成立，是「模型失真」还是「参照本身不可分辨」（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3h-post3（写于本分析运行之前）；脚本 "
                 "`benchmark/diagnostics_e3h_long_heavy_resolvability.py`。")
    lines.append("**只读事后分析，全部探索性；不修改任何既有归档与脚本，不发起任何运行。**")
    lines.append("**本节不改变 §E3h-post2 的任何结论：H-R1 成立、H-R2 不成立原样保留。**")
    lines.append("")
    lines.append("## 一、量 1：参照自洽与秩相关")
    lines.append("")
    lines.append("| 量 | 值 |")
    lines.append("| --- | --- |")
    lines.append(f"| `Spearman(S1, S2)` | {_fmt(rho_s1_s2)} |")
    lines.append(f"| `Spearman(E3, S1)` | {_fmt(rho_e3_s1)} |")
    lines.append(f"| `Spearman(E3, S2)` | {_fmt(rho_e3_s2)} |")
    lines.append(f"| `Spearman(N0, S1)` | {_fmt(rho_n0_s1)} |")
    lines.append(f"| `Spearman(N0, S2)` | {_fmt(rho_n0_s2)} |")
    lines.append("")
    lines.append(f"- **H-S1（探索性，带判定）**：`Spearman(S1, S2)` ≤ {THRESH_SPEARMAN} → "
                 f"**{'成立（支持 R-b：参照自身达不到 0.9）' if h_s1_supports_r_b else '不成立（参照自洽性不能解释 H-R2，R-a 至少部分成立）'}**。")
    lines.append("")
    lines.append("## 二、量 2：条件间 spread（12 个条件均值）")
    lines.append("")
    lines.append("| 参照 | n | 中位 ms | (max−min)/median | (p75−p25)/median |")
    lines.append("| --- | --- | --- | --- | --- |")
    for name in ("e3", "s1", "s2", "n0"):
        info = spreads[name]
        lines.append(f"| {name} | {info['n']} | {_fmt(info['median'], 3)} | "
                     f"{_fmt(info['range_over_median'])} | {_fmt(info['iqr_over_median'])} |")
    lines.append("")
    lines.append("**只记录，不判定。**")
    lines.append("")
    lines.append("## 三、量 3：条件内跨种子 CV（每个条件 3 个种子，自由度 2，只能作粗估）")
    lines.append("")
    lines.append("| 条件 | E3 | S1 | S2 | N0 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for label in labels:
        cells_line = [stats[name][label]["cv"] for name in ("e3", "s1", "s2", "n0")]
        lines.append(f"| {label} | " + " | ".join(_fmt(value) for value in cells_line) + " |")
    lines.append("")
    lines.append("| 参照 | CV 中位 |")
    lines.append("| --- | --- |")
    for name in ("e3", "s1", "s2", "n0"):
        lines.append(f"| {name} | {_fmt(payload['quantity_3_cv']['median_cv'][name])} |")
    lines.append("")
    lines.append("**只记录，不判定。**")
    lines.append("")
    lines.append("## 四、量 4：不可分辨对（66 对；`|Δ均值| < √2 · sd_pooled`）")
    lines.append("")
    lines.append("| 参照 | 总对数 | 不可分辨对 | 占比 |")
    lines.append("| --- | --- | --- | --- |")
    for name, pairs in (("S1", pair_s1), ("S2", pair_s2)):
        lines.append(f"| {name} | {pairs['n_pairs']} | {pairs['n_indistinguishable']} | "
                     f"{_fmt(pairs['share_indistinguishable'])} |")
    lines.append("")
    lines.append("**粗筛，不是显著性检验；只记录，不判定。**")
    lines.append("")
    lines.append("## 五、量 5：剔除 `ratio_4` 的敏感性（11 个条件）")
    lines.append("")
    lines.append("| 量 | 全 12 条件 | 剔除 `ratio_4` 后 |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| `Spearman(N0, S1)` | {_fmt(rho_n0_s1)} | {_fmt(rho_n0_s1_ex)} |")
    lines.append(f"| `Spearman(N0, S2)` | {_fmt(rho_n0_s2)} | {_fmt(rho_n0_s2_ex)} |")
    lines.append(f"| `Spearman(S1, S2)` | {_fmt(rho_s1_s2)} | {_fmt(rho_s1_s2_ex)} |")
    lines.append("")
    lines.append("**这是敏感性分析，不是排除异常值；只记录，不判定。**")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3h_long_heavy_resolvability 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3h_long_heavy_resolvability_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- long_heavy 每个条件只有 3 个种子，CV 与 sd_pooled 的自由度为 2，"
                 "量 3 / 量 4 **只能作粗估**，不能当作方差估计或显著性检验。")
    lines.append("- 剔除 `ratio_4` 的选择先于本节计算固定，但它是**看到 H-R4 表之后**才定下的，"
                 "因此量 5 属探索性，不能用来宣称「剔除后模型保真」。")
    lines.append("- S1 与 S2 是同一台机器上的两次会话，不构成跨机器的参照。")
    lines.append("- 本节全部探索性，**不得**用来把 §E3h-post2 的 H-R2 改判为成立。")
    lines.append("")
    (out_root / "long_heavy_resolvability.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[resolv] labels={len(labels)}")
    print(f"[resolv] S1-S2={rho_s1_s2} E3-S1={rho_e3_s1} E3-S2={rho_e3_s2} "
          f"N0-S1={rho_n0_s1} N0-S2={rho_n0_s2}")
    print(f"[resolv] H-S1 supports R-b = {h_s1_supports_r_b}")
    print(f"[resolv] spread range/median: " + " ".join(
        f"{name}={spreads[name]['range_over_median']}" for name in spreads))
    print(f"[resolv] indist pairs S1={pair_s1['n_indistinguishable']}/{pair_s1['n_pairs']} "
          f"S2={pair_s2['n_indistinguishable']}/{pair_s2['n_pairs']}")
    print(f"[resolv] ex ratio_4: N0-S1={rho_n0_s1_ex} N0-S2={rho_n0_s2_ex} S1-S2={rho_s1_s2_ex}")
    print(f"[resolv] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
