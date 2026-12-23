"""E3h-post2：确定性模型对干净参照（S1 / S2）的条件排序一致性（预注册见 PREREG_v2.md §E3h-post2）。

**只读事后分析。** 读取 E3g 归档 `aging-replay-noise-e3f/raw_runs.csv`（模型）、
E3 归档 `aging/raw_runs.csv`、S1 `aging-arrival/runs.csv`、S2 `aging-arrival-2/runs.csv`；
产物写到 `docs-4v4/results-v2/aging-model-ranking/`；不改写任何既有归档，不发起任何运行。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

MODEL_RAW = Path("docs-4v4/results-v2/aging-replay-noise-e3f/raw_runs.csv")
E3_RAW = Path("docs-4v4/results-v2/aging/raw_runs.csv")
S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
OUT_ROOT = Path("docs-4v4/results-v2/aging-model-ranking")

SCENARIOS = ("v2_continuous_overload", "v2_continuous_long_heavy")
THRESH_SPEARMAN = 0.9
GATE_TOLERANCE = 0.005
H3C6_REPORTED = {"v2_continuous_overload": 0.6808, "v2_continuous_long_heavy": 0.9018}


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


def _group_reference(path: Path) -> Dict[Tuple[str, str], float]:
    buckets: Dict[Tuple[str, str], List[float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            value = _f(row.get("response_mean"))
            if value is None:
                continue
            buckets.setdefault((row["scenario"], row["label"]), []).append(value)
    return {key: fmean(values) for key, values in buckets.items()}


def _group_model(path: Path, variant: str) -> Dict[Tuple[str, str], float]:
    buckets: Dict[Tuple[str, str], List[float]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("variant") != variant:
                continue
            value = _f(row.get("response_mean"))
            if value is None:
                continue
            buckets.setdefault((row["scenario"], row["label"]), []).append(value)
    return {key: fmean(values) for key, values in buckets.items()}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    n0 = _group_model(MODEL_RAW, "N0")
    n1f = _group_model(MODEL_RAW, "N1f")
    e3 = _group_reference(E3_RAW)
    s1 = _group_reference(S1_RUNS)
    s2 = _group_reference(S2_RUNS)

    labels = sorted({key[1] for key in n0})
    per_scenario: Dict[str, Any] = {}
    gate_reasons: List[str] = []
    rows_all: List[Dict[str, Any]] = []

    for scenario in SCENARIOS:
        missing = [label for label in labels
                   if (scenario, label) not in n0 or (scenario, label) not in n1f
                   or (scenario, label) not in e3 or (scenario, label) not in s1
                   or (scenario, label) not in s2]
        if missing:
            gate_reasons.append(f"{scenario} 缺少条件 {missing}")
            continue
        vec_n0 = [n0[(scenario, label)] for label in labels]
        vec_n1f = [n1f[(scenario, label)] for label in labels]
        vec_e3 = [e3[(scenario, label)] for label in labels]
        vec_s1 = [s1[(scenario, label)] for label in labels]
        vec_s2 = [s2[(scenario, label)] for label in labels]

        rho_n0_e3 = _spearman(vec_n0, vec_e3)
        rho_n0_s1 = _spearman(vec_n0, vec_s1)
        rho_n0_s2 = _spearman(vec_n0, vec_s2)
        rho_n1f_e3 = _spearman(vec_n1f, vec_e3)
        rho_n1f_s1 = _spearman(vec_n1f, vec_s1)
        rho_n1f_s2 = _spearman(vec_n1f, vec_s2)

        reported = H3C6_REPORTED[scenario]
        gate_ok = rho_n0_e3 is not None and abs(rho_n0_e3 - reported) <= GATE_TOLERANCE
        if not gate_ok:
            gate_reasons.append(f"{scenario} Spearman(N0,E3)={rho_n0_e3} 与 H3c-6 的 {reported} 不符")

        per_scenario[scenario] = {
            "n_labels": len(labels),
            "spearman_n0_e3": rho_n0_e3,
            "spearman_n0_s1": rho_n0_s1,
            "spearman_n0_s2": rho_n0_s2,
            "spearman_n1f_e3": rho_n1f_e3,
            "spearman_n1f_s1": rho_n1f_s1,
            "spearman_n1f_s2": rho_n1f_s2,
            "h3c6_reported": reported,
            "gate_g0_prime_ok": bool(gate_ok),
            "delta_n0_s1_minus_e3": None if rho_n0_s1 is None or rho_n0_e3 is None
            else round(rho_n0_s1 - rho_n0_e3, 6),
            "delta_n0_s2_minus_e3": None if rho_n0_s2 is None or rho_n0_e3 is None
            else round(rho_n0_s2 - rho_n0_e3, 6),
        }
        for index, label in enumerate(labels):
            rows_all.append({
                "scenario": scenario,
                "label": label,
                "n0": vec_n0[index],
                "n1f": vec_n1f[index],
                "e3": vec_e3[index],
                "s1": vec_s1[index],
                "s2": vec_s2[index],
                "n0_over_e3": None if not vec_e3[index] else round(vec_n0[index] / vec_e3[index], 6),
                "n0_over_s1": None if not vec_s1[index] else round(vec_n0[index] / vec_s1[index], 6),
                "n0_over_s2": None if not vec_s2[index] else round(vec_n0[index] / vec_s2[index], 6),
            })

    gate_g0_prime = not gate_reasons
    h_r1 = bool(gate_g0_prime
                and per_scenario["v2_continuous_overload"]["spearman_n0_s1"] is not None
                and per_scenario["v2_continuous_overload"]["spearman_n0_s2"] is not None
                and per_scenario["v2_continuous_overload"]["spearman_n0_s1"] >= THRESH_SPEARMAN
                and per_scenario["v2_continuous_overload"]["spearman_n0_s2"] >= THRESH_SPEARMAN)
    h_r2 = bool(gate_g0_prime
                and per_scenario["v2_continuous_long_heavy"]["spearman_n0_s1"] is not None
                and per_scenario["v2_continuous_long_heavy"]["spearman_n0_s2"] is not None
                and per_scenario["v2_continuous_long_heavy"]["spearman_n0_s1"] >= THRESH_SPEARMAN
                and per_scenario["v2_continuous_long_heavy"]["spearman_n0_s2"] >= THRESH_SPEARMAN)

    payload = {
        "labels": labels,
        "gate_g0_prime": {"passed": gate_g0_prime, "reasons": gate_reasons,
                          "tolerance": GATE_TOLERANCE, "reported": H3C6_REPORTED},
        "per_scenario": per_scenario,
        "hypotheses": {
            "H-R1": {"type": "验证性", "scenario": "v2_continuous_overload",
                     "threshold": THRESH_SPEARMAN, "passed": h_r1},
            "H-R2": {"type": "验证性", "scenario": "v2_continuous_long_heavy",
                     "threshold": THRESH_SPEARMAN, "passed": h_r2},
            "H-R3": {"type": "探索性", "note": "只记录，不判定"},
            "H-R4": {"type": "探索性", "note": "只记录，不判定"},
        },
        "rows": rows_all,
    }
    (out_root / "model_ranking.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3h-post2：确定性模型对干净参照的条件排序一致性（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3h-post2（写于本分析运行之前）；脚本 "
                 "`benchmark/diagnostics_e3h_model_ranking.py`。")
    lines.append("**只读事后分析：模型取 E3g 归档的 `N0` / `N1f`，参照取 E3 归档、S1、S2；"
                 "不修改任何既有归档，不发起任何运行。**")
    lines.append("")
    lines.append("## 零、自检门 G-0′")
    lines.append("")
    lines.append(f"- 本分析算出的 `Spearman(N0, E3)` 必须等于 H3c-6 报告的 overload 0.6808 / "
                 f"long_heavy 0.9018（容差 {GATE_TOLERANCE}）→ 通过 = "
                 f"**{'是' if gate_g0_prime else '否'}**。")
    for scenario in SCENARIOS:
        info = per_scenario.get(scenario)
        if info:
            lines.append(f"  - {scenario}：本分析 `{_fmt(info['spearman_n0_e3'])}`，"
                         f"H3c-6 `{info['h3c6_reported']}`。")
    for reason in gate_reasons:
        lines.append(f"  - {reason}")
    lines.append("")
    lines.append("## 一、秩相关汇总")
    lines.append("")
    lines.append("| 场景 | N0 vs E3 | N0 vs S1 | N0 vs S2 | N1f vs E3 | N1f vs S1 | N1f vs S2 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        info = per_scenario.get(scenario)
        if not info:
            continue
        lines.append(f"| {scenario} | {_fmt(info['spearman_n0_e3'])} | {_fmt(info['spearman_n0_s1'])} | "
                     f"{_fmt(info['spearman_n0_s2'])} | {_fmt(info['spearman_n1f_e3'])} | "
                     f"{_fmt(info['spearman_n1f_s1'])} | {_fmt(info['spearman_n1f_s2'])} |")
    lines.append("")
    lines.append("## 二、判据")
    lines.append("")
    lines.append(f"- **H-R1（验证性，overload）**：`Spearman(N0,S1)` ≥ {THRESH_SPEARMAN} 且 "
                 f"`Spearman(N0,S2)` ≥ {THRESH_SPEARMAN} → **{'成立' if h_r1 else '不成立'}**。")
    lines.append(f"- **H-R2（验证性，long_heavy）**：同上 → **{'成立' if h_r2 else '不成立'}**。")
    lines.append("- **H-R3（探索性）**：`Spearman(N0,S1)` 减 `Spearman(N0,E3)` = "
                 + "、".join(f"{scenario} {_fmt(per_scenario[scenario]['delta_n0_s1_minus_e3'])}"
                             for scenario in SCENARIOS if scenario in per_scenario)
                 + "；`Spearman(N0,S2)` 减 `Spearman(N0,E3)` = "
                 + "、".join(f"{scenario} {_fmt(per_scenario[scenario]['delta_n0_s2_minus_e3'])}"
                             for scenario in SCENARIOS if scenario in per_scenario)
                 + "。**只记录，不判定。**")
    lines.append("")
    lines.append("## 三、H-R4（探索性）：逐条件比值")
    lines.append("")
    lines.append("| 场景 | 条件 | N0 ms | N1f ms | E3 ms | S1 ms | S2 ms | N0/E3 | N0/S1 | N0/S2 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in rows_all:
        lines.append(f"| {row['scenario']} | {row['label']} | {_fmt(row['n0'], 3)} | "
                     f"{_fmt(row['n1f'], 3)} | {_fmt(row['e3'], 3)} | {_fmt(row['s1'], 3)} | "
                     f"{_fmt(row['s2'], 3)} | {_fmt(row['n0_over_e3'])} | "
                     f"{_fmt(row['n0_over_s1'])} | {_fmt(row['n0_over_s2'])} |")
    lines.append("")
    lines.append("**只记录，不判定。**")
    lines.append("")
    lines.append("## 四、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3h_model_ranking 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3h_model_ranking_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 五、局限")
    lines.append("")
    lines.append("- 秩相关只有 12 个条件，`≥ 0.9` 的门槛是粗筛，不能替代逐条件配对检验。")
    lines.append("- 本节比较的是**条件均值**的排序，不涉及逐种子配对差值；"
                 "5.20 / 5.21 的 strict win 口径不在本节范围内。")
    lines.append("- S1 与 S2 是同一台机器上的两次会话，不构成跨机器的参照。")
    lines.append("")
    (out_root / "model_ranking.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[ranking] labels={len(labels)} gate_g0_prime={gate_g0_prime}")
    for scenario in SCENARIOS:
        info = per_scenario.get(scenario)
        if info:
            print(f"[ranking] {scenario}: N0-E3={info['spearman_n0_e3']} "
                  f"N0-S1={info['spearman_n0_s1']} N0-S2={info['spearman_n0_s2']} "
                  f"N1f-S1={info['spearman_n1f_s1']} N1f-S2={info['spearman_n1f_s2']}")
    print(f"[ranking] H-R1={h_r1} H-R2={h_r2}")
    print(f"[ranking] wrote {out_root}")
    return 0 if gate_g0_prime else 1


if __name__ == "__main__":
    raise SystemExit(main())
