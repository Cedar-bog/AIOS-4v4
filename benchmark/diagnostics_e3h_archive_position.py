"""E3h-post：E3 归档污染是否波及条件层面的结论（预注册见 PREREG_v2.md §E3h-post）。

**只读事后分析。** 读取 E3 归档、S1 = `aging-arrival/`、S2 = `aging-arrival-2/` 与
`aging_run_overload.log`（仅用于取归档运行序号），产物写到
`docs-4v4/results-v2/aging-archive-position/`；不改写任何既有归档，不发起任何运行。
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

S1_RUNS = Path("docs-4v4/results-v2/aging-arrival/runs.csv")
S1_REQUESTS = Path("docs-4v4/results-v2/aging-arrival/arrival.csv")
S2_RUNS = Path("docs-4v4/results-v2/aging-arrival-2/runs.csv")
S2_REQUESTS = Path("docs-4v4/results-v2/aging-arrival-2/arrival.csv")
E3_RAW = Path("docs-4v4/results-v2/aging/raw_runs.csv")
E3_OVERLOAD_LOG = Path("docs-4v4/results-v2/aging_run_overload.log")
OUT_ROOT = Path("docs-4v4/results-v2/aging-archive-position")

SCENARIO = "v2_continuous_overload"
THRESH_SPEARMAN = 0.9
THRESH_UNSTABLE = 0.10
RUN_LINE = re.compile(r"\[aging\] (\S+)/(\S+)/seed(\d+) response_mean=")


def _f(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _read_runs(path: Path) -> Dict[Tuple[str, str, int], Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return {(row["scenario"], row["label"], int(row["seed"])): row
                for row in csv.DictReader(fh)}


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


def _per_cell_request_medians(path: Path, keys: Sequence[Tuple[str, str, int]],
                              columns: Sequence[str]) -> Dict[Tuple[str, str, int], Dict[str, Optional[float]]]:
    wanted = set(keys)
    buckets: Dict[Tuple[str, str, int], Dict[str, List[float]]] = {
        key: {column: [] for column in columns} for key in keys}
    with path.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["scenario"], row["label"], int(row["seed"]))
            if key not in wanted:
                continue
            for column in columns:
                value = _f(row.get(column))
                if value is not None:
                    buckets[key][column].append(value)
    return {key: {column: (round(median(values), 4) if values else None)
                  for column, values in columns_map.items()}
            for key, columns_map in buckets.items()}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    e3 = _read_runs(E3_RAW)
    s1 = _read_runs(S1_RUNS)
    s2 = _read_runs(S2_RUNS)

    labels = sorted({key[1] for key in e3 if key[0] == SCENARIO})
    seeds = sorted({key[2] for key in e3 if key[0] == SCENARIO})

    def _mean(frame: Dict[Tuple[str, str, int], Dict[str, str]], label: str,
              seed: Optional[int] = None) -> Optional[float]:
        values = []
        for s in seeds:
            if seed is not None and s != seed:
                continue
            value = _f(frame.get((SCENARIO, label, s), {}).get("response_mean"))
            if value is not None:
                values.append(value)
        return fmean(values) if values else None

    cond_rows: List[Dict[str, Any]] = []
    for label in labels:
        cond_rows.append({
            "label": label,
            "e3_mean": _mean(e3, label),
            "s1_mean": _mean(s1, label),
            "s2_mean": _mean(s2, label),
        })
    seed0_rows: List[Dict[str, Any]] = []
    for label in labels:
        seed0_rows.append({
            "label": label,
            "e3": _f(e3.get((SCENARIO, label, 0), {}).get("response_mean")),
            "s1": _f(s1.get((SCENARIO, label, 0), {}).get("response_mean")),
            "s2": _f(s2.get((SCENARIO, label, 0), {}).get("response_mean")),
        })

    rho_e3_s1 = _spearman([r["e3_mean"] for r in cond_rows], [r["s1_mean"] for r in cond_rows])
    rho_e3_s2 = _spearman([r["e3_mean"] for r in cond_rows], [r["s2_mean"] for r in cond_rows])
    rho_s1_s2 = _spearman([r["s1_mean"] for r in cond_rows], [r["s2_mean"] for r in cond_rows])
    h_p1 = bool(rho_e3_s1 is not None and rho_e3_s2 is not None
                and rho_e3_s1 >= THRESH_SPEARMAN and rho_e3_s2 >= THRESH_SPEARMAN)

    rho_seed0 = _spearman([r["e3"] for r in seed0_rows], [r["s2"] for r in seed0_rows])
    h_p2 = bool(rho_seed0 is not None and rho_seed0 >= THRESH_SPEARMAN)

    order: List[Tuple[str, str, int]] = []
    for line in E3_OVERLOAD_LOG.read_text(encoding="utf-8").splitlines():
        match = RUN_LINE.match(line)
        if match:
            order.append((SCENARIO, match.group(2), int(match.group(3))))
    position_rows: List[Dict[str, Any]] = []
    for index, key in enumerate(order):
        v2 = _f(s2.get(key, {}).get("response_mean"))
        v3 = _f(e3.get(key, {}).get("response_mean"))
        position_rows.append({
            "index": index,
            "label": key[1],
            "seed": key[2],
            "e3": v3,
            "s2": v2,
            "q": None if not v3 or v2 is None else round(v2 / v3, 6),
        })
    q_all = [row["q"] for row in position_rows if row["q"] is not None]
    q_first = [row["q"] for row in position_rows[:15] if row["q"] is not None]
    q_rest = [row["q"] for row in position_rows[15:] if row["q"] is not None]
    rho_pos_q = _spearman([float(row["index"]) for row in position_rows if row["q"] is not None],
                          [row["q"] for row in position_rows if row["q"] is not None])

    unstable_keys: List[Tuple[str, str, int]] = []
    unstable_rows: List[Dict[str, Any]] = []
    for key in sorted(set(s1) & set(s2)):
        v1 = _f(s1[key].get("response_mean"))
        v2 = _f(s2[key].get("response_mean"))
        if v1 is None or v2 is None or v1 == 0:
            continue
        dev = abs(v2 - v1) / v1
        if dev > THRESH_UNSTABLE:
            unstable_keys.append(key)
            unstable_rows.append({
                "scenario": key[0],
                "label": key[1],
                "seed": key[2],
                "s1": v1,
                "s2": v2,
                "d_s2_s1": round(dev, 6),
                "s1_idle_ratio": _f(s1[key].get("idle_ratio")),
                "s2_idle_ratio": _f(s2[key].get("idle_ratio")),
            })
    columns = ("sched_wait_ms", "service_error_ms")
    s1_req = _per_cell_request_medians(S1_REQUESTS, unstable_keys, columns)
    s2_req = _per_cell_request_medians(S2_REQUESTS, unstable_keys, columns)
    for row in unstable_rows:
        key = (row["scenario"], row["label"], row["seed"])
        row["s1_request_medians"] = s1_req.get(key, {})
        row["s2_request_medians"] = s2_req.get(key, {})

    payload = {
        "scope": SCENARIO,
        "labels": labels,
        "seeds": seeds,
        "condition_means": cond_rows,
        "seed0": seed0_rows,
        "hypotheses": {
            "H-P1": {"type": "验证性", "spearman_e3_s1": rho_e3_s1,
                     "spearman_e3_s2": rho_e3_s2, "spearman_s1_s2": rho_s1_s2,
                     "threshold": THRESH_SPEARMAN, "passed": h_p1},
            "H-P2": {"type": "验证性", "spearman_e3_s2_seed0": rho_seed0,
                     "threshold": THRESH_SPEARMAN, "passed": h_p2},
            "H-P3": {"type": "探索性", "n_positions": len(position_rows),
                     "spearman_index_q": rho_pos_q,
                     "q_median_first15": round(median(q_first), 6) if q_first else None,
                     "q_median_rest45": round(median(q_rest), 6) if q_rest else None,
                     "q_median_all": round(median(q_all), 6) if q_all else None},
            "H-P4": {"type": "探索性", "threshold": THRESH_UNSTABLE,
                     "cells": unstable_rows},
        },
        "positions": position_rows,
    }
    (out_root / "archive_position.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3h-post：E3 归档污染是否波及条件层面的结论（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3h-post（写于本分析运行之前）；脚本 "
                 "`benchmark/diagnostics_e3h_archive_position.py`。")
    lines.append("**只读事后分析：E3 归档 vs S1 = `aging-arrival/` vs S2 = `aging-arrival-2/`；"
                 "不修改任何既有归档，不发起任何运行。**")
    lines.append("")
    lines.append("## 一、overload 条件均值（跨 5 个种子）")
    lines.append("")
    lines.append("| 条件 | E3 归档 ms | S1 ms | S2 ms | S2/E3 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for row in cond_rows:
        ratio = None if not row["e3_mean"] else row["s2_mean"] / row["e3_mean"]
        lines.append(f"| {row['label']} | {_fmt(row['e3_mean'], 3)} | {_fmt(row['s1_mean'], 3)} | "
                     f"{_fmt(row['s2_mean'], 3)} | {_fmt(ratio)} |")
    lines.append("")
    lines.append(f"- `Spearman(E3, S1)` = `{_fmt(rho_e3_s1)}`，"
                 f"`Spearman(E3, S2)` = `{_fmt(rho_e3_s2)}`，"
                 f"`Spearman(S1, S2)` = `{_fmt(rho_s1_s2)}`。")
    lines.append(f"- **H-P1（验证性）**：两者均 ≥ {THRESH_SPEARMAN} → "
                 f"**{'成立' if h_p1 else '不成立'}**。")
    lines.append("")
    lines.append("## 二、overload 种子 0（污染最重的批次）")
    lines.append("")
    lines.append("| 条件 | E3 归档 ms | S1 ms | S2 ms |")
    lines.append("| --- | --- | --- | --- |")
    for row in seed0_rows:
        lines.append(f"| {row['label']} | {_fmt(row['e3'], 3)} | {_fmt(row['s1'], 3)} | "
                     f"{_fmt(row['s2'], 3)} |")
    lines.append("")
    lines.append(f"- `Spearman(E3, S2)` = `{_fmt(rho_seed0)}`。")
    lines.append(f"- **H-P2（验证性）**：≥ {THRESH_SPEARMAN} → "
                 f"**{'成立' if h_p2 else '不成立'}**。")
    lines.append("")
    lines.append("## 三、H-P3（探索性）：`q = S2/E3` 随归档运行序号")
    lines.append("")
    lines.append(f"- 归档 overload 共 `{len(position_rows)}` 次运行；`Spearman(序号, q)` = "
                 f"`{_fmt(rho_pos_q)}`。")
    lines.append(f"- 前 15 次的 `q` 中位 `{_fmt(median(q_first) if q_first else None)}`，"
                 f"后 45 次的 `q` 中位 `{_fmt(median(q_rest) if q_rest else None)}`，"
                 f"全集 `{_fmt(median(q_all) if q_all else None)}`。")
    lines.append("")
    lines.append("**只记录，不判定。** 归档没有逐次墙钟时间戳，因此本走势**不能**用来证实"
                 "「并发负载」这一具体成因。")
    lines.append("")
    lines.append("| 序号 | 条件 | 种子 | E3 ms | S2 ms | q |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for row in position_rows:
        lines.append(f"| {row['index']} | {row['label']} | {row['seed']} | {_fmt(row['e3'], 3)} | "
                     f"{_fmt(row['s2'], 3)} | {_fmt(row['q'])} |")
    lines.append("")
    lines.append("## 四、H-P4（探索性）：两次会话间偏差 > 0.10 的单元")
    lines.append("")
    if not unstable_rows:
        lines.append("无。")
    else:
        lines.append("| 单元 | S1 ms | S2 ms | d(S2,S1) | S1 idle_ratio | S2 idle_ratio | "
                     "S1 sched_wait 中位 | S2 sched_wait 中位 | S1 service_error 中位 | "
                     "S2 service_error 中位 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in unstable_rows:
            a = row["s1_request_medians"]
            b = row["s2_request_medians"]
            lines.append(
                f"| {row['scenario']}/{row['label']}/seed{row['seed']} | {_fmt(row['s1'], 3)} | "
                f"{_fmt(row['s2'], 3)} | {_fmt(row['d_s2_s1'])} | {_fmt(row['s1_idle_ratio'])} | "
                f"{_fmt(row['s2_idle_ratio'])} | {_fmt(a.get('sched_wait_ms'), 3)} | "
                f"{_fmt(b.get('sched_wait_ms'), 3)} | {_fmt(a.get('service_error_ms'), 3)} | "
                f"{_fmt(b.get('service_error_ms'), 3)} |")
    lines.append("")
    lines.append("**只记录，不判定。**")
    lines.append("")
    lines.append("## 五、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3h_archive_position 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3h_archive_position_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 六、局限")
    lines.append("")
    lines.append("- 本节只覆盖 `v2_continuous_overload`；`long_heavy` 未被 E3h 判定为污染，"
                 "因此不在本节范围内。")
    lines.append("- 秩相关对 12 个条件只有 12 个数据点，`≥ 0.9` 的门槛是一个粗筛，"
                 "不能替代逐条件的配对检验。")
    lines.append("- 归档运行序号取自 `aging_run_overload.log` 的行序，"
                 "该日志没有时间戳，序号只代表执行顺序。")
    lines.append("")
    (out_root / "archive_position.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[position] labels={len(labels)} positions={len(position_rows)}")
    print(f"[position] H-P1 spearman(E3,S1)={rho_e3_s1} spearman(E3,S2)={rho_e3_s2} passed={h_p1}")
    print(f"[position] H-P2 spearman_seed0(E3,S2)={rho_seed0} passed={h_p2}")
    print(f"[position] H-P3 spearman(index,q)={rho_pos_q} "
          f"q_first15={median(q_first) if q_first else None} "
          f"q_rest45={median(q_rest) if q_rest else None}")
    print(f"[position] H-P4 unstable cells={len(unstable_rows)}")
    print(f"[position] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
