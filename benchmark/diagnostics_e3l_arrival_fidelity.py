"""E3l：三次实盘会话的逐运行到达保真清点与敏感性（预注册见 PREREG_v2.md §E3l）。

**只读事后分析，不发起任何运行，不修改任何既有归档。**
范围：S1 = `aging-arrival/`、S2 = `aging-arrival-2/`、S3 = `aging-arrival-3/` 的 `runs.csv` 全部运行。
产物写到 `docs-4v4/results-v2/aging-arrival-fidelity/`。

量 3 的配对变换与判据口径直接复用 `benchmark/diagnostics_e3j_long_heavy_paired.py` 的实现，
保证与 §E3j 逐字同口径。
"""

from __future__ import annotations

import argparse
import csv
import json
from itertools import combinations
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .diagnostics_e3j_long_heavy_paired import _pairs, _spearman, _stats

SESSIONS = (
    ("S1", Path("docs-4v4/results-v2/aging-arrival/runs.csv")),
    ("S2", Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")),
    ("S3", Path("docs-4v4/results-v2/aging-arrival-3/runs.csv")),
)
OUT_ROOT = Path("docs-4v4/results-v2/aging-arrival-fidelity")

SCENARIO_LONG_HEAVY = "v2_continuous_long_heavy"
SCENARIO_OVERLOAD = "v2_continuous_overload"
THRESH_MEDIAN_MS = 5.0
THRESH_DRIFT = 5.0
THRESH_MAX_MS = 50.0
THRESH_IDLE = 0.05
THRESH_SHARE = 0.05
THRESH_DELTA = 0.1
EVEN_SEEDS = (0, 2, 4, 6, 8)
ODD_SEEDS = (1, 3, 5, 7, 9)
FIELDS = ("arrival_dev_median_ms", "arrival_dev_p95_ms", "arrival_dev_max_ms",
          "drift_ms_per_100", "idle_ratio", "response_mean")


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


def _read_runs(path: Path, session: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            record: Dict[str, Any] = {
                "session": session,
                "scenario": row["scenario"],
                "label": row["label"],
                "seed": int(row["seed"]),
            }
            for field in FIELDS:
                record[field] = _f(row.get(field))
            rows.append(record)
    return rows


def _violations(record: Dict[str, Any]) -> Dict[str, bool]:
    median = record["arrival_dev_median_ms"]
    drift = record["drift_ms_per_100"]
    max_dev = record["arrival_dev_max_ms"]
    idle = record["idle_ratio"]
    return {
        "V1": median is not None and abs(median) > THRESH_MEDIAN_MS,
        "V2": drift is not None and abs(drift) > THRESH_DRIFT,
        "V3": max_dev is not None and max_dev > THRESH_MAX_MS,
        "V4": (record["scenario"] == SCENARIO_OVERLOAD
               and idle is not None and idle > THRESH_IDLE),
    }


def _paired_from_runs(runs: Sequence[Dict[str, Any]]) -> Tuple[Dict[str, Dict[int, float]],
                                                              Dict[int, float]]:
    cells: Dict[str, Dict[int, float]] = {}
    for record in runs:
        value = record["response_mean"]
        if value is None:
            continue
        cells.setdefault(record["label"], {})[record["seed"]] = value
    labels = sorted(cells)
    seeds = sorted({seed for label in labels for seed in cells[label]})
    m_seed: Dict[int, float] = {}
    for seed in seeds:
        values = [cells[label][seed] for label in labels if seed in cells[label]]
        if values:
            m_seed[seed] = fmean(values)
    ratios = {label: {seed: cells[label][seed] / m_seed[seed]
                      for seed in cells[label] if seed in m_seed and m_seed[seed]}
              for label in labels}
    return ratios, m_seed


def _split_half(ratios: Dict[str, Dict[int, float]]) -> Tuple[Optional[float], List[str]]:
    even = _stats(ratios, sorted(ratios), seeds=EVEN_SEEDS)
    odd = _stats(ratios, sorted(ratios), seeds=ODD_SEEDS)
    subset = [label for label in sorted(ratios)
              if even[label]["mean"] is not None and odd[label]["mean"] is not None]
    if len(subset) < 2:
        return None, subset
    return _spearman([even[label]["mean"] for label in subset],
                     [odd[label]["mean"] for label in subset]), subset


def _paired_summary(runs: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    ratios, _ = _paired_from_runs(runs)
    labels = sorted(ratios)
    rho, subset = _split_half(ratios)
    stats = _stats(ratios, labels)
    pairs = _pairs(stats, labels)
    return {
        "n_runs": len(runs),
        "n_labels": len(labels),
        "split_half_spearman": None if rho is None else round(rho, 6),
        "split_half_subset": subset,
        "n_pairs": pairs["n_pairs"],
        "n_indistinguishable": pairs["n_indistinguishable"],
        "share_indistinguishable": pairs["share_indistinguishable"],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    runs: List[Dict[str, Any]] = []
    for session, path in SESSIONS:
        runs.extend(_read_runs(path, session))
    for record in runs:
        record["violations"] = _violations(record)

    total = len(runs)
    by_key: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for record in runs:
        key = (record["session"], record["scenario"])
        bucket = by_key.setdefault(key, {"n": 0, "V1": 0, "V2": 0, "V3": 0, "V4": 0,
                                         "V1_or_V2": 0})
        bucket["n"] += 1
        flags = record["violations"]
        for name in ("V1", "V2", "V3", "V4"):
            if flags[name]:
                bucket[name] += 1
        if flags["V1"] or flags["V2"]:
            bucket["V1_or_V2"] += 1

    flagged = [record for record in runs
               if record["violations"]["V1"] or record["violations"]["V2"]
               or record["violations"]["V3"]]
    flagged.sort(key=lambda r: (r["session"], r["scenario"], r["label"], r["seed"]))

    n_v1_or_v2 = sum(1 for record in runs
                     if record["violations"]["V1"] or record["violations"]["V2"])
    share_v1_or_v2 = n_v1_or_v2 / total if total else None
    h_l1 = bool(share_v1_or_v2 is not None and share_v1_or_v2 > THRESH_SHARE)

    # 量 3：S3 long_heavy 的敏感性重算
    s3_long = [record for record in runs
               if record["session"] == "S3" and record["scenario"] == SCENARIO_LONG_HEAVY]
    s3_kept = [record for record in s3_long
               if not (record["violations"]["V1"] or record["violations"]["V2"]
                       or record["violations"]["V3"])]
    original = _paired_summary(s3_long)
    sensitivity = _paired_summary(s3_kept)

    d_rho = (None if original["split_half_spearman"] is None
             or sensitivity["split_half_spearman"] is None
             else round(abs(sensitivity["split_half_spearman"]
                            - original["split_half_spearman"]), 6))
    d_share = (None if original["share_indistinguishable"] is None
               or sensitivity["share_indistinguishable"] is None
               else round(abs(sensitivity["share_indistinguishable"]
                              - original["share_indistinguishable"]), 6))
    h_l2 = bool(d_rho is not None and d_share is not None
                and d_rho <= THRESH_DELTA and d_share <= THRESH_DELTA)

    # 量 4：违反运行的分布（探索性）
    def _count(field: str) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for record in flagged:
            out[str(record[field])] = out.get(str(record[field]), 0) + 1
        return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))

    distribution = {"by_session": _count("session"), "by_scenario": _count("scenario"),
                    "by_label": _count("label"), "by_seed": _count("seed")}

    payload = {
        "sessions": [name for name, _ in SESSIONS],
        "n_runs": total,
        "thresholds": {"V1_median_ms": THRESH_MEDIAN_MS, "V2_drift_ms_per_100": THRESH_DRIFT,
                       "V3_max_ms": THRESH_MAX_MS, "V4_idle_ratio": THRESH_IDLE,
                       "share": THRESH_SHARE, "delta": THRESH_DELTA},
        "quantity_1_2_by_session_scenario": {f"{s}/{sc}": v for (s, sc), v in sorted(by_key.items())},
        "quantity_2_flagged_runs": flagged,
        "quantity_2_n_flagged": len(flagged),
        "quantity_3_sensitivity_s3": {
            "original": original,
            "dropped": sensitivity,
            "delta_split_half_spearman": d_rho,
            "delta_share_indistinguishable": d_share,
            "note": "剔除违反 V1/V2/V3 的运行；配对变换与 §E3j 同口径；不替换 §E3i/§E3j 的任何原数字。",
        },
        "quantity_4_distribution_exploratory": distribution,
        "hypotheses": {
            "H-L1": {"type": "验证性", "threshold_share": THRESH_SHARE,
                     "n_v1_or_v2": n_v1_or_v2, "n_runs": total,
                     "share_v1_or_v2": None if share_v1_or_v2 is None else round(share_v1_or_v2, 6),
                     "passed": h_l1},
            "H-L2": {"type": "验证性", "threshold_delta": THRESH_DELTA,
                     "delta_split_half_spearman": d_rho,
                     "delta_share_indistinguishable": d_share, "passed": h_l2},
            "H-L3": {"type": "探索性", "note": "量 4 的分布；只记录，不判定"},
        },
        "unchanged": "H-A1 的聚合原判保留；§E3i / §E3j / §E3k 的数字原样保留；"
                     "不删除任何归档运行，不改判 H-R1 / H-R2 / H-K1 / H-K2 / H-K3。",
    }
    (out_root / "arrival_fidelity.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3l：三次实盘会话的逐运行到达保真清点与敏感性（预注册、只读）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3l（写于本节任何计算之前；"
                 "**披露**：本节动机来自 §E3k 的两个超阈单元及其辅助记录，不是盲设计）；"
                 "脚本 `benchmark/diagnostics_e3l_arrival_fidelity.py`。")
    lines.append("**只读事后分析，不发起任何运行，不修改任何既有归档；不删除任何归档运行。**")
    lines.append("**H-A1 的聚合原判保留；§E3i / §E3j / §E3k 的数字原样保留；"
                 "不改判 H-R1 / H-R2 / H-K1 / H-K2 / H-K3。**")
    lines.append("")
    lines.append("## 〇、范围与门槛")
    lines.append("")
    lines.append(f"- 范围：S1 / S2 / S3 三个 `runs.csv` 的全部运行，共 **{total}** 次"
                 "（含 `v2_continuous_overload` 与 `v2_continuous_long_heavy`）。")
    lines.append("- E3 归档与 E3c / E3d 确定性重放不含到达列，不在本节范围内。")
    lines.append(f"- 门槛（写死）：**V1** `|arrival_dev_median_ms| > {THRESH_MEDIAN_MS}`；"
                 f"**V2** `|drift_ms_per_100| > {THRESH_DRIFT}`；"
                 f"**V3** `arrival_dev_max_ms > {THRESH_MAX_MS}`（本节写定的尾部门槛）；"
                 f"**V4** overload 上 `idle_ratio > {THRESH_IDLE}`。")
    lines.append("")
    lines.append("## 一、量 1/2：违反计数（按会话 × 场景）")
    lines.append("")
    lines.append("| 会话/场景 | n | V1 | V2 | V3 | V4 | V1 或 V2 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for (session, scenario), bucket in sorted(by_key.items()):
        lines.append(f"| {session} / {scenario} | {bucket['n']} | {bucket['V1']} | {bucket['V2']} | "
                     f"{bucket['V3']} | {bucket['V4']} | {bucket['V1_or_V2']} |")
    lines.append("")
    lines.append(f"- 全部 {total} 次运行中，违反 V1 或 V2 的有 **{n_v1_or_v2}** 次，"
                 f"占比 **{_fmt(share_v1_or_v2)}**。")
    lines.append(f"- 违反 V1 / V2 / V3 任一项的运行共 **{len(flagged)}** 次（清单见第三节）。")
    lines.append("")
    lines.append("## 二、判据")
    lines.append("")
    lines.append(f"- **H-L1（验证性）**：违反 V1 或 V2 的运行占比 ≤ {THRESH_SHARE} → "
                 f"**{'成立（聚合门 H-A1 掩盖了逐运行违反）' if h_l1 else '不成立（逐运行层面也成立）'}**；"
                 f"实际 {_fmt(share_v1_or_v2)}（{n_v1_or_v2}/{total}）。")
    lines.append(f"- **H-L2（验证性）**：剔除违反运行后，S3 配对分半 Spearman 变化 ≤ {THRESH_DELTA} "
                 f"且配对 se 口径不可分辨对占比变化 ≤ {THRESH_DELTA} → "
                 f"**{'成立（§E3i / §E3j 对剔除稳健）' if h_l2 else '不成立（必须同时报告两套数字）'}**；"
                 f"Δρ = {_fmt(d_rho)}，Δ占比 = {_fmt(d_share)}。")
    lines.append("- **H-L3（探索性）**：量 4 的分布；只记录，不判定。")
    lines.append("")
    lines.append("## 三、量 2：违反 V1 / V2 / V3 的运行清单（完整）")
    lines.append("")
    if not flagged:
        lines.append("无。")
    else:
        lines.append("| 会话 | 场景 | 条件 | seed | 偏差中位 ms | 偏差 p95 ms | 偏差最大 ms | "
                     "漂移 ms/100 | idle_ratio | response_mean ms | V1 | V2 | V3 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for record in flagged:
            flags = record["violations"]
            scenario = record["scenario"].replace("v2_continuous_", "")
            lines.append(f"| {record['session']} | {scenario} | {record['label']} | {record['seed']} | "
                         f"{_fmt(record['arrival_dev_median_ms'], 3)} | "
                         f"{_fmt(record['arrival_dev_p95_ms'], 3)} | "
                         f"{_fmt(record['arrival_dev_max_ms'], 3)} | "
                         f"{_fmt(record['drift_ms_per_100'])} | {_fmt(record['idle_ratio'])} | "
                         f"{_fmt(record['response_mean'], 3)} | "
                         f"{'是' if flags['V1'] else '否'} | {'是' if flags['V2'] else '否'} | "
                         f"{'是' if flags['V3'] else '否'} |")
    lines.append("")
    lines.append("## 四、量 3：S3 long_heavy 的敏感性重算（配对口径，与 §E3j 同实现）")
    lines.append("")
    lines.append("| 口径 | 运行数 | 条件数 | 分半 Spearman | 分半子集 | 不可分辨对 | 占比 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for name, info in (("原口径（全部运行）", original), ("剔除 V1/V2/V3 违反运行", sensitivity)):
        lines.append(f"| {name} | {info['n_runs']} | {info['n_labels']} | "
                     f"{_fmt(info['split_half_spearman'])} | {len(info['split_half_subset'])} 个条件 | "
                     f"{info['n_indistinguishable']}/{info['n_pairs']} | "
                     f"{_fmt(info['share_indistinguishable'])} |")
    lines.append("")
    lines.append(f"- Δ分半 Spearman = {_fmt(d_rho)}；Δ不可分辨对占比 = {_fmt(d_share)}。")
    lines.append("- **敏感性口径，不替换 §E3i / §E3j 的任何原数字。**")
    lines.append("")
    lines.append("## 五、量 4：违反运行的分布（探索性）")
    lines.append("")
    for title, key in (("按会话", "by_session"), ("按场景", "by_scenario"),
                       ("按条件", "by_label"), ("按种子", "by_seed")):
        items = ", ".join(f"{k}: {v}" for k, v in distribution[key].items())
        lines.append(f"- **{title}**：{items if items else '无'}")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3l_arrival_fidelity 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3l_arrival_fidelity_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- V3 的 50 ms 尾部门槛是本节写定的粗筛，不是显著性检验。")
    lines.append("- 本节不解释到达扰动的成因（归档没有逐次墙钟时间戳与系统负载记录）。")
    lines.append("- 量 3 的剔除只用于敏感性；**不删除任何归档运行**。")
    lines.append("")
    (out_root / "arrival_fidelity.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[e3l] runs={total} V1orV2={n_v1_or_v2} share={share_v1_or_v2} H-L1={h_l1}")
    print(f"[e3l] flagged(V1/V2/V3)={len(flagged)}")
    print(f"[e3l] original rho={original['split_half_spearman']} "
          f"share={original['share_indistinguishable']}")
    print(f"[e3l] dropped rho={sensitivity['split_half_spearman']} "
          f"share={sensitivity['share_indistinguishable']} H-L2={h_l2}")
    print(f"[e3l] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
