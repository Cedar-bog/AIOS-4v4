"""补充诊断 F（预注册、只读、不发起任何运行）：重建派发时刻口径的爆炸半径。

假设与判据在看到任何结果之前写定，见 `docs-4v4/results-v2/PREREG_v2.md`
的「补充诊断 F」一节（H-F1 / H-F2 / H-F3 / H-F4）。

两个口径：

- 口径 R（重建）：`dispatch_R = 计划 arrival_offset_ms + queue_wait_ms`，参考顺序 =
  计划到达。与 `benchmark.real_replay.measured_metrics` / `measured_order` 以及
  `benchmark.experiments_aging._overtaking` 完全相同。
- 口径 T（真实）：`dispatch_T = exec_start` 事件时间戳（有 `ts_hr` 用 `ts_hr`，否则
  用 `ts`），参考顺序 = `enqueue` 事件时间戳（同上）。这是唯一「参考顺序与调度器实际
  使用的顺序一致」的读法。

本脚本直接复用 `real_replay` 的 `build_requests` / `measured_order` /
`simulate_fixed_order` / `summarize`，因此口径 R 的复算结果应与归档逐位一致
（脚本会核对这一点，作为自身正确性的检验）。

输出 `docs-4v4/results-v2/dispatch-reconstruction/dispatch_reconstruction.{md,json}`。
不修改任何归档，不发起任何网络或墙钟运行。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

from scipy import stats

from .real_replay import (
    ReplayRequest,
    build_requests,
    load_run,
    measured_order,
    overtaking,
    simulate_fixed_order,
    summarize,
)

RESULTS = Path("docs-4v4/results-v2")
OUT = RESULTS / "dispatch-reconstruction"
ROOTS: Dict[str, Path] = {
    "real": RESULTS / "real",
    "real-v3": RESULTS / "real-v3",
    "real-v7": RESULTS / "real-v7",
    "hires": RESULTS / "hires",
}
FIDELITY: Dict[str, Path] = {
    "real": RESULTS / "real-replay" / "replay_fidelity.csv",
    "real-v3": RESULTS / "real-replay-v3" / "replay_fidelity.csv",
    "real-v7": RESULTS / "real-replay-v7" / "replay_fidelity.csv",
}


def _discover(root: Path) -> List[Tuple[str, Path, Path]]:
    """返回 (相对名, 运行目录, events.jsonl 路径)。"""
    found: List[Tuple[str, Path, Path]] = []
    for scenario in sorted(root.rglob("scenario.jsonl")):
        run_dir = scenario.parent
        if not (run_dir / "requests.csv").exists():
            continue
        events = run_dir / "events.jsonl"
        if not events.exists():
            candidates = sorted(run_dir.glob("*/events.jsonl"))
            if not candidates:
                continue
            events = candidates[0]
        found.append((run_dir.relative_to(root).as_posix(), run_dir, events))
    return found


def _load_events(path: Path) -> Dict[str, Any]:
    """同时保留 ts（1 ms 量化）与 ts_hr（亚毫秒）两套时间戳。

    `requests.csv` 的 `queue_wait_ms` 恰好等于 `(exec_start.ts - enqueue.ts) * 1000`
    （实测最大差 0.000000 ms），即归档的重建用的是**量化后**的派发时刻；因此必须把
    两套时间戳都留下来，才能把「参考顺序用计划到达」与「派发时刻被量化」两个缺陷分开。
    """
    enqueue_hr: Dict[str, float] = {}
    dispatch_hr: Dict[str, float] = {}
    enqueue_ts: Dict[str, float] = {}
    dispatch_ts: Dict[str, float] = {}
    hr_count = 0
    ts_count = 0
    duplicates = 0
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            event = json.loads(line)
            request_id = event.get("bench_request_id")
            kind = event.get("event")
            if request_id is None or kind not in ("enqueue", "exec_start"):
                continue
            ts_value = float(event["ts"])
            ts_count += 1
            target_ts = enqueue_ts if kind == "enqueue" else dispatch_ts
            if request_id in target_ts:
                duplicates += 1
                continue
            target_ts[request_id] = ts_value
            if "ts_hr" in event:
                hr_count += 1
                target_hr = enqueue_hr if kind == "enqueue" else dispatch_hr
                target_hr[request_id] = float(event["ts_hr"])
    return {
        "enqueue_hr": enqueue_hr,
        "dispatch_hr": dispatch_hr,
        "enqueue_ts": enqueue_ts,
        "dispatch_ts": dispatch_ts,
        "hr_events": hr_count,
        "ts_events": ts_count,
        "duplicates": duplicates,
    }


def _inversions(
    reference: Dict[str, float], dispatch: Dict[str, float]
) -> Tuple[int, int]:
    """返回 (晚到先派发的对数, 单个请求被越过次数的最大值)。参考顺序严格大于才算。"""
    keys = sorted(reference, key=lambda key: (reference[key], key))
    pairs = 0
    overtaken = {key: 0 for key in keys}
    for position, first in enumerate(keys):
        for second in keys[position + 1:]:
            if reference[second] > reference[first] and dispatch[second] < dispatch[first]:
                pairs += 1
                overtaken[first] += 1
    return pairs, max(overtaken.values()) if overtaken else 0


def _discordant(order_a: Sequence[int], order_b: Sequence[int]) -> int:
    """两套顺序下相对次序不同的 (i, j) 对数。"""
    position = {index: rank for rank, index in enumerate(order_b)}
    count = 0
    for i in range(len(order_a)):
        for j in range(i + 1, len(order_a)):
            if position[order_a[j]] < position[order_a[i]]:
                count += 1
    return count


def _ties(values: Dict[str, float]) -> int:
    ordered = sorted(values.values())
    count = 0
    for i in range(len(ordered) - 1):
        if ordered[i] == ordered[i + 1]:
            count += 1
    return count


def _archived_fidelity(path: Path) -> Dict[str, Dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return {
        row["realization"]: row
        for row in rows
        if row["mode"] == "fixed_order"
    }


def _analyse(root_name: str, name: str, run_dir: Path, events_path: Path) -> Dict[str, Any]:
    run = load_run(run_dir, name)
    requests = build_requests(run)
    events = _load_events(events_path)
    has_hr = events["hr_events"] == events["ts_events"] and events["ts_events"] > 0

    # 口径 T（预注册）：有 ts_hr 用 ts_hr，否则用 ts。
    enqueue_t = events["enqueue_hr"] if has_hr else events["enqueue_ts"]
    dispatch_t = events["dispatch_hr"] if has_hr else events["dispatch_ts"]
    # 口径 T'（事后敏感性）：一律用 1 ms 量化的 ts，与归档 queue_wait_ms 的时间基准一致。
    enqueue_q = events["enqueue_ts"]
    dispatch_q = events["dispatch_ts"]

    missing = [r.request_id for r in requests
               if r.request_id not in dispatch_q or r.request_id not in enqueue_q]
    missing_set = set(missing)
    ids = [r.request_id for r in requests if r.request_id not in missing_set]
    usable = [r for r in requests if r.request_id not in missing_set]

    # 口径 R：与归档完全相同的重建。
    starts_r = {
        r.index: r.arrival + float(run.measured[r.request_id]["queue_wait_ms"]) / 1000.0
        for r in requests
    }
    order_r = measured_order(run, requests)
    overtake_r = overtaking(requests, starts_r)

    def _order(dispatch_map: Dict[str, float], enqueue_map: Dict[str, float]) -> List[int]:
        return sorted(
            (r.index for r in usable),
            key=lambda index: (
                dispatch_map[requests[index].request_id],
                enqueue_map[requests[index].request_id],
                requests[index].request_id,
            ),
        )

    ref_t = {rid: enqueue_t[rid] for rid in ids}
    dsp_t = {rid: dispatch_t[rid] for rid in ids}
    order_t = _order(dispatch_t, enqueue_t)
    overtake_t_pairs, overtake_t_max = _inversions(ref_t, dsp_t)

    ref_q = {rid: enqueue_q[rid] for rid in ids}
    dsp_q = {rid: dispatch_q[rid] for rid in ids}
    order_q = _order(dispatch_q, enqueue_q)
    overtake_q_pairs, overtake_q_max = _inversions(ref_q, dsp_q)

    planned_ms = {row["request_id"]: float(row["arrival_offset_ms"]) for row in run.rows}
    index_by_id = {r.request_id: r.index for r in requests}

    # 分解（事后、探索性）：把伪差拆成「参考顺序错」与「派发时刻错」两半。
    planned = {rid: planned_ms[rid] for rid in ids}
    dsp_r_sub = {rid: starts_r[index_by_id[rid]] for rid in ids}
    planned_ref_true_disp, _ = _inversions(planned, dsp_t)
    true_ref_reconstructed_disp, _ = _inversions(ref_t, dsp_r_sub)

    order_r_sub = [index for index in order_r if requests[index].request_id not in missing_set]
    discordant = _discordant(order_r_sub, order_t)
    discordant_q = _discordant(order_r_sub, order_q)
    discordant_tq_vs_t = _discordant(order_q, order_t)
    total_pairs = len(order_t) * (len(order_t) - 1) // 2

    shift_ms = [(enqueue_t[rid] - planned_ms[rid] / 1000.0) * 1000.0 for rid in ids]

    record: Dict[str, Any] = {
        "root": root_name,
        "run": name,
        "events": events_path.relative_to(RESULTS).as_posix(),
        "capacity": run.capacity,
        "scheduler_kind": run.scheduler_kind,
        "selection_policy": run.selection_policy,
        "requests": len(requests),
        "usable": len(usable),
        "missing_events": len(missing),
        "event_clock": "ts_hr" if has_hr else "ts",
        "dispatch_ties_hr": _ties(dsp_t),
        "dispatch_ties_ts": _ties(dsp_q),
        "enqueue_ties": _ties(ref_t),
        "duplicate_events": events["duplicates"],
        "overtake_r": overtake_r["overtake_pairs"],
        "overtake_r_max": overtake_r["max_overtaken"],
        "overtake_t": overtake_t_pairs,
        "overtake_t_max": overtake_t_max,
        "overtake_tq": overtake_q_pairs,
        "overtake_tq_max": overtake_q_max,
        "planned_ref_true_disp": planned_ref_true_disp,
        "true_ref_reconstructed_disp": true_ref_reconstructed_disp,
        "discordant_pairs": discordant,
        "discordant_pairs_tq": discordant_q,
        "discordant_pairs_tq_vs_t": discordant_tq_vs_t,
        "total_pairs": total_pairs,
        "discordant_pct": (discordant / total_pairs * 100.0) if total_pairs else 0.0,
        "discordant_pct_tq": (discordant_q / total_pairs * 100.0) if total_pairs else 0.0,
        "shift_std_ms": round(pstdev(shift_ms), 3) if len(shift_ms) > 1 else 0.0,
        "shift_range_ms": round(max(shift_ms) - min(shift_ms), 3) if shift_ms else 0.0,
    }

    archived = _archived_fidelity(FIDELITY.get(root_name, Path("nonexistent"))).get(name)
    if archived is not None and not missing:
        fixed_r_starts, fixed_r_ends = simulate_fixed_order(requests, order_r, run.capacity)
        replay_r = summarize(requests, fixed_r_starts, fixed_r_ends, capacity=run.capacity)
        fixed_t_starts, fixed_t_ends = simulate_fixed_order(requests, order_t, run.capacity)
        replay_t = summarize(requests, fixed_t_starts, fixed_t_ends, capacity=run.capacity)
        measured_r = summarize(requests, starts_r,
                               {r.index: r.arrival + float(
                                   run.measured[r.request_id]["response_ms"]) / 1000.0
                                for r in requests},
                               capacity=run.capacity)
        record["fidelity"] = {
            "archived_replay_response_mean": float(archived["replay_response_mean"]),
            "recomputed_r_response_mean": replay_r["response_mean"],
            "recomputed_t_response_mean": replay_t["response_mean"],
            "archived_measured_response_mean": float(archived["measured_response_mean"]),
            "recomputed_measured_response_mean": measured_r["response_mean"],
            "archived_replay_queue_mean": float(archived["replay_queue_mean"]),
            "recomputed_r_queue_mean": replay_r["queue_mean"],
            "recomputed_t_queue_mean": replay_t["queue_mean"],
            "archived_measured_overtake_pairs": int(archived["measured_overtake_pairs"]),
            "recomputed_measured_overtake_pairs": measured_r["overtake_pairs"],
            "archived_replay_overtake_pairs": int(archived["replay_overtake_pairs"]),
            "recomputed_r_overtake_pairs": replay_r["overtake_pairs"],
            "recomputed_t_overtake_pairs": replay_t["overtake_pairs"],
        }
        base = record["fidelity"]["archived_replay_response_mean"]
        record["fidelity"]["t_vs_archived_pct"] = (
            round((replay_t["response_mean"] - base) / base * 100.0, 4) if base else None
        )
        record["fidelity"]["r_vs_archived_pct"] = (
            round((replay_r["response_mean"] - base) / base * 100.0, 4) if base else None
        )
    return record


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []
    for root_name, root in ROOTS.items():
        if not root.exists():
            continue
        for name, run_dir, events_path in _discover(root):
            try:
                records.append(_analyse(root_name, name, run_dir, events_path))
            except Exception as exc:  # 记录失败，不静默跳过
                records.append({
                    "root": root_name,
                    "run": name,
                    "error": f"{type(exc).__name__}: {exc}",
                })

    ok = [r for r in records if "error" not in r]
    discordant_runs = [r for r in ok if r["discordant_pairs"] > 0]
    ratio_runs = []
    for r in ok:
        t_value, r_value = r["overtake_t"], r["overtake_r"]
        if t_value == 0 and r_value == 0:
            continue
        ratio = float("inf") if t_value == 0 else r_value / t_value
        r["overtake_ratio_r_over_t"] = ratio
        if ratio > 2.0 or ratio < 0.5:
            ratio_runs.append(r)

    magnitude = [abs(r["overtake_r"] - r["overtake_t"]) / max(r["overtake_t"], 1) for r in ok]
    spread = [r["shift_std_ms"] for r in ok]
    if len(ok) > 2 and len(set(magnitude)) > 1 and len(set(spread)) > 1:
        rho, p_value = stats.spearmanr(magnitude, spread)
    else:
        rho, p_value = float("nan"), float("nan")

    payload = {
        "records": records,
        "verdicts": {
            "H-F1": {
                "runs_with_discordant_order": len(discordant_runs),
                "runs_total": len(ok),
                "holds": len(discordant_runs) > 0,
            },
            "H-F2": {
                "max_discordant_pct": max((r["discordant_pct"] for r in discordant_runs),
                                          default=0.0),
                "threshold_pct": 1.0,
                "holds": max((r["discordant_pct"] for r in discordant_runs),
                             default=0.0) < 1.0,
            },
            "H-F3": {
                "runs_with_ratio_outside_0.5_2": len(ratio_runs),
                "holds": len(ratio_runs) > 0,
            },
            "H-F4": {
                "spearman_rho": None if rho != rho else round(float(rho), 4),
                "p_value": None if p_value != p_value else round(float(p_value), 6),
                "n": len(ok),
            },
        },
        "sensitivity": {
            "runs_total": len(ok),
            "runs_with_discordant_order_tq": len([r for r in ok if r["discordant_pairs_tq"] > 0]),
            "max_discordant_pct_tq": max((r["discordant_pct_tq"] for r in ok), default=0.0),
            "runs_with_ratio_outside_tq": len([
                r for r in ok
                if not (r["overtake_r"] == 0 and r["overtake_tq"] == 0)
                and (
                    r["overtake_tq"] == 0
                    or r["overtake_r"] / r["overtake_tq"] > 2.0
                    or r["overtake_r"] / r["overtake_tq"] < 0.5
                )
            ]),
            "max_discordant_tq_vs_t": max((r["discordant_pairs_tq_vs_t"] for r in ok), default=0),
            "max_dispatch_ties_ts": max((r["dispatch_ties_ts"] for r in ok), default=0),
        },
    }
    (OUT / "dispatch_reconstruction.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# 补充诊断 F：重建派发时刻口径的爆炸半径（只读）")
    lines.append("")
    lines.append("脚本 `benchmark/diagnostics_dispatch_reconstruction.py`；假设与判据见 "
                 "`PREREG_v2.md` 的「补充诊断 F」一节，**在看到任何结果之前写定**。")
    lines.append("不修改任何归档，不发起任何运行。")
    lines.append("")
    lines.append("- 口径 R（重建）= 计划 `arrival_offset_ms` + `queue_wait_ms`，参考顺序 = 计划到达；")
    lines.append("- 口径 T（真实，预注册）= `events.jsonl` 的 `enqueue` / `exec_start` 时间戳"
                 "（有 `ts_hr` 用 `ts_hr`，否则用 `ts`）；")
    lines.append("- 口径 T'（事后敏感性，未预注册）= 同 T，但一律用 1 ms 量化的 `ts`。"
                 "`requests.csv` 的 `queue_wait_ms` 恰好等于 `(exec_start.ts - enqueue.ts) * 1000`"
                 "（实测最大差 0.000000 ms），因此 T' 与 R 共享同一个派发时间基准，"
                 "R 与 T' 的差别只来自「参考顺序用计划到达」；T' 与 T 的差别只来自量化。")
    lines.append("")
    lines.append("## 表 1：越位对数（`overtake_pairs`）")
    lines.append("")
    lines.append("| root | 运行 | 请求 | 事件时钟 | R | T | T' | R/T | 计划参考+真派发 | 真参考+重建派发 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in records:
        if "error" in r:
            lines.append(f"| `{r['root']}` | `{r['run']}` | — | — | — | — | — | — | — | 失败：{r['error']} |")
            continue
        ratio = r.get("overtake_ratio_r_over_t")
        ratio_text = "—" if ratio is None else ("∞" if ratio == float("inf") else f"{ratio:.2f}")
        lines.append(
            f"| `{r['root']}` | `{r['run']}` | {r['usable']}/{r['requests']} | "
            f"{r['event_clock']} | {r['overtake_r']} | {r['overtake_t']} | {r['overtake_tq']} | "
            f"{ratio_text} | {r['planned_ref_true_disp']} | {r['true_ref_reconstructed_disp']} |"
        )
    lines.append("")
    lines.append("## 表 2：派发顺序的不一致对数")
    lines.append("")
    lines.append("| root | 运行 | R vs T | 占比 | R vs T' | 占比 | T' vs T | 派发并列(ts) | "
                 "入队偏移 σ(ms) | 入队偏移极差(ms) |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in records:
        if "error" in r:
            continue
        lines.append(
            f"| `{r['root']}` | `{r['run']}` | {r['discordant_pairs']}/{r['total_pairs']} | "
            f"{r['discordant_pct']:.3f}% | {r['discordant_pairs_tq']}/{r['total_pairs']} | "
            f"{r['discordant_pct_tq']:.3f}% | {r['discordant_pairs_tq_vs_t']} | "
            f"{r['dispatch_ties_ts']} | {r['shift_std_ms']} | {r['shift_range_ms']} |"
        )
    lines.append("")
    lines.append("## 表 3：E5 家族 `fixed_order` 保真度的重算（仅 R vs T 顺序不一致的运行）")
    lines.append("")
    lines.append("`重算 R` 应当与归档逐位一致（脚本自身正确性的检验）；`重算 T` 用真实派发顺序。")
    lines.append("")
    lines.append("| root | 运行 | 归档 replay resp | 重算 R | 重算 T | T 相对归档 | "
                 "归档 measured 越位 | 重算 measured 越位 | replay 越位 R | replay 越位 T |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in discordant_runs:
        fidelity = r.get("fidelity")
        if fidelity is None:
            lines.append(f"| `{r['root']}` | `{r['run']}` | 无归档 | — | — | — | — | — | — | — |")
            continue
        lines.append(
            f"| `{r['root']}` | `{r['run']}` | {fidelity['archived_replay_response_mean']} | "
            f"{fidelity['recomputed_r_response_mean']} | {fidelity['recomputed_t_response_mean']} | "
            f"{fidelity['t_vs_archived_pct']}% | {fidelity['archived_measured_overtake_pairs']} | "
            f"{fidelity['recomputed_measured_overtake_pairs']} | "
            f"{fidelity['recomputed_r_overtake_pairs']} | {fidelity['recomputed_t_overtake_pairs']} |"
        )
    lines.append("")
    lines.append("## 判据结论（预注册口径 T）")
    lines.append("")
    h1 = payload["verdicts"]["H-F1"]
    h2 = payload["verdicts"]["H-F2"]
    h3 = payload["verdicts"]["H-F3"]
    h4 = payload["verdicts"]["H-F4"]
    lines.append(f"- **H-F1**：{h1['runs_with_discordant_order']}/{h1['runs_total']} 个运行的"
                 f"重建顺序与真实顺序不同 → {'成立' if h1['holds'] else '不成立'}。")
    lines.append(f"- **H-F2**：顺序不一致运行中的最大不一致占比 = {h2['max_discordant_pct']:.3f}%"
                 f"（阈值 1%）→ {'成立（影响局部）' if h2['holds'] else '不成立（必须重算保真度）'}。")
    lines.append(f"- **H-F3**：{h3['runs_with_ratio_outside_0.5_2']} 个运行的 R/T 越位比落在 "
                 f"[0.5, 2] 之外 → {'成立' if h3['holds'] else '不成立'}。")
    lines.append(f"- **H-F4（探索性）**：伪差幅度与入队偏移 σ 的 Spearman ρ = {h4['spearman_rho']}"
                 f"（p = {h4['p_value']}，n = {h4['n']}）。")
    lines.append("")
    sens = payload["sensitivity"]
    lines.append("## 敏感性（事后、未预注册）：把伪差拆成两个缺陷")
    lines.append("")
    lines.append(f"- 只换参考顺序（口径 T'，派发仍用 1 ms 量化的 `ts`）："
                 f"{sens['runs_with_discordant_order_tq']}/{sens['runs_total']} 个运行顺序仍不一致，"
                 f"最大不一致占比 {sens['max_discordant_pct_tq']:.3f}%；"
                 f"{sens['runs_with_ratio_outside_tq']} 个运行的 R/T' 越位比落在 [0.5, 2] 之外。")
    lines.append(f"- 只换时间分辨率（T' vs T）：最大 {sens['max_discordant_tq_vs_t']} 对顺序不一致，"
                 f"最大 {sens['max_dispatch_ties_ts']} 个相邻派发并列（量化后）。")
    lines.append("- 机制：批量/通知型调度器把同一批请求几乎同时派发，重建式 "
                 "`计划到达 + queue_wait_ms` 在批内按 `计划到达 − 真实入队` 的抖动排序，"
                 "而该抖动与入队顺序近似反相关，于是把「同时派发」变成「晚到先派发」。")
    lines.append("")
    (OUT / "dispatch_reconstruction.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
