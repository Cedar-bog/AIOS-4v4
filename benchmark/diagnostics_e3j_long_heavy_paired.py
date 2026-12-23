"""E3j：long_heavy 条件排序的种子配对（分块）重分析（预注册见 PREREG_v2.md §E3j）。

**只读事后分析，不发起任何运行，不修改任何既有归档。**
数据源：E3i 的 `aging-arrival-3/runs.csv`（种子 0–9）、S1 / S2 的 `runs.csv`（种子 0–2）、
E3g 归档 `aging-replay-noise-e3f/raw_runs.csv` 中 `variant == "N0"` 的行（种子 0–2）。
产物写到 `docs-4v4/results-v2/aging-long-heavy-paired/`。

配对变换（写死）：对每个参照、每个种子 s，先算该种子 12 个条件 `response_mean` 的算术均值 `m_s`，
配对值 `r(s, label) = response_mean / m_s`（比值口径，主判据）；
差值口径 `d(s, label) = response_mean - m_s` 只作敏感性记录，不参与任何判定。
"""

from __future__ import annotations

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import fmean, median, pstdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

S3_RUNS = Path("docs-4v4/results-v2/aging-arrival-3/runs.csv")
S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
MODEL_RAW = Path("docs-4v4/results-v2/aging-replay-noise-e3f/raw_runs.csv")
OUT_ROOT = Path("docs-4v4/results-v2/aging-long-heavy-paired")

SCENARIO = "v2_continuous_long_heavy"
OVERLAP_SEEDS = (0, 1, 2)
EVEN_SEEDS = (0, 2, 4, 6, 8)
ODD_SEEDS = (1, 3, 5, 7, 9)
THRESH_SPEARMAN = 0.9
THRESH_SHARE = 0.5


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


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


def _read_cells(path: Path, variant: Optional[str] = None) -> Dict[str, Dict[int, float]]:
    cells: Dict[str, Dict[int, float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("scenario") != SCENARIO:
                continue
            if variant is not None and row.get("variant") != variant:
                continue
            value = _f(row.get("response_mean"))
            if value is None:
                continue
            cells.setdefault(row["label"], {})[int(row["seed"])] = value
    return cells


def _paired(cells: Dict[str, Dict[int, float]],
            labels: Sequence[str]) -> Tuple[Dict[str, Dict[int, float]], Dict[int, float]]:
    """返回 (配对比值, 每个种子的 m_s)。"""
    seeds = sorted({seed for label in labels for seed in cells.get(label, {})})
    m_seed: Dict[int, float] = {}
    for seed in seeds:
        values = [cells[label][seed] for label in labels if seed in cells.get(label, {})]
        if values:
            m_seed[seed] = fmean(values)
    ratios: Dict[str, Dict[int, float]] = {}
    for label in labels:
        ratios[label] = {seed: cells[label][seed] / m_seed[seed]
                         for seed in cells.get(label, {}) if seed in m_seed and m_seed[seed]}
    return ratios, m_seed


def _diff(cells: Dict[str, Dict[int, float]],
          labels: Sequence[str],
          m_seed: Dict[int, float]) -> Dict[str, Dict[int, float]]:
    return {label: {seed: cells[label][seed] - m_seed[seed]
                    for seed in cells.get(label, {}) if seed in m_seed}
            for label in labels}


def _stats(paired: Dict[str, Dict[int, float]],
           labels: Sequence[str],
           seeds: Optional[Sequence[int]] = None) -> Dict[str, Dict[str, Optional[float]]]:
    out: Dict[str, Dict[str, Optional[float]]] = {}
    for label in labels:
        per_seed = paired.get(label, {})
        values = [per_seed[seed] for seed in sorted(per_seed)
                  if seeds is None or seed in seeds]
        if not values:
            out[label] = {"n_seeds": 0, "mean": None, "sd": None, "cv": None, "se": None}
            continue
        mean = fmean(values)
        sd = pstdev(values) if len(values) > 1 else 0.0
        out[label] = {
            "n_seeds": len(values),
            "mean": round(mean, 6),
            "sd": round(sd, 6),
            "cv": None if not mean else round(sd / mean, 6),
            "se": None if len(values) < 2 else round(sd / (len(values) ** 0.5), 6),
        }
    return out


def _pairs(stats: Dict[str, Dict[str, Optional[float]]],
           labels: Sequence[str]) -> Dict[str, Any]:
    total = 0
    indist = 0
    details: List[Dict[str, Any]] = []
    for left, right in combinations(labels, 2):
        a, b = stats[left], stats[right]
        if a["mean"] is None or b["mean"] is None or a["se"] is None or b["se"] is None:
            continue
        total += 1
        pooled = ((a["se"] ** 2 + b["se"] ** 2) / 2.0) ** 0.5
        threshold = (2.0 ** 0.5) * pooled
        gap = abs(a["mean"] - b["mean"])
        flag = gap < threshold
        if flag:
            indist += 1
        details.append({"left": left, "right": right, "gap": round(gap, 6),
                        "threshold": round(threshold, 6), "indistinguishable": bool(flag)})
    return {"n_pairs": total, "n_indistinguishable": indist,
            "share_indistinguishable": None if not total else round(indist / total, 6),
            "pairs": details}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    frames = {
        "s3": _read_cells(S3_RUNS),
        "s1": _read_cells(S1_RUNS),
        "s2": _read_cells(S2_RUNS),
        "n0": _read_cells(MODEL_RAW, variant="N0"),
    }
    labels = sorted(frames["s3"])
    missing = [label for label in labels
               if any(label not in frames[name] for name in ("s1", "s2", "n0"))]
    if missing:
        print(f"[e3j] 缺少条件 {missing}")
        return 1

    paired: Dict[str, Dict[str, Dict[int, float]]] = {}
    m_seeds: Dict[str, Dict[int, float]] = {}
    diffs: Dict[str, Dict[str, Dict[int, float]]] = {}
    for name, cells in frames.items():
        ratios, m_seed = _paired(cells, labels)
        paired[name] = ratios
        m_seeds[name] = m_seed
        diffs[name] = _diff(cells, labels, m_seed)

    stats_s3 = _stats(paired["s3"], labels)
    stats_s3_ov = _stats(paired["s3"], labels, seeds=OVERLAP_SEEDS)
    stats_s1 = _stats(paired["s1"], labels)
    stats_s2 = _stats(paired["s2"], labels)
    stats_n0 = _stats(paired["n0"], labels)
    stats_even = _stats(paired["s3"], labels, seeds=EVEN_SEEDS)
    stats_odd = _stats(paired["s3"], labels, seeds=ODD_SEEDS)
    stats_diff_s3 = _stats(diffs["s3"], labels)

    means = {
        "s3_n10": [stats_s3[label]["mean"] for label in labels],
        "s3_n3": [stats_s3_ov[label]["mean"] for label in labels],
        "s1": [stats_s1[label]["mean"] for label in labels],
        "s2": [stats_s2[label]["mean"] for label in labels],
        "n0": [stats_n0[label]["mean"] for label in labels],
        "even": [stats_even[label]["mean"] for label in labels],
        "odd": [stats_odd[label]["mean"] for label in labels],
    }

    rho_split = _spearman(means["even"], means["odd"])
    rho_s3ov_s1 = _spearman(means["s3_n3"], means["s1"])
    rho_s3ov_s2 = _spearman(means["s3_n3"], means["s2"])
    rho_s3n10_s3n3 = _spearman(means["s3_n10"], means["s3_n3"])
    rho_n0_s3ov = _spearman(means["n0"], means["s3_n3"])
    rho_n0_s1 = _spearman(means["n0"], means["s1"])
    rho_n0_s2 = _spearman(means["n0"], means["s2"])

    pairs_s3 = _pairs(stats_s3, labels)
    pairs_s3_ov = _pairs(stats_s3_ov, labels)
    pairs_s1 = _pairs(stats_s1, labels)
    pairs_s2 = _pairs(stats_s2, labels)

    h_j1 = bool(rho_split is not None and rho_split >= THRESH_SPEARMAN)
    h_j2 = bool(pairs_s3["share_indistinguishable"] is not None
                and pairs_s3["share_indistinguishable"] <= THRESH_SHARE)

    seed_levels = {name: {str(seed): round(value, 4) for seed, value in sorted(m.items())}
                   for name, m in m_seeds.items()}

    payload = {
        "scope": SCENARIO,
        "labels": labels,
        "seeds": {"s3": list(range(0, 10)), "overlap": list(OVERLAP_SEEDS),
                  "even": list(EVEN_SEEDS), "odd": list(ODD_SEEDS)},
        "pairing": "r(s, label) = response_mean / mean_over_12_conditions(seed s)",
        "seed_levels_ms": seed_levels,
        "quantity_1_paired_stats": {
            "s3_n10": stats_s3, "s3_n3": stats_s3_ov, "s1_n3": stats_s1,
            "s2_n3": stats_s2, "model_n0_n3": stats_n0,
            "s3_n10_diff_sensitivity": stats_diff_s3,
        },
        "quantity_2_split_half": {"spearman_even_odd": rho_split},
        "quantity_3_reference_agreement": {
            "spearman_s3n3_s1": rho_s3ov_s1,
            "spearman_s3n3_s2": rho_s3ov_s2,
            "spearman_s3n10_s3n3": rho_s3n10_s3n3,
        },
        "quantity_4_indistinguishable_pairs": {
            "s3_n10": {k: v for k, v in pairs_s3.items() if k != "pairs"},
            "s3_n3": {k: v for k, v in pairs_s3_ov.items() if k != "pairs"},
            "s1_n3": {k: v for k, v in pairs_s1.items() if k != "pairs"},
            "s2_n3": {k: v for k, v in pairs_s2.items() if k != "pairs"},
            "s3_n10_pairs": pairs_s3["pairs"],
            "note": "粗筛，不是显著性检验；阈值 sqrt(2) * se_pooled，se = sd / sqrt(n)。",
        },
        "quantity_5_model_exploratory": {
            "spearman_n0_s3n3": rho_n0_s3ov,
            "spearman_n0_s1": rho_n0_s1,
            "spearman_n0_s2": rho_n0_s2,
            "note": "探索性；模型 N0 只有种子 0–2，不得用于任何验证性判定。",
        },
        "hypotheses": {
            "H-J1": {"type": "验证性", "threshold": THRESH_SPEARMAN,
                     "spearman_even_odd": rho_split, "passed": h_j1},
            "H-J2": {"type": "验证性", "threshold": THRESH_SHARE,
                     "share_indistinguishable": pairs_s3["share_indistinguishable"],
                     "passed": h_j2},
            "H-J3": {"type": "探索性", "note": "量 1 全部数值与差值口径；只记录，不判定"},
            "H-J4": {"type": "探索性", "note": "量 5 的三个 ρ；只记录，不判定"},
        },
        "unchanged": "§E3h-post2 的 H-R1 成立、H-R2 不成立原样保留；§E3h-post3 与 §E3i 的数字原样保留。",
    }
    (out_root / "long_heavy_paired.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3j：long_heavy 条件排序的种子配对（分块）重分析（预注册、只读）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3j（写于本节任何计算之前；"
                 "**披露**：本节动机来自 E3i 数据的查看结果，不是盲设计）；"
                 "脚本 `benchmark/diagnostics_e3j_long_heavy_paired.py`。")
    lines.append("**只读事后分析，不发起任何运行，不修改任何既有归档。**")
    lines.append("**本节不改变 §E3h-post2 的任何结论：H-R1 成立、H-R2 不成立原样保留；"
                 "§E3h-post3 与 §E3i 的数字原样保留。**")
    lines.append("")
    lines.append("## 〇、配对变换与种子层面量级")
    lines.append("")
    lines.append("配对值 `r(s, label) = response_mean / m_s`，`m_s` 为该种子 12 个条件的算术均值。")
    lines.append("")
    lines.append("| 种子 | S3 的 m_s (ms) |")
    lines.append("| --- | --- |")
    for seed in sorted(m_seeds["s3"]):
        lines.append(f"| {seed} | {_fmt(m_seeds['s3'][seed], 3)} |")
    lines.append("")
    s3_levels = [m_seeds["s3"][seed] for seed in sorted(m_seeds["s3"])]
    lines.append(f"S3 的种子层面均值范围 {min(s3_levels):.1f}–{max(s3_levels):.1f} ms，"
                 f"最大/最小 = {max(s3_levels) / min(s3_levels):.4f}。")
    lines.append("")
    lines.append("## 一、量 1：配对条件统计（比值口径）")
    lines.append("")
    lines.append("| 条件 | S3 n=10 均值 | sd | CV | se | S3 n=3 均值 | S1 均值 | S2 均值 | N0 均值 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for label in labels:
        a, b = stats_s3[label], stats_s3_ov[label]
        lines.append(f"| {label} | {_fmt(a['mean'])} | {_fmt(a['sd'])} | {_fmt(a['cv'])} | "
                     f"{_fmt(a['se'])} | {_fmt(b['mean'])} | {_fmt(stats_s1[label]['mean'])} | "
                     f"{_fmt(stats_s2[label]['mean'])} | {_fmt(stats_n0[label]['mean'])} |")
    lines.append("")
    lines.append("差值口径（`response_mean − m_s`，敏感性，不参与判定）：")
    lines.append("")
    lines.append("| 条件 | S3 n=10 均值 ms | sd | se |")
    lines.append("| --- | --- | --- | --- |")
    for label in labels:
        info = stats_diff_s3[label]
        lines.append(f"| {label} | {_fmt(info['mean'], 3)} | {_fmt(info['sd'], 3)} | "
                     f"{_fmt(info['se'], 3)} |")
    lines.append("")
    lines.append("## 二、量 2：分半自洽（主判据）")
    lines.append("")
    lines.append(f"- 偶数种子 {list(EVEN_SEEDS)} 与奇数种子 {list(ODD_SEEDS)} 的配对比值均值 Spearman："
                 f"**{_fmt(rho_split)}**。")
    lines.append(f"- **H-J1（验证性）**：≥ {THRESH_SPEARMAN} → "
                 f"**{'成立（配对口径下可分辨）' if h_j1 else '不成立（配对口径下仍不可分辨）'}**。")
    lines.append("")
    lines.append("## 三、量 3：与既有参照的一致性")
    lines.append("")
    lines.append("| 量 | 值 |")
    lines.append("| --- | --- |")
    lines.append(f"| `Spearman(S3 n=3, S1)` | {_fmt(rho_s3ov_s1)} |")
    lines.append(f"| `Spearman(S3 n=3, S2)` | {_fmt(rho_s3ov_s2)} |")
    lines.append(f"| `Spearman(S3 n=10, S3 n=3)` | {_fmt(rho_s3n10_s3n3)} |")
    lines.append("")
    lines.append("## 四、量 4：配对口径的不可分辨对（66 对）")
    lines.append("")
    lines.append("| 参照 | n | 不可分辨对 | 占比 |")
    lines.append("| --- | --- | --- | --- |")
    for name, n, pairs in (("S3", 10, pairs_s3), ("S3", 3, pairs_s3_ov),
                           ("S1", 3, pairs_s1), ("S2", 3, pairs_s2)):
        lines.append(f"| {name} | {n} | {pairs['n_indistinguishable']}/{pairs['n_pairs']} | "
                     f"{_fmt(pairs['share_indistinguishable'])} |")
    lines.append("")
    lines.append(f"- **H-J2（验证性）**：占比 ≤ {THRESH_SHARE} → "
                 f"**{'成立（配对口径下条件均值两两可分）' if h_j2 else '不成立'}**。")
    lines.append("- **粗筛，不是显著性检验。**")
    lines.append("")
    lines.append("## 五、量 5：模型侧（探索性，不得用于任何验证性判定）")
    lines.append("")
    lines.append("| 量 | 值 |")
    lines.append("| --- | --- |")
    lines.append(f"| `Spearman(N0, S3 n=3)` | {_fmt(rho_n0_s3ov)} |")
    lines.append(f"| `Spearman(N0, S1)` | {_fmt(rho_n0_s1)} |")
    lines.append(f"| `Spearman(N0, S2)` | {_fmt(rho_n0_s2)} |")
    lines.append("")
    lines.append("**模型 N0 只有种子 0–2；本表不得用来把 §E3h-post2 的 H-R2 改判为成立。**")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3j_long_heavy_paired 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3j_long_heavy_paired_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- 配对变换按种子的 12 条件均值归一，等价于把种子主效应当作分块；"
                 "它**不能**消除条件与种子的交互项。")
    lines.append("- 「不可分辨对」是粗筛，不是显著性检验。")
    lines.append("- 本节不发起任何运行、不重跑模型；模型侧只有种子 0–2。")
    lines.append("- S1 / S2 / S3 是同一台机器上的三次会话，不构成跨机器参照。")
    lines.append("")
    (out_root / "long_heavy_paired.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[e3j] split-half rho={rho_split} H-J1={h_j1}")
    print(f"[e3j] se-share S3 n10={pairs_s3['share_indistinguishable']} H-J2={h_j2}")
    print(f"[e3j] S3n3-S1={rho_s3ov_s1} S3n3-S2={rho_s3ov_s2} S3n10-S3n3={rho_s3n10_s3n3}")
    print(f"[e3j] N0-S3n3={rho_n0_s3ov} N0-S1={rho_n0_s1} N0-S2={rho_n0_s2}")
    print(f"[e3j] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
