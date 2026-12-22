"""E13b 退化格机制诊断：γ=1 与 FIFO 完全相同的格，到底是"没有重排机会"还是"预测值太平"。

E12 的事后敏感性分析（`experiments_hrrn_gamma_post`）把 γ=1 与 FIFO 逐请求相同的格统一
归因为"低负载批次，队列里几乎没有可重排的请求"。E13 换口径重跑后发现这个解释不成立：
原口径 8 个退化格里有 6 个在 C=1 下就变得有信息，说明那 6 个是**重放容量**造成的。
剩下的格需要另一种解释，本模块给出可核对的机制分类。

做法（离线、确定性，不发起网络调用）：在 E12 同一个重放器语义下重放 γ=1（hrrn + 恒等
变换），但在每次派发时记录候选数、候选的预测值与等待时长，从而区分三种情形：

  no_opportunity  派发时候选数恒为 1 —— 队列里从来没有第二个请求可比较；
  flat_score      有候选可比较，但每次都是 FIFO 队首得分最高 —— 预测值相对等待时长
                  太平（这正是 E7 档位抹平后的情形）；
  reorders        至少一次派发选了非队首。

除分类外还记录**派发内**离散度：每次有候选的派发上，候选预测值的极差比、等待时长的
极差比，以及 `最强竞争者比值 = max_i (w_i/p_i) / (w_h/p_h)`。HRRN 的重排条件恰好是
`w_i/p_i > w_h/p_h`，所以这个比值 >1 与 `n_reorder > 0` 必须逐格一致（模块内自检）；
而 `p_ratio`（整轮预测极差）只是描述性的，不能用来解释重排与否。

`n_start_changed` 口径提醒：容量 > 1 时同一次 `now` 可以连派多个请求，它们的起点都是
`now`，因此"选了非队首"不必然改变任何起点时间；只有容量为 1 时两者等价。

输出（默认 `docs-4v4/results-v2/cross-impl/`）：
  degenerate_cells.csv   每格一行，两种口径各一遍
  degenerate_cells.json  全部结果 + 与 E12 CSV 的交叉校验
  degenerate_cells.md    可读摘要
"""

import argparse
import csv
import heapq
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aios.scheduler.policies import make_selection

from .experiments_rank_scale import (
    BASE_PREDICTORS,
    DEFAULT_CALIBRATION_ROOT,
    DEFAULT_ROOTS,
    IDENTITY,
    TransformedPredictor,
    _base_predictor,
    calibration_rows,
    discover,
    resolve_calibration,
)
from .real_replay import build_requests, load_run

RESULTS = Path("docs-4v4/results-v2")
DEFAULT_OUT = RESULTS / "cross-impl"
EXCLUDE_18 = ["real-v7/seed1/hrrn_calibrated"]


class _Recorder:
    """记录一次 select 内部对每个候选的预测值；不改变预测器状态，也不额外调用 predict。"""

    def __init__(self, base: Any) -> None:
        self._base = base
        self.calls: List[Tuple[int, float]] = []

    def reset(self) -> None:
        self.calls = []

    def predict(self, syscall: Any) -> float:
        value = self._base.predict(syscall)
        self.calls.append((syscall.index, value))
        return value

    def observe(self, syscall: Any, service_ms: float) -> None:
        self._base.observe(syscall, service_ms)


def _diagnose(
    requests: Sequence[Any], capacity: int, mode: str, calibration: Optional[Dict[str, Any]]
) -> Dict[str, Any]:
    predictor = TransformedPredictor(_base_predictor(mode, calibration), IDENTITY)
    recorder = _Recorder(predictor)
    chooser = make_selection("hrrn", recorder)

    events: List[Tuple[float, int, int]] = [
        (request.arrival, 1, request.index) for request in requests
    ]
    heapq.heapify(events)
    waiting: List[Any] = []
    in_flight = 0

    n_dispatch = 0
    n_with_choice = 0
    n_reorder = 0
    candidates: List[int] = []
    p_min: Optional[float] = None
    p_max: Optional[float] = None
    min_margin_ms: Optional[float] = None
    min_margin_ratio: Optional[float] = None
    max_gain_ratio: Optional[float] = None
    p_spread: List[float] = []
    w_spread: List[float] = []
    exact_ratios: List[float] = []

    while events:
        now = events[0][0]
        while events and events[0][0] <= now:
            _, kind, index = heapq.heappop(events)
            if kind == 0:
                in_flight -= 1
                predictor.observe(requests[index], requests[index].service * 1000.0)
            else:
                waiting.append(requests[index])
        while waiting and in_flight < capacity:
            recorder.reset()
            chosen = chooser(waiting, now)
            predicted = dict(recorder.calls)
            scores = {
                request.index: 1.0
                + max(0.0, now - request.arrival) * 1000.0 / max(1.0, predicted[request.index])
                for request in waiting
            }
            n_dispatch += 1
            candidates.append(len(waiting))
            for value in predicted.values():
                p_min = value if p_min is None else min(p_min, value)
                p_max = value if p_max is None else max(p_max, value)
            if len(waiting) >= 2:
                n_with_choice += 1
                head = waiting[0].index
                others = [value for key, value in scores.items() if key != head]
                best_other = max(others)
                waits = {
                    request.index: max(0.0, now - request.arrival) for request in waiting
                }
                clamped = {
                    index: max(1.0, value) for index, value in predicted.items()
                }
                p_spread.append(max(clamped.values()) / min(clamped.values()))
                wait_values = list(waits.values())
                if min(wait_values) > 0:
                    w_spread.append(max(wait_values) / min(wait_values))
                head_rate = waits[head] / clamped[head]
                best_rate = max(
                    waits[index] / clamped[index]
                    for index in clamped
                    if index != head
                )
                exact_ratios.append(best_rate / head_rate if head_rate > 0 else 0.0)
                if chosen != 0:
                    n_reorder += 1
                    gain = best_other / scores[head]
                    max_gain_ratio = gain if max_gain_ratio is None else max(max_gain_ratio, gain)
                else:
                    margin = scores[head] - best_other
                    ratio = scores[head] / best_other
                    min_margin_ms = margin if min_margin_ms is None else min(min_margin_ms, margin)
                    min_margin_ratio = (
                        ratio if min_margin_ratio is None else min(min_margin_ratio, ratio)
                    )
            request = waiting.pop(chosen)
            in_flight += 1
            heapq.heappush(events, (now + request.service, 0, request.index))

    if n_with_choice == 0:
        kind = "no_opportunity"
    elif n_reorder == 0:
        kind = "flat_score"
    else:
        kind = "reorders"
    return {
        "capacity": capacity,
        "n_requests": len(requests),
        "n_dispatch": n_dispatch,
        "n_with_choice": n_with_choice,
        "n_reorder": n_reorder,
        "mean_candidates": round(fmean(candidates), 3) if candidates else 0.0,
        "max_candidates": max(candidates) if candidates else 0,
        "p_min_ms": round(p_min, 3) if p_min is not None else None,
        "p_max_ms": round(p_max, 3) if p_max is not None else None,
        "p_ratio": round(p_max / p_min, 4) if p_min and p_max else None,
        "min_margin_ms": round(min_margin_ms, 4) if min_margin_ms is not None else None,
        "min_margin_ratio": round(min_margin_ratio, 6) if min_margin_ratio is not None else None,
        "max_gain_ratio": round(max_gain_ratio, 6) if max_gain_ratio is not None else None,
        "p_spread_median": round(median(p_spread), 4) if p_spread else None,
        "p_spread_max": round(max(p_spread), 4) if p_spread else None,
        "w_spread_median": round(median(w_spread), 4) if w_spread else None,
        "w_spread_max": round(max(w_spread), 4) if w_spread else None,
        "max_exact_ratio": round(max(exact_ratios), 6) if exact_ratios else None,
        "median_exact_ratio": round(median(exact_ratios), 6) if exact_ratios else None,
        "exact_ratio_agrees": (
            (max(exact_ratios) > 1.0) == (n_reorder > 0) if exact_ratios else True
        ),
        "mechanism": kind,
    }


def collect(
    roots: Sequence[Path],
    exclude: Sequence[str],
    calibration_root: Path,
    loocv_roots: Sequence[str],
) -> List[Dict[str, Any]]:
    realizations = discover(roots, exclude)
    if not realizations:
        raise SystemExit("没有找到可用的真实运行目录")
    rows_by_realization = {
        f"{root_name}/{relative}": calibration_rows(run_dir)
        for root_name, relative, run_dir in realizations
    }
    rows: List[Dict[str, Any]] = []
    for root_name, relative, run_dir in realizations:
        label = f"{root_name}/{relative}"
        run = load_run(run_dir, label)
        requests = build_requests(run)
        pool_calibration = resolve_calibration(
            label, root_name, rows_by_realization, "pool", calibration_root, loocv_roots
        )
        replay_calibration = resolve_calibration(
            label, root_name, rows_by_realization, "replay", calibration_root, loocv_roots
        )
        for mode in BASE_PREDICTORS:
            for caliber, calibration, capacity in (
                ("pool/source", pool_calibration, run.capacity),
                ("replay/C=1", replay_calibration, 1),
            ):
                rows.append(
                    {
                        "realization": label,
                        "root": root_name,
                        "base_predictor": mode,
                        "caliber": caliber,
                        "source_capacity": run.capacity,
                        **_diagnose(requests, capacity, mode, calibration),
                    }
                )
    return rows


def _crosscheck(rows: Sequence[Dict[str, Any]], directory: Path) -> Dict[str, Any]:
    """与 E12 已写出的 CSV 核对 n_start_changed_vs_fifo（γ=1）。"""
    path = directory / "gamma_runs.csv"
    if not path.exists():
        return {"dir": directory.as_posix(), "available": False}
    with path.open(encoding="utf-8", newline="") as fh:
        index = {
            (row["realization"], row["base_predictor"]): int(row["n_start_changed_vs_fifo"])
            for row in csv.DictReader(fh)
            if float(row["gamma"]) == 1.0
        }
    mismatched = []
    for row in rows:
        expected = index.get((row["realization"], row["base_predictor"]))
        if expected is None:
            continue
        degenerate = row["n_reorder"] == 0
        if degenerate != (expected == 0):
            mismatched.append(
                {
                    "realization": row["realization"],
                    "base_predictor": row["base_predictor"],
                    "n_reorder": row["n_reorder"],
                    "n_start_changed_vs_fifo": expected,
                }
            )
    return {
        "dir": directory.as_posix(),
        "available": True,
        "n_cells": len(index),
        "n_mismatch": len(mismatched),
        "mismatched": mismatched,
    }


def render(rows: Sequence[Dict[str, Any]], checks: Sequence[Dict[str, Any]]) -> str:
    lines = [
        "# E13b 退化格机制诊断（探索性，运行后追加）",
        "",
        "由 `python -m benchmark.degenerate_cells` 生成。在 E12 同一个确定性重放器上重放 γ=1，",
        "记录每次派发的候选数、候选预测值与等待时长，把「γ=1 与 FIFO 逐请求相同」的格分成",
        "`no_opportunity`（队列里从来没有第二个请求）、`flat_score`（有候选可比但队首恒胜）、",
        "`reorders`（至少一次选了非队首）。**这是看到 E13 结果之后才提出的问题，全部按探索性处理。**",
        "",
        "## 两种口径下的机制分布",
        "",
        "| 口径 | 估计器 | no_opportunity | flat_score | reorders |",
        "| --- | --- | --- | --- | --- |",
    ]
    for caliber in ("pool/source", "replay/C=1"):
        for mode in BASE_PREDICTORS:
            subset = [
                row for row in rows
                if row["caliber"] == caliber and row["base_predictor"] == mode
            ]
            counts = {
                kind: sum(1 for row in subset if row["mechanism"] == kind)
                for kind in ("no_opportunity", "flat_score", "reorders")
            }
            lines.append(
                f"| {caliber} | {mode} | {counts['no_opportunity']} | "
                f"{counts['flat_score']} | {counts['reorders']} |"
            )
    lines += ["", "## 退化格的逐格细节", ""]
    for caliber in ("pool/source", "replay/C=1"):
        degenerate = [
            row for row in rows
            if row["caliber"] == caliber and row["mechanism"] != "reorders"
        ]
        lines += [
            f"**{caliber}**（{len(degenerate)} 格）",
            "",
            "| 实现 | 估计器 | 机制 | 容量 | 有候选的派发 | 重排 | 平均候选 | 预测 min/max ms | 预测极差比 | 最小领先余量 | 派发内预测极差 中位/最大 | 派发内等待极差 中位 | 最强竞争者比值 最大 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for row in degenerate:
            lines.append(
                f"| {row['realization']} | {row['base_predictor']} | {row['mechanism']} | "
                f"{row['capacity']} | {row['n_with_choice']} | {row['n_reorder']} | "
                f"{row['mean_candidates']} | {row['p_min_ms']} / {row['p_max_ms']} | "
                f"{row['p_ratio']} | {row['min_margin_ratio']} | "
                f"{row['p_spread_median']} / {row['p_spread_max']} | "
                f"{row['w_spread_median']} | {row['max_exact_ratio']} |"
            )
        lines.append("")

    lines += [
        "## 派发内离散度（全部格，按 root × 估计器 × 口径）",
        "",
        "`派发内预测极差` 与 `派发内等待极差` 只在有 ≥2 个候选的派发上统计，取各格中位数再取平均；",
        "`最强竞争者比值` = max_i (w_i/p_i) / (w_h/p_h)，>1 即出现重排。",
        "",
        "| root | 估计器 | 口径 | 格数 | 有重排的格 | 派发内预测极差 | 派发内等待极差 | 最强竞争者比值（格内最大值的平均） |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for caliber in ("pool/source", "replay/C=1"):
        for mode in BASE_PREDICTORS:
            for root in sorted({row["root"] for row in rows}):
                subset = [
                    row for row in rows
                    if row["caliber"] == caliber
                    and row["base_predictor"] == mode
                    and row["root"] == root
                ]
                if not subset:
                    continue
                spreads = [row["p_spread_median"] for row in subset if row["p_spread_median"]]
                waits = [row["w_spread_median"] for row in subset if row["w_spread_median"]]
                ratios = [row["max_exact_ratio"] for row in subset if row["max_exact_ratio"] is not None]
                lines.append(
                    f"| {root} | {mode} | {caliber} | {len(subset)} | "
                    f"{sum(1 for row in subset if row['n_reorder'] > 0)} | "
                    f"{round(fmean(spreads), 4) if spreads else None} | "
                    f"{round(fmean(waits), 4) if waits else None} | "
                    f"{round(fmean(ratios), 4) if ratios else None} |"
                )
    disagree = [row for row in rows if not row["exact_ratio_agrees"]]
    lines += [
        "",
        f"- `最强竞争者比值 > 1` 与 `n_reorder > 0` 不一致的格：{len(disagree)} 个。",
        "",
    ]
    lines += ["## 与 E12 已写出 CSV 的交叉校验", ""]
    for check in checks:
        if not check.get("available"):
            lines.append(f"- `{check['dir']}`：没有 gamma_runs.csv，跳过。")
            continue
        lines.append(
            f"- `{check['dir']}`：{check['n_cells']} 格，`n_reorder == 0` 与 "
            f"`n_start_changed_vs_fifo == 0` 不一致的格 {check['n_mismatch']} 个。"
        )
        for item in check["mismatched"][:20]:
            lines.append(
                f"  - {item['realization']} / {item['base_predictor']}："
                f"重排 {item['n_reorder']}，起点改变 {item['n_start_changed_vs_fifo']}"
            )
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roots", nargs="*", type=Path, default=DEFAULT_ROOTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--calibration-root", type=Path, default=DEFAULT_CALIBRATION_ROOT)
    parser.add_argument("--loocv-roots", nargs="*", default=["real"])
    parser.add_argument("--exclude", nargs="*", default=EXCLUDE_18)
    parser.add_argument("--e12-pool-dir", type=Path, default=RESULTS / "hrrn-gamma-18")
    parser.add_argument("--e12-replay-dir", type=Path, default=RESULTS / "hrrn-gamma-e5-18")
    args = parser.parse_args(argv)

    rows = collect(args.roots, args.exclude, args.calibration_root, args.loocv_roots)
    checks = [
        {**_crosscheck([row for row in rows if row["caliber"] == "pool/source"], args.e12_pool_dir),
         "caliber": "pool/source"},
        {**_crosscheck([row for row in rows if row["caliber"] == "replay/C=1"], args.e12_replay_dir),
         "caliber": "replay/C=1"},
    ]
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "degenerate_cells.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "degenerate_cells.json").write_text(
        json.dumps({"rows": rows, "crosscheck": checks}, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (args.out / "degenerate_cells.md").write_text(render(rows, checks), encoding="utf-8")
    counts = {
        caliber: sum(1 for row in rows if row["caliber"] == caliber and row["mechanism"] != "reorders")
        for caliber in ("pool/source", "replay/C=1")
    }
    print(
        f"[degenerate-cells] 退化格 pool/source={counts['pool/source']} "
        f"replay/C=1={counts['replay/C=1']} -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
