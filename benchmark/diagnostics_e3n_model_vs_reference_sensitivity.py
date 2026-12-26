"""E3n：剔除到达扰动运行后，模型与参照的差距是否仍然存在（预注册见 PREREG_v2.md §E3n）。

**只读事后分析，不发起任何运行，不修改任何既有归档；不删除任何归档运行。**
范围：`v2_continuous_long_heavy`、种子 0–2、12 个条件；
参照 S1 / S2 / S3 的 `runs.csv`，模型为 `aging-replay-noise-e3f/raw_runs.csv` 中 `variant == "N0"`。
产物写到 `docs-4v4/results-v2/aging-model-vs-reference-sensitivity/`。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .diagnostics_e3j_long_heavy_paired import _spearman
from .diagnostics_e3l_arrival_fidelity import SESSIONS, SCENARIO_LONG_HEAVY, _fmt, _paired_from_runs

OUT_ROOT = Path("docs-4v4/results-v2/aging-model-vs-reference-sensitivity")
MODEL_RAW = Path("docs-4v4/results-v2/aging-replay-noise-e3f/raw_runs.csv")
SEEDS = (0, 1, 2)
V1_MEDIAN = 5.0
V2_DRIFT = 5.0
V3_MAX = 50.0
THRESH_DELTA = 0.1
THRESH_RATIO4 = 0.05
RECORDED_E3H_POST2 = {"S1": 0.6526355964149286, "S2": 0.540354203483328}
TARGET_LABEL = "ratio_4"


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _read_reference(path: Path, session: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("scenario") != SCENARIO_LONG_HEAVY or int(row["seed"]) not in SEEDS:
                continue
            rows.append({"session": session, "label": row["label"], "seed": int(row["seed"]),
                         "response_mean": _f(row.get("response_mean")),
                         "arrival_dev_median_ms": _f(row.get("arrival_dev_median_ms")),
                         "arrival_dev_max_ms": _f(row.get("arrival_dev_max_ms")),
                         "drift_ms_per_100": _f(row.get("drift_ms_per_100"))})
    return rows


def _read_model() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with MODEL_RAW.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if (row.get("scenario") != SCENARIO_LONG_HEAVY or row.get("variant") != "N0"
                    or int(row["seed"]) not in SEEDS):
                continue
            rows.append({"session": "N0", "label": row["label"], "seed": int(row["seed"]),
                         "response_mean": _f(row.get("response_mean"))})
    return rows


def _flagged(record: Dict[str, Any]) -> bool:
    median = record.get("arrival_dev_median_ms")
    drift = record.get("drift_ms_per_100")
    max_dev = record.get("arrival_dev_max_ms")
    return ((median is not None and abs(median) > V1_MEDIAN)
            or (drift is not None and abs(drift) > V2_DRIFT)
            or (max_dev is not None and max_dev > V3_MAX))


def _unpaired_means(records: Sequence[Dict[str, Any]]) -> Dict[str, float]:
    buckets: Dict[str, List[float]] = {}
    for record in records:
        value = record["response_mean"]
        if value is None:
            continue
        buckets.setdefault(record["label"], []).append(value)
    return {label: fmean(values) for label, values in buckets.items()}


def _paired_means(records: Sequence[Dict[str, Any]]) -> Dict[str, float]:
    ratios, _ = _paired_from_runs(records)
    return {label: fmean(per_seed.values()) for label, per_seed in ratios.items() if per_seed}


def _spearman_on_common(a: Dict[str, float], b: Dict[str, float]) -> Tuple[Optional[float], List[str]]:
    subset = sorted(set(a) & set(b))
    if len(subset) < 2:
        return None, subset
    return _spearman([a[label] for label in subset], [b[label] for label in subset]), subset


def _frame(records: Sequence[Dict[str, Any]], drop: bool) -> Dict[str, Dict[str, float]]:
    kept = [record for record in records if not (drop and _flagged(record))] if drop else list(records)
    return {"unpaired": _unpaired_means(kept), "paired": _paired_means(kept)}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    references = {session: _read_reference(path, session) for session, path in SESSIONS}
    model_records = _read_model()
    labels = sorted({record["label"] for record in references["S3"]})

    frames: Dict[str, Dict[str, Dict[str, Dict[str, float]]]] = {}
    for name, records in list(references.items()) + [("N0", model_records)]:
        frames[name] = {"before": _frame(records, drop=False), "after": _frame(records, drop=True)}

    dropped_cells = {name: [f"{r['label']}/seed{r['seed']}" for r in records if _flagged(r)]
                     for name, records in references.items()}

    # 量 1：未配对 Spearman
    quantity_1: Dict[str, Any] = {}
    for name in ("S1", "S2", "S3"):
        before, subset_before = _spearman_on_common(frames["N0"]["before"]["unpaired"],
                                                    frames[name]["before"]["unpaired"])
        after, subset_after = _spearman_on_common(frames["N0"]["after"]["unpaired"],
                                                  frames[name]["after"]["unpaired"])
        quantity_1[name] = {
            "before": None if before is None else round(before, 6),
            "after": None if after is None else round(after, 6),
            "delta": None if before is None or after is None else round(abs(after - before), 6),
            "n_conditions_before": len(subset_before),
            "n_conditions_after": len(subset_after),
            "recorded_e3h_post2": RECORDED_E3H_POST2.get(name),
        }

    # 量 2 / 量 3：ratio_4 的配对比值与差距
    quantity_2: Dict[str, Any] = {}
    for state in ("before", "after"):
        quantity_2[state] = {name: frames[name][state]["paired"].get(TARGET_LABEL)
                             for name in ("N0", "S1", "S2", "S3")}

    def _gaps(state: str, ref: str) -> Dict[str, float]:
        model = frames["N0"][state]["paired"]
        other = frames[ref][state]["paired"]
        return {label: abs(model[label] - other[label])
                for label in sorted(set(model) & set(other))}

    quantity_3: Dict[str, Any] = {}
    for ref in ("S1", "S2", "S3"):
        entry: Dict[str, Any] = {}
        for state in ("before", "after"):
            gaps = _gaps(state, ref)
            target = gaps.get(TARGET_LABEL)
            rank = (None if target is None
                    else 1 + sum(1 for value in gaps.values() if value > target))
            entry[state] = {"gap": None if target is None else round(target, 6),
                            "rank_among_conditions": rank,
                            "n_conditions": len(gaps)}
        quantity_3[ref] = entry

    # 量 4：12 个条件上的差距变化
    quantity_4: Dict[str, Dict[str, Optional[float]]] = {}
    for ref in ("S1", "S2", "S3"):
        before, after = _gaps("before", ref), _gaps("after", ref)
        quantity_4[ref] = {label: (None if label not in before or label not in after
                                   else round(after[label] - before[label], 6))
                           for label in labels}

    h_n1 = all(quantity_1[name]["delta"] is not None and quantity_1[name]["delta"] <= THRESH_DELTA
               for name in ("S1", "S2"))
    gap_after = quantity_3["S1"]["after"]["gap"]
    h_n2 = bool(gap_after is not None and gap_after <= THRESH_RATIO4)

    payload = {
        "scope": SCENARIO_LONG_HEAVY,
        "seeds": list(SEEDS),
        "labels": labels,
        "drop_rule": {"V1_median_ms": V1_MEDIAN, "V2_drift_ms_per_100": V2_DRIFT,
                      "V3_max_ms": V3_MAX, "source": "§E3l"},
        "dropped_cells": dropped_cells,
        "archive_note": "模型 N0 的 raw_runs.csv 不含到达列，因此不受 V1/V2/V3 剔除规则约束；"
                        "本节只剔除参照侧的运行。",
        "quantity_1_unpaired_spearman": quantity_1,
        "quantity_2_ratio4_paired": quantity_2,
        "quantity_3_ratio4_gap": quantity_3,
        "quantity_4_gap_change_exploratory": quantity_4,
        "hypotheses": {
            "H-N1": {"type": "验证性", "threshold_delta": THRESH_DELTA,
                     "delta_S1": quantity_1["S1"]["delta"], "delta_S2": quantity_1["S2"]["delta"],
                     "passed": h_n1},
            "H-N2": {"type": "验证性", "threshold": THRESH_RATIO4,
                     "gap_after_S1": gap_after, "passed": h_n2},
            "H-N3": {"type": "探索性", "note": "量 4；只记录，不判定"},
        },
        "unchanged": "不改判 §E3h-post2 的 H-R1 / H-R2；不删除任何归档运行；"
                     "§E3h-post2 / §E3j / §E3k / §E3l / §E3m 的数字原样保留。",
    }
    (out_root / "model_vs_reference_sensitivity.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3n：剔除到达扰动运行后，模型与参照的差距是否仍然存在（预注册、只读）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3n（写于本节任何计算之前；"
                 "**披露**：本节动机来自 §E3k / §E3l 的结果，不是盲设计）；"
                 "脚本 `benchmark/diagnostics_e3n_model_vs_reference_sensitivity.py`。")
    lines.append("**只读事后分析，不发起任何运行，不修改任何既有归档；不删除任何归档运行。**")
    lines.append("**不改判 §E3h-post2 的 H-R1 / H-R2；§E3h-post2 / §E3j / §E3k / §E3l / §E3m 的数字原样保留。**")
    lines.append("")
    lines.append("## 〇、口径与被剔除单元")
    lines.append("")
    lines.append(f"- 范围：`{SCENARIO_LONG_HEAVY}`、种子 0–2、{len(labels)} 个条件。")
    lines.append("- 剔除规则沿用 §E3l 写死的 V1 / V2 / V3（`|arrival_dev_median_ms| > 5.0`、"
                 "`|drift_ms_per_100| > 5.0`、`arrival_dev_max_ms > 50.0`）。")
    lines.append("- 归档事实：模型 N0 的 `raw_runs.csv` **不含到达列**，因此不受剔除规则约束；"
                 "本节只剔除参照侧的运行。")
    for name in ("S1", "S2", "S3"):
        cells = dropped_cells[name]
        lines.append(f"- {name} 被剔除：{', '.join(cells) if cells else '无'}")
    lines.append("")
    lines.append("## 一、量 1：未配对口径的 Spearman(N0, 参照)")
    lines.append("")
    lines.append("| 参照 | 剔除前 | 剔除后 | Δ | §E3h-post2 记录值 | 条件数（后） |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for name in ("S1", "S2", "S3"):
        info = quantity_1[name]
        recorded = info["recorded_e3h_post2"]
        lines.append(f"| {name} | {_fmt(info['before'])} | {_fmt(info['after'])} | "
                     f"{_fmt(info['delta'])} | {_fmt(recorded)} | {info['n_conditions_after']} |")
    lines.append("")
    lines.append("## 二、量 2：`ratio_4` 的配对比值均值")
    lines.append("")
    lines.append("| 口径 | N0 | S1 | S2 | S3 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for state, title in (("before", "剔除前"), ("after", "剔除后")):
        values = quantity_2[state]
        lines.append(f"| {title} | {_fmt(values['N0'])} | {_fmt(values['S1'])} | "
                     f"{_fmt(values['S2'])} | {_fmt(values['S3'])} |")
    lines.append("")
    lines.append("## 三、量 3：`|r_N0(ratio_4) − r_参照(ratio_4)|` 及其排名")
    lines.append("")
    lines.append("| 参照 | 剔除前差距 | 剔除前排名 | 剔除后差距 | 剔除后排名 | 条件数 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for ref in ("S1", "S2", "S3"):
        info = quantity_3[ref]
        lines.append(f"| {ref} | {_fmt(info['before']['gap'])} | {info['before']['rank_among_conditions']} | "
                     f"{_fmt(info['after']['gap'])} | {info['after']['rank_among_conditions']} | "
                     f"{info['after']['n_conditions']} |")
    lines.append("")
    lines.append("## 四、判据")
    lines.append("")
    lines.append(f"- **H-N1（验证性）**：剔除后 `Spearman(N0,S1)` 与 `Spearman(N0,S2)` 的变化 ≤ {THRESH_DELTA} → "
                 f"**{'成立（§E3h-post2 的排序一致性结论对剔除稳健）' if h_n1 else '不成立（必须同时报告两套数字）'}**；"
                 f"Δ(S1) = {_fmt(quantity_1['S1']['delta'])}，Δ(S2) = {_fmt(quantity_1['S2']['delta'])}。")
    lines.append(f"- **H-N2（验证性）**：剔除后 `|r_N0(ratio_4) − r_S1(ratio_4)|` ≤ {THRESH_RATIO4} → "
                 f"**{'成立（「模型自身约 12% 偏差」在剔除后不再成立，报告必须重新界定）' if h_n2 else '不成立（该差距在剔除后仍然存在）'}**；"
                 f"剔除后差距 {_fmt(gap_after)}。")
    lines.append("- **H-N3（探索性）**：量 4；只记录，不判定。")
    lines.append("")
    lines.append("## 五、量 4：12 个条件上 `|N0 − 参照|` 的变化（探索性，剔除后 − 剔除前）")
    lines.append("")
    lines.append("| 条件 | Δ(N0−S1) | Δ(N0−S2) | Δ(N0−S3) |")
    lines.append("| --- | --- | --- | --- |")
    for label in labels:
        lines.append(f"| {label} | {_fmt(quantity_4['S1'][label])} | {_fmt(quantity_4['S2'][label])} | "
                     f"{_fmt(quantity_4['S3'][label])} |")
    lines.append("")
    lines.append("## 六、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3n_model_vs_reference_sensitivity 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3n_model_vs_reference_sensitivity_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 七、局限")
    lines.append("")
    lines.append("- 剔除只用于敏感性；**不删除任何归档运行**，也不改判 H-R1 / H-R2。")
    lines.append("- 模型 N0 只有种子 0–2，且不含到达列，无法与参照侧做同口径的保真筛选。")
    lines.append("- 本节不解释到达扰动的成因。")
    lines.append("")
    (out_root / "model_vs_reference_sensitivity.md").write_text("\n".join(lines) + "\n",
                                                                encoding="utf-8")

    print(f"[e3n] unpaired before/after S1={quantity_1['S1']['before']}/{quantity_1['S1']['after']} "
          f"S2={quantity_1['S2']['before']}/{quantity_1['S2']['after']} "
          f"S3={quantity_1['S3']['before']}/{quantity_1['S3']['after']}")
    print(f"[e3n] H-N1={h_n1} H-N2={h_n2} gap_after_S1={gap_after}")
    print(f"[e3n] ratio_4 before={quantity_2['before']} after={quantity_2['after']}")
    print(f"[e3n] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
