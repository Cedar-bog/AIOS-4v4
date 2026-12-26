"""E3h：两次独立会话（S1 = E3f、S2 = 本轮）的逐单元对比（预注册见 PREREG_v2.md §E3h）。

**只读脚本。** 读取 S1 `aging-arrival/`、S2 `aging-arrival-2/` 与 E3 归档 `aging/raw_runs.csv`，
产物写到 `docs-4v4/results-v2/aging-session-compare/`；不改写任何既有归档，不发起任何运行。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S1_REQUESTS = Path("docs-4v4/results-v2/aging-arrival/arrival.csv")
S1_SUMMARY = Path("docs-4v4/results-v2/aging-arrival/summary.json")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
S2_REQUESTS = Path("docs-4v4/results-v2/aging-arrival-2/arrival.csv")
S2_SUMMARY = Path("docs-4v4/results-v2/aging-arrival-2/summary.json")
E3_RAW = Path("docs-4v4/results-v2/aging/raw_runs.csv")
OUT_ROOT = Path("docs-4v4/results-v2/aging-session-compare")

SCENARIOS = ("v2_continuous_overload", "v2_continuous_long_heavy")
THRESH_H_H1 = 0.05
THRESH_H_H3_SELF = 0.10
THRESH_H_H3_ARCHIVE = 0.20

G1_EVIDENCE = (
    "`git diff --name-status --diff-filter=MD 29fcbc8..HEAD` 的结果只有 "
    "`README.md`、`docs-4v4/results-v2/AUDIT_v2.md`、`docs-4v4/results-v2/PREREG_v2.md`、"
    "`docs-4v4/面向混合负载的AIOS请求调度优化（长版）.{md,tex,pdf}`；**没有任何 .py / .yaml 被修改或删除**。"
    "E3f/E3h 脚本从 `experiments_aging.py`（未修改）导入 `CALIBRATION_SEED_OFFSET`、"
    "`CONDITIONS`、`CONFIG_DIR`，并使用未修改的 `runner` / `metrics` / `predictors` / `scenario`。"
)


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _quantile(values: Sequence[float], q: float) -> Optional[float]:
    data = sorted(values)
    if not data:
        return None
    if len(data) == 1:
        return data[0]
    pos = q * (len(data) - 1)
    low = int(pos)
    high = min(low + 1, len(data) - 1)
    frac = pos - low
    return data[low] + (data[high] - data[low]) * frac


def _describe(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    data = [float(v) for v in values if v is not None]
    if not data:
        return {"n": 0, "mean": None, "median": None, "p05": None, "p95": None,
                "min": None, "max": None}
    return {
        "n": len(data),
        "mean": round(fmean(data), 6),
        "median": round(median(data), 6),
        "p05": round(_quantile(data, 0.05), 6),
        "p95": round(_quantile(data, 0.95), 6),
        "min": round(min(data), 6),
        "max": round(max(data), 6),
    }


def _read_runs(path: Path) -> Dict[Tuple[str, str, int], Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return {(row["scenario"], row["label"], int(row["seed"])): row
                for row in csv.DictReader(fh)}


def _read_column(path: Path, column: str) -> List[float]:
    values: List[float] = []
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            value = _f(row.get(column))
            if value is not None:
                values.append(value)
    return values


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _rel_dev(target: Optional[float], base: Optional[float]) -> Optional[float]:
    if target is None or base is None or base == 0:
        return None
    return abs(target - base) / base


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    parser.add_argument("--g1-result", choices=("未核对", "通过", "不通过"), default="未核对",
                        help="G-1 代码漂移门由仓库外的只读 git 核对后人工传入；脚本不调用 git。")
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)
    gate_g1 = args.g1_result

    s1 = _read_runs(S1_RUNS)
    s2 = _read_runs(S2_RUNS)
    with E3_RAW.open(encoding="utf-8", newline="") as fh:
        e3 = {(row["scenario"], row["label"], int(row["seed"])): row
              for row in csv.DictReader(fh)}
    s2_summary = json.loads(S2_SUMMARY.read_text(encoding="utf-8"))
    s1_summary = json.loads(S1_SUMMARY.read_text(encoding="utf-8"))

    keys = sorted(set(s1) | set(s2))
    gate0_reasons: List[str] = []
    if len(s2) != 96:
        gate0_reasons.append(f"S2 行数 {len(s2)} != 96")
    if set(s1) != set(s2):
        gate0_reasons.append("S1 与 S2 的单元集合不一致")
    for key, row in s2.items():
        if row.get("delivered") != row.get("requests"):
            gate0_reasons.append(f"{key} delivered={row.get('delivered')}/{row.get('requests')}")
    if s2_summary.get("anomalies"):
        gate0_reasons.append(f"S2 anomalies {len(s2_summary['anomalies'])} 条")
    if s2_summary.get("runs") != 96:
        gate0_reasons.append(f"S2 summary runs={s2_summary.get('runs')}")
    e3_column_mismatch = 0
    for key in keys:
        a = _f(s1.get(key, {}).get("e3_response_mean"))
        b = _f(s2.get(key, {}).get("e3_response_mean"))
        if a != b:
            e3_column_mismatch += 1
    if e3_column_mismatch:
        gate0_reasons.append(f"e3_response_mean 列与 S1 不一致 {e3_column_mismatch} 处")
    gate0 = not gate0_reasons

    cells: List[Dict[str, Any]] = []
    for key in keys:
        scenario, label, seed = key
        v1 = _f(s1.get(key, {}).get("response_mean"))
        v2 = _f(s2.get(key, {}).get("response_mean"))
        v3 = _f(e3.get(key, {}).get("response_mean"))
        cells.append({
            "scenario": scenario,
            "label": label,
            "seed": seed,
            "s1_response_mean": v1,
            "s2_response_mean": v2,
            "e3_response_mean": v3,
            "d_s2_s1": None if _rel_dev(v2, v1) is None else round(_rel_dev(v2, v1), 6),
            "d_s2_e3": None if _rel_dev(v2, v3) is None else round(_rel_dev(v2, v3), 6),
            "d_s1_e3": None if _rel_dev(v1, v3) is None else round(_rel_dev(v1, v3), 6),
        })

    def _cells(scenario: Optional[str] = None, seed: Optional[int] = None,
               label: Optional[str] = None) -> List[Dict[str, Any]]:
        out = cells
        if scenario is not None:
            out = [c for c in out if c["scenario"] == scenario]
        if seed is not None:
            out = [c for c in out if c["seed"] == seed]
        if label is not None:
            out = [c for c in out if c["label"] == label]
        return out

    def _series(rows: List[Dict[str, Any]], column: str) -> List[float]:
        return [float(row[column]) for row in rows if row[column] is not None]

    overall_s2_s1 = _describe(_series(cells, "d_s2_s1"))
    h_h1 = overall_s2_s1["median"] is not None and overall_s2_s1["median"] <= THRESH_H_H1

    per_scenario: Dict[str, Dict[str, Any]] = {}
    for scenario in SCENARIOS:
        rows = _cells(scenario=scenario)
        d_self = _describe(_series(rows, "d_s2_s1"))
        d_arch = _describe(_series(rows, "d_s2_e3"))
        per_scenario[scenario] = {
            "n": len(rows),
            "d_s2_s1": d_self,
            "d_s2_e3": d_arch,
            "mean_self_lt_archive": bool(d_self["mean"] is not None and d_arch["mean"] is not None
                                         and d_self["mean"] < d_arch["mean"]),
        }
    h_h2 = per_scenario["v2_continuous_overload"]["mean_self_lt_archive"]
    h_h2b = per_scenario["v2_continuous_long_heavy"]["mean_self_lt_archive"]

    seed0_rows = _cells(scenario="v2_continuous_overload", seed=0)
    seed0_self = _describe(_series(seed0_rows, "d_s2_s1"))
    seed0_arch = _describe(_series(seed0_rows, "d_s2_e3"))
    if not gate0:
        h_h3 = {"verdict": "不可判定（G-0 未通过）"}
    elif gate_g1 != "通过":
        h_h3 = {"verdict": f"不可判定（G-1 = {gate_g1}）"}
    elif seed0_self["median"] is not None and seed0_arch["median"] is not None \
            and seed0_self["median"] <= THRESH_H_H3_SELF \
            and seed0_arch["median"] >= THRESH_H_H3_ARCHIVE:
        h_h3 = {"verdict": "归档侧异常得到支持"}
    elif seed0_self["median"] is not None and seed0_self["median"] > THRESH_H_H3_SELF:
        h_h3 = {"verdict": "会话间噪声已足以产生该量级"}
    else:
        h_h3 = {"verdict": "只记录，不判定"}
    h_h3.update({
        "type": "验证性（条件于 G-1 通过）",
        "n": len(seed0_rows),
        "median_d_s2_s1": seed0_self["median"],
        "median_d_s2_e3": seed0_arch["median"],
        "threshold_self": THRESH_H_H3_SELF,
        "threshold_archive": THRESH_H_H3_ARCHIVE,
    })

    per_seed: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        for seed in sorted({c["seed"] for c in _cells(scenario=scenario)}):
            rows = _cells(scenario=scenario, seed=seed)
            per_seed.append({
                "scenario": scenario,
                "seed": seed,
                "n": len(rows),
                "median_d_s2_s1": _describe(_series(rows, "d_s2_s1"))["median"],
                "median_d_s2_e3": _describe(_series(rows, "d_s2_e3"))["median"],
                "mean_d_s2_s1": _describe(_series(rows, "d_s2_s1"))["mean"],
                "mean_d_s2_e3": _describe(_series(rows, "d_s2_e3"))["mean"],
            })

    ratio4_rows = _cells(scenario="v2_continuous_long_heavy", label="ratio_4")
    ratio4 = {
        "s1_mean": _describe([c["s1_response_mean"] for c in ratio4_rows])["mean"],
        "s2_mean": _describe([c["s2_response_mean"] for c in ratio4_rows])["mean"],
        "e3_mean": _describe([c["e3_response_mean"] for c in ratio4_rows])["mean"],
        "cells": ratio4_rows,
    }

    channels: Dict[str, Any] = {}
    for column in ("arrival_dev_ms", "service_error_ms"):
        a = _read_column(S1_REQUESTS, column)
        b = _read_column(S2_REQUESTS, column)
        channels[column] = {
            "s1": _describe(a),
            "s2": _describe(b),
            "median_diff_ms": None if not a or not b else round(median(b) - median(a), 6),
            "p95_diff_ms": None if not a or not b
            else round(_quantile(b, 0.95) - _quantile(a, 0.95), 6),
        }
    idle_s1 = [value for value in (_f(row.get("idle_ratio")) for row in s1.values())
               if value is not None]
    idle_s2 = [value for value in (_f(row.get("idle_ratio")) for row in s2.values())
               if value is not None]
    channels["idle_ratio"] = {
        "s1": _describe(idle_s1),
        "s2": _describe(idle_s2),
        "median_diff": None if not idle_s1 or not idle_s2
        else round(median(idle_s2) - median(idle_s1), 6),
        "p95_diff": None if not idle_s1 or not idle_s2
        else round(_quantile(idle_s2, 0.95) - _quantile(idle_s1, 0.95), 6),
    }

    payload = {
        "gate_g0": {"passed": gate0, "reasons": gate0_reasons},
        "gate_g1": {"result": gate_g1, "recorded_externally": True, "evidence": G1_EVIDENCE,
                    "note": "由仓库外的只读 git 命令核对后人工传入；脚本本身不调用 git。"},
        "overall": {
            "n_cells": len(cells),
            "d_s2_s1": overall_s2_s1,
            "d_s2_e3": _describe(_series(cells, "d_s2_e3")),
            "d_s1_e3": _describe(_series(cells, "d_s1_e3")),
        },
        "per_scenario": per_scenario,
        "per_seed": per_seed,
        "hypotheses": {
            "H-H1": {"type": "验证性", "median_d_s2_s1": overall_s2_s1["median"],
                     "threshold": THRESH_H_H1, "passed": bool(h_h1)},
            "H-H2": {"type": "验证性", "scenario": "v2_continuous_overload",
                     "mean_d_s2_s1": per_scenario["v2_continuous_overload"]["d_s2_s1"]["mean"],
                     "mean_d_s2_e3": per_scenario["v2_continuous_overload"]["d_s2_e3"]["mean"],
                     "passed": bool(h_h2)},
            "H-H2b": {"type": "验证性", "scenario": "v2_continuous_long_heavy",
                      "mean_d_s2_s1": per_scenario["v2_continuous_long_heavy"]["d_s2_s1"]["mean"],
                      "mean_d_s2_e3": per_scenario["v2_continuous_long_heavy"]["d_s2_e3"]["mean"],
                      "passed": bool(h_h2b)},
            "H-H3": h_h3,
            "H-H4": {"type": "探索性", "long_heavy_ratio_4": ratio4},
            "H-H5": {"type": "探索性", "channels": channels},
        },
        "session_meta": {
            "s1_summary_runs": s1_summary.get("runs"),
            "s2_summary_runs": s2_summary.get("runs"),
            "s1_per_request_rows": s1_summary.get("per_request_rows"),
            "s2_per_request_rows": s2_summary.get("per_request_rows"),
        },
        "cells": cells,
    }
    (out_root / "compare.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3h：两次独立会话的逐单元对比（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3h（写于运行之前）；脚本 "
                 "`benchmark/experiments_aging_session_compare.py`。")
    lines.append("**只读对比：S1 = E3f 归档 `aging-arrival/`，S2 = 本轮 `aging-arrival-2/`；"
                 "不修改任何既有归档，不调用真实 API。**")
    lines.append("")
    lines.append("## 零、自检门")
    lines.append("")
    lines.append(f"- **G-0**：S2 行数 `{len(s2)}`、`anomalies` `{len(s2_summary.get('anomalies', []))}` 条、"
                 f"`delivered == requests` 全部成立、`e3_response_mean` 与 S1 不一致 "
                 f"`{e3_column_mismatch}` 处 → 通过 = **{'是' if gate0 else '否'}**。")
    if gate0_reasons:
        for reason in gate0_reasons:
            lines.append(f"  - {reason}")
    lines.append(f"- **G-1（代码漂移门）**：核对结果 = **{gate_g1}**（由仓库外的只读 git 命令核对后"
                 f"传入，脚本不调用 git）。{G1_EVIDENCE}")
    lines.append("")
    lines.append("## 一、逐单元相对偏差")
    lines.append("")
    lines.append("`d(S2,S1)` 以 S1 为分母；`d(S2,E3)` 以 E3 归档为分母；`d(S1,E3)` 即 E3f 的 "
                 "`rel_dev_vs_e3`。")
    lines.append("")
    lines.append("| 量 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, stats in (("d(S2,S1) 全集", overall_s2_s1),
                        ("d(S2,E3) 全集", payload["overall"]["d_s2_e3"]),
                        ("d(S1,E3) 全集", payload["overall"]["d_s1_e3"])):
        lines.append(f"| {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
                     f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | "
                     f"{_fmt(stats['max'])} |")
    lines.append("")
    lines.append("## 二、分场景")
    lines.append("")
    lines.append("| 场景 | n | d(S2,S1) 均值 | d(S2,S1) 中位 | d(S2,E3) 均值 | d(S2,E3) 中位 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for scenario in SCENARIOS:
        info = per_scenario[scenario]
        lines.append(f"| {scenario} | {info['n']} | {_fmt(info['d_s2_s1']['mean'])} | "
                     f"{_fmt(info['d_s2_s1']['median'])} | {_fmt(info['d_s2_e3']['mean'])} | "
                     f"{_fmt(info['d_s2_e3']['median'])} |")
    lines.append("")
    lines.append("## 三、分种子（探索性上下文，用于读 H-H3）")
    lines.append("")
    lines.append("| 场景 | 种子 | n | d(S2,S1) 中位 | d(S2,E3) 中位 | d(S2,S1) 均值 | d(S2,E3) 均值 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in per_seed:
        lines.append(f"| {item['scenario']} | {item['seed']} | {item['n']} | "
                     f"{_fmt(item['median_d_s2_s1'])} | {_fmt(item['median_d_s2_e3'])} | "
                     f"{_fmt(item['mean_d_s2_s1'])} | {_fmt(item['mean_d_s2_e3'])} |")
    lines.append("")
    lines.append("## 四、判据")
    lines.append("")
    lines.append(f"- **H-H1（验证性）**：96 单元 `d(S2,S1)` 中位 `{_fmt(overall_s2_s1['median'])}` "
                 f"≤ {THRESH_H_H1} → **{'成立' if h_h1 else '不成立'}**。")
    lines.append(f"- **H-H2（验证性，overload）**：均值 "
                 f"`{_fmt(per_scenario['v2_continuous_overload']['d_s2_s1']['mean'])}` vs "
                 f"`{_fmt(per_scenario['v2_continuous_overload']['d_s2_e3']['mean'])}` → "
                 f"**{'成立' if h_h2 else '不成立'}**。")
    lines.append(f"- **H-H2b（验证性，long_heavy）**：均值 "
                 f"`{_fmt(per_scenario['v2_continuous_long_heavy']['d_s2_s1']['mean'])}` vs "
                 f"`{_fmt(per_scenario['v2_continuous_long_heavy']['d_s2_e3']['mean'])}` → "
                 f"**{'成立' if h_h2b else '不成立'}**。")
    lines.append(f"- **H-H3（验证性，条件于 G-1）**：overload 种子 0 的 `{len(seed0_rows)}` 个单元，"
                 f"`median d(S2,S1)` = `{_fmt(seed0_self['median'])}`（阈值 ≤ {THRESH_H_H3_SELF}）、"
                 f"`median d(S2,E3)` = `{_fmt(seed0_arch['median'])}`（阈值 ≥ "
                 f"{THRESH_H_H3_ARCHIVE}） → **{h_h3['verdict']}**。")
    lines.append("- H-H1 / H-H2 / H-H2b / H-H3 共用同一份 S2 数据、不独立；未做多重比较校正，"
                 "各假设分别报告。")
    lines.append("")
    lines.append("## 五、H-H4（探索性）：long_heavy 的 ratio_4")
    lines.append("")
    lines.append(f"条件均值：S1 `{_fmt(ratio4['s1_mean'], 3)}` ms、S2 `{_fmt(ratio4['s2_mean'], 3)}` ms、"
                 f"E3 归档 `{_fmt(ratio4['e3_mean'], 3)}` ms。**只记录，不判定。**")
    lines.append("")
    lines.append("| 种子 | S1 ms | S2 ms | E3 ms | d(S2,S1) | d(S2,E3) |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for cell in ratio4["cells"]:
        lines.append(f"| {cell['seed']} | {_fmt(cell['s1_response_mean'], 3)} | "
                     f"{_fmt(cell['s2_response_mean'], 3)} | {_fmt(cell['e3_response_mean'], 3)} | "
                     f"{_fmt(cell['d_s2_s1'])} | {_fmt(cell['d_s2_e3'])} |")
    lines.append("")
    lines.append("## 六、H-H5（探索性）：结构通道的会话间差异")
    lines.append("")
    lines.append("| 量 | S1 n | S1 中位 | S1 p95 | S2 n | S2 中位 | S2 p95 | 中位差 | p95 差 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, info in channels.items():
        a, b = info["s1"], info["s2"]
        diff_median = info.get("median_diff_ms", info.get("median_diff"))
        diff_p95 = info.get("p95_diff_ms", info.get("p95_diff"))
        lines.append(f"| {name} | {a['n']} | {_fmt(a['median'])} | {_fmt(a['p95'])} | "
                     f"{b['n']} | {_fmt(b['median'])} | {_fmt(b['p95'])} | "
                     f"{_fmt(diff_median)} | {_fmt(diff_p95)} |")
    lines.append("")
    lines.append("**只记录，不判定。**")
    lines.append("")
    lines.append("## 七、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.experiments_aging_arrival \\")
    lines.append("  --out docs-4v4/results-v2/aging-arrival-2 \\")
    lines.append("  --tmp .v3_tmp_aging_arrival_2 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/aging_arrival_session2_run.log")
    lines.append("PYTHONUTF8=1 python -m benchmark.experiments_aging_session_compare \\")
    lines.append("  --g1-result 通过 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/aging_session_compare_run.log")
    lines.append("```")
    lines.append("")
    lines.append("`--g1-result` 传入前必须先执行 `git diff --name-status --diff-filter=MD "
                 "29fcbc8..HEAD` 并逐个判定改动是否处在运行路径上。")
    lines.append("")
    lines.append("## 八、局限")
    lines.append("")
    lines.append("- 两次会话都在同一台机器、同一份代码上运行，因此本轮只能度量"
                 "**同机不同会话**的变异，不能度量跨机器或跨环境的变异。")
    lines.append("- `aging-arrival-2/summary.md` 由未修改的 E3f 脚本生成，标题与假设编号沿用 E3f；"
                 "本轮结论一律以本文件为准。")
    lines.append("- S1 与 S2 都各是一次会话；`d(S2,S1)` 的抽样自由度只有 2 个会话，"
                 "无法给出会话间变异的置信区间。")
    lines.append("")
    (out_root / "compare.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[compare] cells={len(cells)} gate_g0={gate0} gate_g1={gate_g1}")
    print(f"[compare] H-H1 median d(S2,S1)={overall_s2_s1['median']} passed={h_h1}")
    print(f"[compare] H-H2 overload passed={h_h2} "
          f"H-H2b long_heavy passed={h_h2b}")
    print(f"[compare] H-H3 verdict={h_h3['verdict']} "
          f"median_self={seed0_self['median']} median_archive={seed0_arch['median']}")
    print(f"[compare] wrote {out_root}")
    return 0 if gate0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
