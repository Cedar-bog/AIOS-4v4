"""E3i 的只读诊断：long_heavy 在 10 个种子下的条件排序可分辨性（预注册见 PREREG_v2.md §E3i）。

**只读事后分析，不发起任何运行，不修改任何既有归档。**
读取 E3i 的 `aging-arrival-3/runs.csv`（种子 0–9）与 S1 / S2 的 `runs.csv`（种子 0–2）；
产物写到 `docs-4v4/results-v2/aging-long-heavy-seeds/`。

口径说明（写于看到任何 E3i 结果之前）：
- `sd` 一律为**总体标准差**（`pstdev`），与 §E3h-post3 逐字同口径；
  `sd_sample`（样本标准差）只作为敏感性记录，不参与任何判定。
- `se = sd / sqrt(n)`，与 `sd` 用同一个 `sd`。
- 「不可分辨对」是粗筛，不是显著性检验。
"""

from __future__ import annotations

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import fmean, median, pstdev, stdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

S3_RUNS = Path("docs-4v4/results-v2/aging-arrival-3/runs.csv")
S3_SUMMARY = Path("docs-4v4/results-v2/aging-arrival-3/summary.json")
S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
OUT_ROOT = Path("docs-4v4/results-v2/aging-long-heavy-seeds")

SCENARIO = "v2_continuous_long_heavy"
OVERLAP_SEEDS = (0, 1, 2)
EVEN_SEEDS = (0, 2, 4, 6, 8)
ODD_SEEDS = (1, 3, 5, 7, 9)
EXPECTED_RUNS = 120
GATE_REL_DEV = 0.05
THRESH_SPEARMAN = 0.9
THRESH_SHARE = 0.5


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


def _read_cells(path: Path) -> Dict[Tuple[str, str], Dict[int, float]]:
    cells: Dict[Tuple[str, str], Dict[int, float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("scenario") != SCENARIO:
                continue
            value = _f(row.get("response_mean"))
            if value is None:
                continue
            cells.setdefault((row["scenario"], row["label"]), {})[int(row["seed"])] = value
    return cells


def _read_rows(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return [row for row in csv.DictReader(fh) if row.get("scenario") == SCENARIO]


def _condition_stats(cells: Dict[Tuple[str, str], Dict[int, float]],
                     labels: Sequence[str],
                     seeds: Optional[Sequence[int]] = None) -> Dict[str, Dict[str, Optional[float]]]:
    stats: Dict[str, Dict[str, Optional[float]]] = {}
    for label in labels:
        per_seed = cells.get((SCENARIO, label), {})
        chosen = [per_seed[seed] for seed in sorted(per_seed)
                  if seeds is None or seed in seeds]
        if not chosen:
            stats[label] = {"n_seeds": 0, "mean": None, "sd": None, "sd_sample": None,
                            "cv": None, "se": None}
            continue
        mean = fmean(chosen)
        sd = pstdev(chosen) if len(chosen) > 1 else 0.0
        sd_sample = stdev(chosen) if len(chosen) > 1 else 0.0
        stats[label] = {
            "n_seeds": len(chosen),
            "mean": round(mean, 6),
            "sd": round(sd, 6),
            "sd_sample": round(sd_sample, 6),
            "cv": None if not mean else round(sd / mean, 6),
            "se": None if len(chosen) < 2 else round(sd / (len(chosen) ** 0.5), 6),
        }
    return stats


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
        "iqr_over_median": None if not med or q25 is None or q75 is None
        else round((q75 - q25) / med, 6),
    }


def _indistinguishable_pairs(stats: Dict[str, Dict[str, Optional[float]]],
                             labels: Sequence[str],
                             key: str) -> Dict[str, Any]:
    total = 0
    indist = 0
    details: List[Dict[str, Any]] = []
    for left, right in combinations(labels, 2):
        a, b = stats[left], stats[right]
        if a["mean"] is None or b["mean"] is None or a.get(key) is None or b.get(key) is None:
            continue
        total += 1
        pooled = ((a[key] ** 2 + b[key] ** 2) / 2.0) ** 0.5
        threshold = (2.0 ** 0.5) * pooled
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


def _rel_dev(a: Dict[int, float], b: Dict[int, float], seeds: Sequence[int]) -> List[float]:
    out: List[float] = []
    for seed in seeds:
        if seed in a and seed in b and b[seed]:
            out.append(abs(a[seed] - b[seed]) / b[seed])
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out

    if not S3_RUNS.exists():
        print(f"[e3i] 缺少 {S3_RUNS}，本诊断不运行。")
        return 1
    out_root.mkdir(parents=True, exist_ok=True)

    frames = {
        "s3": _read_cells(S3_RUNS),
        "s1": _read_cells(S1_RUNS),
        "s2": _read_cells(S2_RUNS),
    }
    labels = sorted({key[1] for key in frames["s3"]})
    missing = [label for label in labels
               if any((SCENARIO, label) not in frames[name] for name in ("s1", "s2"))]
    if missing:
        print(f"[e3i] 缺少条件 {missing}")
        return 1

    rows = _read_rows(S3_RUNS)
    anomalies = None
    if S3_SUMMARY.exists():
        anomalies = json.loads(S3_SUMMARY.read_text(encoding="utf-8")).get("anomalies")

    gate_g1 = (len(rows) == EXPECTED_RUNS
               and (anomalies is not None and len(anomalies) == 0)
               and all(row.get("requests") == row.get("delivered") for row in rows))

    dev_s3_s1: List[float] = []
    dev_s3_s2: List[float] = []
    for label in labels:
        dev_s3_s1.extend(_rel_dev(frames["s3"][(SCENARIO, label)],
                                  frames["s1"][(SCENARIO, label)], OVERLAP_SEEDS))
        dev_s3_s2.extend(_rel_dev(frames["s3"][(SCENARIO, label)],
                                  frames["s2"][(SCENARIO, label)], OVERLAP_SEEDS))
    median_s3_s1 = median(dev_s3_s1) if dev_s3_s1 else None
    median_s3_s2 = median(dev_s3_s2) if dev_s3_s2 else None
    gate_g0 = bool(median_s3_s1 is not None and median_s3_s1 <= GATE_REL_DEV
                   and median_s3_s2 is not None and median_s3_s2 <= GATE_REL_DEV)

    stats_s3 = _condition_stats(frames["s3"], labels)
    stats_s3_overlap = _condition_stats(frames["s3"], labels, seeds=OVERLAP_SEEDS)
    stats_s1 = _condition_stats(frames["s1"], labels)
    stats_s2 = _condition_stats(frames["s2"], labels)
    stats_even = _condition_stats(frames["s3"], labels, seeds=EVEN_SEEDS)
    stats_odd = _condition_stats(frames["s3"], labels, seeds=ODD_SEEDS)

    means_s3 = [stats_s3[label]["mean"] for label in labels]
    means_s1 = [stats_s1[label]["mean"] for label in labels]
    means_s2 = [stats_s2[label]["mean"] for label in labels]
    means_even = [stats_even[label]["mean"] for label in labels]
    means_odd = [stats_odd[label]["mean"] for label in labels]
    means_s3_overlap = [stats_s3_overlap[label]["mean"] for label in labels]

    rho_split = _spearman(means_even, means_odd)
    rho_s3_s1 = _spearman(means_s3, means_s1)
    rho_s3_s2 = _spearman(means_s3, means_s2)
    rho_s3ov_s1 = _spearman(means_s3_overlap, means_s1)
    rho_s3ov_s2 = _spearman(means_s3_overlap, means_s2)

    pairs_s3_sd = _indistinguishable_pairs(stats_s3, labels, "sd")
    pairs_s3_se = _indistinguishable_pairs(stats_s3, labels, "se")
    pairs_s3_sd_sample = _indistinguishable_pairs(stats_s3, labels, "sd_sample")
    pairs_s1_sd = _indistinguishable_pairs(stats_s1, labels, "sd")
    pairs_s1_se = _indistinguishable_pairs(stats_s1, labels, "se")
    pairs_s2_sd = _indistinguishable_pairs(stats_s2, labels, "sd")
    pairs_s2_se = _indistinguishable_pairs(stats_s2, labels, "se")

    spreads = {
        "s3_n10": _spread(means_s3),
        "s3_n3": _spread(means_s3_overlap),
        "s1_n3": _spread(means_s1),
        "s2_n3": _spread(means_s2),
    }

    cvs = {name: [stats[label]["cv"] for label in labels if stats[label]["cv"] is not None]
           for name, stats in (("s3_n10", stats_s3), ("s1_n3", stats_s1), ("s2_n3", stats_s2))}
    ses = [stats_s3[label]["se"] for label in labels if stats_s3[label]["se"] is not None]

    h_i1 = bool(rho_split is not None and rho_split >= THRESH_SPEARMAN)
    h_i2 = bool(pairs_s3_se["share_indistinguishable"] is not None
                and pairs_s3_se["share_indistinguishable"] <= THRESH_SHARE)

    payload = {
        "scope": SCENARIO,
        "labels": labels,
        "seeds": {"s3": list(range(0, 10)), "overlap": list(OVERLAP_SEEDS),
                  "even": list(EVEN_SEEDS), "odd": list(ODD_SEEDS)},
        "gates": {
            "G-0": {"type": "验证性门", "threshold": GATE_REL_DEV,
                    "median_d_s3_s1": median_s3_s1, "median_d_s3_s2": median_s3_s2,
                    "n_cells": len(dev_s3_s1), "passed": gate_g0},
            "G-1": {"type": "验证性门", "expected_runs": EXPECTED_RUNS, "runs": len(rows),
                    "anomalies": anomalies, "passed": gate_g1},
        },
        "quantity_1_condition_stats": {
            "s3_n10": stats_s3, "s1_n3": stats_s1, "s2_n3": stats_s2,
            "s3_even": stats_even, "s3_odd": stats_odd,
            "median_cv": {name: (round(median(values), 6) if values else None)
                          for name, values in cvs.items()},
            "median_se_s3": round(median(ses), 6) if ses else None,
        },
        "quantity_2_split_half": {
            "spearman_even_odd": rho_split,
            "even_seeds": list(EVEN_SEEDS),
            "odd_seeds": list(ODD_SEEDS),
        },
        "quantity_3_reference_agreement": {
            "spearman_s3n10_s1": rho_s3_s1,
            "spearman_s3n10_s2": rho_s3_s2,
            "spearman_s3n3_s1": rho_s3ov_s1,
            "spearman_s3n3_s2": rho_s3ov_s2,
        },
        "quantity_4_indistinguishable_pairs": {
            "s3_sd": {key: value for key, value in pairs_s3_sd.items() if key != "pairs"},
            "s3_se": {key: value for key, value in pairs_s3_se.items() if key != "pairs"},
            "s3_sd_sample": {key: value for key, value in pairs_s3_sd_sample.items()
                             if key != "pairs"},
            "s1_sd": {key: value for key, value in pairs_s1_sd.items() if key != "pairs"},
            "s1_se": {key: value for key, value in pairs_s1_se.items() if key != "pairs"},
            "s2_sd": {key: value for key, value in pairs_s2_sd.items() if key != "pairs"},
            "s2_se": {key: value for key, value in pairs_s2_se.items() if key != "pairs"},
            "s3_sd_pairs": pairs_s3_sd["pairs"],
            "s3_se_pairs": pairs_s3_se["pairs"],
            "note": "粗筛，不是显著性检验。sd 为总体标准差；se = sd / sqrt(n)。",
        },
        "quantity_5_spread": spreads,
        "hypotheses": {
            "H-I1": {"type": "验证性", "threshold": THRESH_SPEARMAN,
                     "spearman_even_odd": rho_split, "passed": h_i1},
            "H-I2": {"type": "验证性", "threshold": THRESH_SHARE,
                     "share_se_indistinguishable": pairs_s3_se["share_indistinguishable"],
                     "passed": h_i2},
            "H-I3": {"type": "探索性", "note": "量 1 的 CV 中位、量 5 的 spread、量 4 的 sd 口径占比；只记录，不判定"},
            "H-I4": {"type": "探索性", "note": "量 3 的四个 ρ；只记录，不判定"},
        },
        "unchanged": "§E3h-post2 的 H-R1 成立、H-R2 不成立原样保留；本节不重跑模型，不得据此改判。",
    }
    (out_root / "long_heavy_seeds.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3i：long_heavy 在 10 个种子下的条件排序可分辨性（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3i（写于本轮运行之前）；运行脚本 "
                 "`benchmark/experiments_aging_arrival_long_heavy.py`、诊断脚本 "
                 "`benchmark/diagnostics_e3i_long_heavy_seeds.py`。")
    lines.append("**mock 后端实盘框架重跑，不调用真实 API；本诊断只读，不修改任何既有归档。**")
    lines.append("**本节不改变 §E3h-post2 的任何结论：H-R1 成立、H-R2 不成立原样保留；"
                 "本节不重跑模型。**")
    lines.append("")
    lines.append("## 〇、两扇门")
    lines.append("")
    lines.append("| 门 | 内容 | 值 | 结果 |")
    lines.append("| --- | --- | --- | --- |")
    lines.append(f"| G-0 | 种子 0–2 的 36 个单元上 d(S3,S1)、d(S3,S2) 中位 ≤ {GATE_REL_DEV} | "
                 f"{_fmt(median_s3_s1)} / {_fmt(median_s3_s2)} | "
                 f"{'通过' if gate_g0 else '未通过'} |")
    lines.append(f"| G-1 | runs = {EXPECTED_RUNS}、anomalies = 0、delivered == requests | "
                 f"runs={len(rows)}、anomalies={anomalies if anomalies is None else len(anomalies)} | "
                 f"{'通过' if gate_g1 else '未通过'} |")
    lines.append("")
    if not (gate_g0 and gate_g1):
        lines.append("**至少一扇门未通过：按预注册，本节全部结论作废，只保留原始数据。**")
        lines.append("")
    lines.append("## 一、量 1：条件统计（n = 10）")
    lines.append("")
    lines.append("| 条件 | n | mean ms | sd | sd_sample | CV | se |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for label in labels:
        info = stats_s3[label]
        lines.append(f"| {label} | {info['n_seeds']} | {_fmt(info['mean'], 3)} | {_fmt(info['sd'])} | "
                     f"{_fmt(info['sd_sample'])} | {_fmt(info['cv'])} | {_fmt(info['se'])} |")
    lines.append("")
    lines.append("| 参照 | n | CV 中位 |")
    lines.append("| --- | --- | --- |")
    for name in ("s3_n10", "s1_n3", "s2_n3"):
        lines.append(f"| {name} | {'10' if name == 's3_n10' else '3'} | "
                     f"{_fmt(payload['quantity_1_condition_stats']['median_cv'][name])} |")
    lines.append("")
    lines.append(f"S3 的 se 中位：{_fmt(payload['quantity_1_condition_stats']['median_se_s3'])} ms。")
    lines.append("")
    lines.append("## 二、量 2：分半自洽（主判据来源）")
    lines.append("")
    lines.append(f"- 偶数种子 {list(EVEN_SEEDS)} 与奇数种子 {list(ODD_SEEDS)} 的条件均值 Spearman："
                 f"**{_fmt(rho_split)}**。")
    lines.append(f"- **H-I1（验证性）**：分半 Spearman ≥ {THRESH_SPEARMAN} → "
                 f"**{'成立（10 个种子下可分辨，§E3h-post3 的收缩过强）' if h_i1 else '不成立（10 个种子下仍不可分辨）'}**。")
    lines.append("")
    lines.append("## 三、量 3：与既有参照的一致性（探索性，只记录）")
    lines.append("")
    lines.append("| 量 | 值 |")
    lines.append("| --- | --- |")
    lines.append(f"| `Spearman(S3 n=10, S1)` | {_fmt(rho_s3_s1)} |")
    lines.append(f"| `Spearman(S3 n=10, S2)` | {_fmt(rho_s3_s2)} |")
    lines.append(f"| `Spearman(S3 n=3, S1)` | {_fmt(rho_s3ov_s1)} |")
    lines.append(f"| `Spearman(S3 n=3, S2)` | {_fmt(rho_s3ov_s2)} |")
    lines.append("")
    lines.append("（对照：§E3h-post3 的 `Spearman(S1, S2)` = 0.7483。）")
    lines.append("")
    lines.append("## 四、量 4：不可分辨对（66 对）")
    lines.append("")
    lines.append("| 参照 | n | 口径 | 不可分辨对 | 占比 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for name, n, kind, pairs in (
            ("S3", 10, "sd", pairs_s3_sd), ("S3", 10, "se", pairs_s3_se),
            ("S3", 10, "sd_sample", pairs_s3_sd_sample),
            ("S1", 3, "sd", pairs_s1_sd), ("S1", 3, "se", pairs_s1_se),
            ("S2", 3, "sd", pairs_s2_sd), ("S2", 3, "se", pairs_s2_se)):
        lines.append(f"| {name} | {n} | {kind} | {pairs['n_indistinguishable']}/{pairs['n_pairs']} | "
                     f"{_fmt(pairs['share_indistinguishable'])} |")
    lines.append("")
    lines.append(f"- **H-I2（验证性）**：se 口径占比 ≤ {THRESH_SHARE} → "
                 f"**{'成立（n = 10 下条件均值两两可分）' if h_i2 else '不成立'}**。")
    lines.append("- **粗筛，不是显著性检验。** sd 口径与 §E3h-post3 逐字相同；"
                 "se 口径对应「两个条件均值在各自样本量下能否分开」。")
    lines.append("")
    lines.append("## 五、量 5：条件间 spread（探索性，只记录）")
    lines.append("")
    lines.append("| 参照 | n | 中位 ms | (max−min)/median | (p75−p25)/median |")
    lines.append("| --- | --- | --- | --- | --- |")
    for name in ("s3_n10", "s3_n3", "s1_n3", "s2_n3"):
        info = spreads[name]
        lines.append(f"| {name} | {info['n']} | {_fmt(info['median'], 3)} | "
                     f"{_fmt(info['range_over_median'])} | {_fmt(info['iqr_over_median'])} |")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.experiments_aging_arrival_long_heavy 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/aging_arrival_long_heavy_run.log")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3i_long_heavy_seeds 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3i_long_heavy_seeds_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- `sd` 为总体标准差（与 §E3h-post3 同口径）；`sd_sample` 只作敏感性记录，不参与判定。")
    lines.append("- 「不可分辨对」是粗筛，不是显著性检验。")
    lines.append("- 本节只测参照侧，不重跑模型；不得据此把 §E3h-post2 的 H-R2 改判为成立。")
    lines.append("- S1 / S2 / S3 是同一台机器上的三次会话，不构成跨机器参照。")
    lines.append("")
    (out_root / "long_heavy_seeds.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[e3i] G-0={gate_g0} G-1={gate_g1}")
    print(f"[e3i] split-half rho={rho_split} H-I1={h_i1}")
    print(f"[e3i] se-share={pairs_s3_se['share_indistinguishable']} H-I2={h_i2}")
    print(f"[e3i] S3-S1={rho_s3_s1} S3-S2={rho_s3_s2} "
          f"S3n3-S1={rho_s3ov_s1} S3n3-S2={rho_s3ov_s2}")
    print(f"[e3i] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
