"""只读诊断：实盘 `overtake_pairs` 的参考顺序到底是哪一个。

背景。`benchmark.experiments_aging._overtaking` 用 `scenario.jsonl` 的**计划**
`arrival_offset_ms` 作为参考顺序，用 `requests.csv` 的 `queue_wait_ms` 重建派发时刻
（`dispatch = arrival + queue_wait`），统计「晚到先派发」的对数。E3 归档里 `fifo` 的
`overtake_pairs` 为 20–406、`max_overtaken` 高达 26，而 FIFO 在结构上不可能重排等待队列，
因此该指标在实盘框架里测的不是策略重排。

本脚本不修改任何归档，只读 E8 的实盘运行（`docs-4v4/results-v2/hires/`），在**同一批运行**
上用四种口径重算越位对数：

- A：复刻 `_overtaking`（计划到达 + `queue_wait_ms`）。
- B：事件口径，参考顺序 = `enqueue` 的 `ts`，派发 = `exec_start` 的 `ts`。
- C：事件口径，参考顺序 = `enqueue` 的 `ts_hr`，派发 = `exec_start` 的 `ts_hr`。
- D：事件口径，参考顺序 = 计划 `arrival_offset_ms`，派发 = `exec_start` 的 `ts_hr`。

口径 C 是唯一「参考顺序与调度器实际使用的顺序一致」的读法。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HIRES = ROOT / "docs-4v4" / "results-v2" / "hires"
OUT = ROOT / "docs-4v4" / "results-v2" / "aging-replay" / "overtake_reference.md"

CONDITIONS = ("bounded_fifo", "bounded_hrrn_calibrated")
SEEDS = (0, 1, 2, 3, 4)


def _inversions(reference: dict[str, float], dispatch: dict[str, float]) -> tuple[int, int]:
    """返回 (晚到先派发的对数, 单个请求被越过次数的最大值)。"""
    keys = sorted(reference, key=lambda k: (reference[k], k))
    pairs = 0
    overtaken = {k: 0 for k in keys}
    for i, ki in enumerate(keys):
        for kj in keys[i + 1 :]:
            if reference[kj] > reference[ki] and dispatch[kj] < dispatch[ki]:
                pairs += 1
                overtaken[ki] += 1
    return pairs, max(overtaken.values()) if overtaken else 0


def _load(run_dir: Path) -> tuple[dict, dict, dict, dict]:
    planned: dict[str, float] = {}
    with (run_dir / "scenario.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            planned[row["request_id"]] = float(row["arrival_offset_ms"])

    queue_wait: dict[str, float] = {}
    with (run_dir / "requests.csv").open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            queue_wait[row["request_id"]] = float(row["queue_wait_ms"])

    enqueue_ts: dict[str, float] = {}
    enqueue_hr: dict[str, float] = {}
    dispatch_ts: dict[str, float] = {}
    dispatch_hr: dict[str, float] = {}
    with (run_dir / "events.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            ev = json.loads(line)
            rid = ev.get("bench_request_id")
            if rid is None:
                continue
            if ev["event"] == "enqueue":
                enqueue_ts[rid] = float(ev["ts"])
                enqueue_hr[rid] = float(ev["ts_hr"])
            elif ev["event"] == "exec_start":
                dispatch_ts[rid] = float(ev["ts"])
                dispatch_hr[rid] = float(ev["ts_hr"])
    return planned, queue_wait, (enqueue_ts, enqueue_hr), (dispatch_ts, dispatch_hr)


def main() -> None:
    lines: list[str] = []
    lines.append("# 只读诊断：实盘 `overtake_pairs` 的参考顺序（E8 hires 运行）")
    lines.append("")
    lines.append("脚本 `benchmark/diagnostics_overtake_reference.py`；**事后、只读、未预注册**。")
    lines.append("不修改 E3 / E3b / E8 任何归档。E8 场景为 `v2_continuous_steady`（ρ = 0.85），")
    lines.append("与 E3 的过载场景不同，因此本表只用于判定**指标定义**，不用于比较条件优劣。")
    lines.append("")
    lines.append("| 条件 | 种子 | A 复刻 `_overtaking` | A 最大被越 | B enqueue `ts` | C enqueue `ts_hr` | D 计划到达 + `ts_hr` | C 最大被越 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")

    totals = {c: [0, 0, 0, 0] for c in CONDITIONS}
    for cond in CONDITIONS:
        for seed in SEEDS:
            run_dir = HIRES / cond / f"seed{seed}"
            if not run_dir.exists():
                continue
            planned, queue_wait, (enq_ts, enq_hr), (dsp_ts, dsp_hr) = _load(run_dir)
            ids = sorted(planned)

            a_ref = {k: planned[k] for k in ids}
            a_dsp = {k: planned[k] + queue_wait[k] for k in ids}
            a_pairs, a_max = _inversions(a_ref, a_dsp)

            b_pairs, _ = _inversions(
                {k: enq_ts[k] for k in ids}, {k: dsp_ts[k] for k in ids}
            )
            c_pairs, c_max = _inversions(
                {k: enq_hr[k] for k in ids}, {k: dsp_hr[k] for k in ids}
            )
            d_pairs, _ = _inversions(a_ref, {k: dsp_hr[k] for k in ids})

            lines.append(
                f"| `{cond}` | {seed} | {a_pairs} | {a_max} | {b_pairs} | {c_pairs} | {d_pairs} | {c_max} |"
            )
            totals[cond][0] += a_pairs
            totals[cond][1] += b_pairs
            totals[cond][2] += c_pairs
            totals[cond][3] += d_pairs

    lines.append("")
    lines.append("## 合计（5 个种子）")
    lines.append("")
    lines.append("| 条件 | A | B | C | D |")
    lines.append("| --- | --- | --- | --- | --- |")
    for cond in CONDITIONS:
        a, b, c, d = totals[cond]
        lines.append(f"| `{cond}` | {a} | {b} | {c} | {d} |")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
