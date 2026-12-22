"""E5：真实服务时间重放（离线，不发起任何网络调用）。

冻结基线的真实运行共用同一份 scenario，因此每次运行都给出了"同一批请求在真实端点上的
一份服务时间实现"。本模块用这些实测服务时间做确定性重放，回答三个问题：

1. 噪声底噪：同一策略在不同服务实现上重放，指标极差有多大？
2. 保真度：按实测派发顺序（或原策略）重放，能否复现实测指标？
3. 策略效应：在同一份服务实现下跑全部策略，控制服务时间后策略差异有多大、是否稳健？

重放器复用生产代码的选择规则（`make_selection`）与估计器（`make_predictor`），派发语义与
`BoundedScheduler` 一致：有空位立即补位、没有批次间隔、请求完成时 `observe` 估计器。
重放完全确定，不涉及线程、网络与计时，因此可以与正在进行的真实 API 实验并行运行。

输出（默认 `docs-4v4/results-v2/real-replay/`）：
  replay_runs.csv          每个（服务实现 × 策略）的重放指标
  replay_noise.csv         同一策略跨服务实现的极差（噪声底噪），分全部实现与同容量实现两套口径
  replay_fidelity.csv      重放与实测的对比（非 bounded 调度器标记为不适用）
  replay_paired.csv        同一服务实现下相对 fifo 的配对差与胜出判定
  replay_paired_spread.csv 配对效应跨服务实现的离散度与各判据达标次数
  replay_summary.json      以上全部 + H5.x 判定
  replay_report.md         可读摘要
"""

import argparse
import csv
import hashlib
import heapq
import json
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from aios.scheduler.policies import make_selection

from .aggregate_v2 import (
    WIN_JAIN_DROP_TOLERANCE,
    WIN_LONG_P99_TOLERANCE,
    WIN_MEAN_IMPROVEMENT,
    WIN_P95_TOLERANCE,
)
from .metrics import _percentile, jain_index
from .predictors import fit_calibration, make_predictor
from .real_estimator_check import CONDITION_DIRS, _load_condition
from .workload import _build_messages

DEFAULT_ROOT = Path("docs-4v4/results-v2/real")
DEFAULT_OUT = Path("docs-4v4/results-v2/real-replay")
DEFAULT_CAPACITY = 1
COLD_START_MS = 500.0
PREDICTOR_WINDOW = 32
MODEL_NAME = "real-replay"

# (标签, 选择策略, 估计器, 选择参数)
POLICIES: List[Tuple[str, str, str, Dict[str, Any]]] = [
    ("fifo", "fifo", "sliding", {}),
    ("shortest_sliding", "shortest", "sliding", {}),
    ("hrrn_sliding", "hrrn", "sliding", {}),
    ("shortest_calibrated", "shortest", "calibrated", {}),
    ("hrrn_calibrated", "hrrn", "calibrated", {}),
    ("aging_1", "aging_shortest", "sliding", {"max_wait_seconds": 1.0}),
    ("aging_5", "aging_shortest", "sliding", {"max_wait_seconds": 5.0}),
    ("aging_20", "aging_shortest", "sliding", {"max_wait_seconds": 20.0}),
    ("ratio_0", "ratio_threshold", "calibrated", {"k": 0.0}),
    ("ratio_0.5", "ratio_threshold", "calibrated", {"k": 0.5}),
    ("ratio_1", "ratio_threshold", "calibrated", {"k": 1.0}),
    ("ratio_2", "ratio_threshold", "calibrated", {"k": 2.0}),
    ("ratio_4", "ratio_threshold", "calibrated", {"k": 4.0}),
    ("ratio_inf", "ratio_threshold", "calibrated", {"k": 1e9}),
    ("oracle_shortest", "shortest", "oracle", {}),
]

RUN_COLUMNS = [
    "group", "realization", "source_capacity", "policy", "selection_policy", "predictor",
    "selection_params", "capacity", "requests", "response_mean", "response_p50",
    "response_p95", "response_p99", "queue_mean", "queue_p95", "queue_max",
    "long_p99_queue_wait_ms", "jain_slowdown", "jain_response", "total_completion_ms",
    "goodput_rps", "peak_concurrency", "service_mean", "pred_mae", "pred_bias", "overtake_pairs",
    "overtaken_requests", "max_overtaken",
]

METRIC_COLUMNS = [column for column in RUN_COLUMNS if column not in {
    "group", "realization", "source_capacity", "policy", "selection_policy", "predictor",
    "selection_params",
}]


@dataclass
class RealRun:
    """一次真实运行：scenario 行 + 逐请求实测值 + 运行参数。"""

    name: str
    path: Path
    capacity: int
    scheduler_kind: str
    selection_policy: str
    predictor_mode: str
    scenario_sha: str
    rows: List[Dict[str, Any]]
    measured: Dict[str, Dict[str, Any]]


@dataclass(eq=False)
class ReplayRequest:
    index: int
    request_id: str
    arrival: float
    service: float
    prompt_class: Optional[str]
    query: Any
    _scheduler_enqueue_monotonic: float = 0.0


def _read_meta(path: Path) -> Dict[str, Any]:
    run_meta = path / "run_meta.json"
    if run_meta.exists():
        return json.loads(run_meta.read_text(encoding="utf-8"))
    experiment = path / "experiment.json"
    if experiment.exists():
        data = json.loads(experiment.read_text(encoding="utf-8"))
        return {
            "max_concurrency": data.get("max_concurrency"),
            "scheduler_kind": data.get("scheduler_kind"),
            "selection_policy": data.get("selection_policy"),
            "predictor_mode": data.get("predictor_mode"),
        }
    return {}


def load_run(path: Path, name: str) -> RealRun:
    rows: List[Dict[str, Any]] = []
    with (path / "scenario.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    measured: Dict[str, Dict[str, Any]] = {}
    with (path / "requests.csv").open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            measured[record["request_id"]] = record
    meta = _read_meta(path)
    return RealRun(
        name=name,
        path=path,
        capacity=int(meta.get("max_concurrency") or 1),
        scheduler_kind=str(meta.get("scheduler_kind") or "bounded"),
        selection_policy=str(meta.get("selection_policy") or "fifo"),
        predictor_mode=str(meta.get("predictor_mode") or "sliding"),
        scenario_sha=hashlib.sha256((path / "scenario.jsonl").read_bytes()).hexdigest(),
        rows=rows,
        measured=measured,
    )


def build_requests(run: RealRun) -> List[ReplayRequest]:
    """用 scenario 的到达/提示与该次运行的实测服务时间构造重放请求。"""
    requests: List[ReplayRequest] = []
    for row in run.rows:
        record = run.measured.get(row["request_id"])
        if record is None or record.get("service_ms") in (None, ""):
            continue
        service_ms = float(record["service_ms"])
        if service_ms <= 0:
            raise ValueError(f"{run.name}/{row['request_id']} 的实测服务时间非正")
        arrival = float(row["arrival_offset_ms"]) / 1000.0
        query = SimpleNamespace(
            messages=_build_messages(int(row["prompt_tokens"]), row.get("prompt_class")),
            max_new_tokens=int(row["max_tokens"]),
            bench_service_ms=service_ms,
        )
        requests.append(
            ReplayRequest(
                index=len(requests),
                request_id=row["request_id"],
                arrival=arrival,
                service=service_ms / 1000.0,
                prompt_class=row.get("prompt_class"),
                query=query,
                _scheduler_enqueue_monotonic=arrival,
            )
        )
    if not requests:
        raise ValueError(f"{run.name} 没有可用的实测记录")
    return requests


def simulate(
    requests: Sequence[ReplayRequest],
    capacity: int,
    chooser: Callable[[List[Any], float], int],
    predictor: Optional[Any],
) -> Tuple[Dict[int, float], Dict[int, float], Dict[int, float], int]:
    """与 BoundedScheduler 同语义的确定性重放：完成事件先于同刻到达事件处理。"""
    events: List[Tuple[float, int, int]] = [
        (request.arrival, 1, request.index) for request in requests
    ]
    heapq.heapify(events)
    waiting: List[ReplayRequest] = []
    in_flight = 0
    peak = 0
    starts: Dict[int, float] = {}
    ends: Dict[int, float] = {}
    predicted: Dict[int, float] = {}
    while events:
        now = events[0][0]
        while events and events[0][0] <= now:
            _, kind, index = heapq.heappop(events)
            if kind == 0:
                in_flight -= 1
                ends[index] = now
                if predictor is not None:
                    predictor.observe(requests[index], requests[index].service * 1000.0)
            else:
                waiting.append(requests[index])
        while waiting and in_flight < capacity:
            request = waiting.pop(chooser(waiting, now))
            starts[request.index] = now
            in_flight += 1
            peak = max(peak, in_flight)
            if predictor is not None:
                predicted[request.index] = predictor.predict(request)
            heapq.heappush(events, (now + request.service, 0, request.index))
    if len(starts) != len(requests) or len(ends) != len(requests) or in_flight != 0:
        raise RuntimeError("重放没有覆盖全部请求")
    return starts, ends, predicted, peak


def simulate_fixed_order(
    requests: Sequence[ReplayRequest], order: Sequence[int], capacity: int
) -> Tuple[Dict[int, float], Dict[int, float]]:
    """按给定派发顺序重放（只用于保真度校验），空位空闲时等待下一个请求到达。"""
    slots = [0.0] * max(1, capacity)
    heapq.heapify(slots)
    starts: Dict[int, float] = {}
    ends: Dict[int, float] = {}
    for index in order:
        request = requests[index]
        free = heapq.heappop(slots)
        start = max(request.arrival, free)
        starts[index] = start
        ends[index] = start + request.service
        heapq.heappush(slots, start + request.service)
    return starts, ends


def overtaking(requests: Sequence[ReplayRequest], starts: Dict[int, float]) -> Dict[str, int]:
    ordered = sorted(requests, key=lambda request: request.arrival)
    pairs = 0
    overtaken = 0
    max_overtaken = 0
    for position, first in enumerate(ordered):
        count = sum(
            1
            for second in ordered[position + 1:]
            if second.arrival > first.arrival and starts[second.index] < starts[first.index]
        )
        if count:
            pairs += count
            overtaken += 1
            max_overtaken = max(max_overtaken, count)
    return {
        "overtake_pairs": pairs,
        "overtaken_requests": overtaken,
        "max_overtaken": max_overtaken,
    }


def summarize(
    requests: Sequence[ReplayRequest],
    starts: Dict[int, float],
    ends: Dict[int, float],
    predicted: Optional[Dict[int, float]] = None,
    peak: int = 0,
    capacity: int = 1,
) -> Dict[str, Any]:
    waits_ms = [(starts[request.index] - request.arrival) * 1000.0 for request in requests]
    responses_ms = [(ends[request.index] - request.arrival) * 1000.0 for request in requests]
    services_ms = [request.service * 1000.0 for request in requests]
    slowdowns = [response / service for response, service in zip(responses_ms, services_ms)]
    cutoff = _percentile(services_ms, 0.5)
    long_waits = [
        wait
        for wait, service in zip(waits_ms, services_ms)
        if cutoff is not None and service > cutoff
    ]
    span = max(ends.values()) - min(request.arrival for request in requests)
    metrics: Dict[str, Any] = {
        "requests": len(requests),
        "capacity": capacity,
        "response_mean": round(fmean(responses_ms), 3),
        "response_p50": round(_percentile(responses_ms, 0.5), 3),
        "response_p95": round(_percentile(responses_ms, 0.95), 3),
        "response_p99": round(_percentile(responses_ms, 0.99), 3),
        "queue_mean": round(fmean(waits_ms), 3),
        "queue_p95": round(_percentile(waits_ms, 0.95), 3),
        "queue_max": round(max(waits_ms), 3),
        "long_p99_queue_wait_ms": (
            round(_percentile(long_waits, 0.99), 3) if long_waits else None
        ),
        "jain_slowdown": jain_index(slowdowns),
        "jain_response": jain_index(responses_ms),
        "total_completion_ms": round(span * 1000.0, 3),
        "goodput_rps": round(len(requests) / span, 4) if span > 0 else None,
        "peak_concurrency": peak,
        "service_mean": round(fmean(services_ms), 3),
    }
    if predicted:
        errors = [
            predicted[request.index] - request.service * 1000.0
            for request in requests
            if request.index in predicted
        ]
        metrics["pred_mae"] = round(fmean(abs(value) for value in errors), 3)
        metrics["pred_bias"] = round(fmean(errors), 3)
    else:
        metrics["pred_mae"] = None
        metrics["pred_bias"] = None
    by_class: Dict[str, Any] = {}
    for name in sorted({request.prompt_class or "unknown" for request in requests}):
        items = [
            (response, wait)
            for request, response, wait in zip(requests, responses_ms, waits_ms)
            if (request.prompt_class or "unknown") == name
        ]
        by_class[name] = {
            "count": len(items),
            "response_mean": round(fmean(item[0] for item in items), 3),
            "queue_mean": round(fmean(item[1] for item in items), 3),
        }
    metrics["by_class"] = by_class
    metrics.update(overtaking(requests, starts))
    return metrics


def measured_metrics(run: RealRun, requests: Sequence[ReplayRequest]) -> Dict[str, Any]:
    """用 requests.csv 的实测排队/响应还原同一口径的指标，便于与重放对比。"""
    starts: Dict[int, float] = {}
    ends: Dict[int, float] = {}
    for request in requests:
        record = run.measured[request.request_id]
        starts[request.index] = request.arrival + float(record["queue_wait_ms"]) / 1000.0
        ends[request.index] = request.arrival + float(record["response_ms"]) / 1000.0
    return summarize(requests, starts, ends, capacity=run.capacity)


def measured_order(run: RealRun, requests: Sequence[ReplayRequest]) -> List[int]:
    return [
        request.index
        for request in sorted(
            requests,
            key=lambda item: (
                item.arrival + float(run.measured[item.request_id]["queue_wait_ms"]) / 1000.0,
                item.request_id,
            ),
        )
    ]


def calibration_for(root: Path, exclude: Optional[str], mode: str) -> Dict[str, Any]:
    """标定来源：loocv 时排除当前实现所属条件，其余情况用全部冻结观测。"""
    names = [name for name in CONDITION_DIRS if not (mode == "loocv" and name == exclude)]
    rows: List[Dict[str, Any]] = []
    for name in names:
        rows.extend(_load_condition(root, name))
    return fit_calibration(rows)


def replay_policy(
    requests: Sequence[ReplayRequest],
    capacity: int,
    policy: str,
    predictor_mode: str,
    selection_params: Dict[str, Any],
    calibration: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    params: Dict[str, Any] = {}
    if predictor_mode == "calibrated":
        if calibration is None:
            raise ValueError("calibrated 估计器需要标定系数")
        params["calibration"] = calibration
    predictor = make_predictor(
        predictor_mode,
        model_name=MODEL_NAME,
        cold_start_ms=COLD_START_MS,
        window=PREDICTOR_WINDOW,
        params=params,
    )
    chooser = make_selection(policy, predictor, selection_params)
    starts, ends, predicted, peak = simulate(requests, capacity, chooser, predictor)
    return summarize(requests, starts, ends, predicted, peak, capacity)


def verdict(row: Dict[str, Any], reference: Dict[str, Any]) -> Dict[str, Any]:
    def ratio(key: str) -> Optional[float]:
        value = row.get(key)
        base = reference.get(key)
        if value is None or base in (None, 0):
            return None
        return value / base

    mean_ratio = ratio("response_mean")
    p95_ratio = ratio("response_p95")
    long_ratio = ratio("long_p99_queue_wait_ms")
    mean_gain = mean_ratio is not None and mean_ratio <= 1.0 - WIN_MEAN_IMPROVEMENT
    p95_ok = p95_ratio is not None and p95_ratio <= WIN_P95_TOLERANCE
    long_ok = long_ratio is not None and long_ratio <= WIN_LONG_P99_TOLERANCE
    jain_row = row.get("jain_slowdown")
    jain_ref = reference.get("jain_slowdown")
    jain_ok = (
        jain_row is not None
        and jain_ref is not None
        and jain_row >= jain_ref - WIN_JAIN_DROP_TOLERANCE
    )
    if mean_gain and p95_ok and long_ok and jain_ok:
        label = "strict_win_over_fifo"
    elif mean_gain:
        label = "mean_oriented_conditional_win"
    else:
        label = "no_clean_win"
    return {
        "mean_ratio": round(mean_ratio, 4) if mean_ratio is not None else None,
        "p95_ratio": round(p95_ratio, 4) if p95_ratio is not None else None,
        "long_p99_ratio": round(long_ratio, 4) if long_ratio is not None else None,
        "jain_slowdown": jain_row,
        "jain_slowdown_ref": jain_ref,
        "mean_gain": mean_gain,
        "p95_ok": p95_ok,
        "long_ok": long_ok,
        "jain_ok": jain_ok,
        "verdict": label,
    }


def _spread(values: Sequence[float]) -> Dict[str, float]:
    return {
        "min": round(min(values), 3),
        "max": round(max(values), 3),
        "mean": round(fmean(values), 3),
        "range": round(max(values) - min(values), 3),
        "range_pct": round((max(values) - min(values)) / fmean(values) * 100.0, 3)
        if fmean(values)
        else 0.0,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--runs", nargs="*", default=list(CONDITION_DIRS))
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--capacity", type=int, default=DEFAULT_CAPACITY)
    parser.add_argument(
        "--calibration-mode", choices=["loocv", "frozen"], default="loocv",
        help="loocv：重放某条件时用其余四个条件标定；frozen：用全部五个条件标定",
    )
    parser.add_argument(
        "--calibration-root", type=Path, default=None,
        help="标定观测所在目录，默认与 --root 相同；重放 real-v3/real-v7 时指向 "
             "docs-4v4/results-v2/real（与线上运行用的是同一批冻结观测）",
    )
    args = parser.parse_args(argv)
    calibration_root = args.calibration_root or args.root

    runs = [load_run(args.root / name, name) for name in args.runs]
    groups: Dict[str, List[RealRun]] = {}
    for run in runs:
        groups.setdefault(run.scenario_sha[:12], []).append(run)

    args.out.mkdir(parents=True, exist_ok=True)
    run_rows: List[Dict[str, Any]] = []
    fidelity_rows: List[Dict[str, Any]] = []
    paired_rows: List[Dict[str, Any]] = []
    noise_rows: List[Dict[str, Any]] = []

    for group, members in sorted(groups.items()):
        capacity = args.capacity
        realizations: Dict[str, Dict[str, Any]] = {}
        for run in members:
            requests = build_requests(run)
            calibration = calibration_for(calibration_root, run.name, args.calibration_mode)

            # 保真度 1：按实测派发顺序重放；保真度 2：按原策略重放（仅 bounded 调度器）。
            measured = measured_metrics(run, requests)
            order = measured_order(run, requests)
            fixed_starts, fixed_ends = simulate_fixed_order(requests, order, run.capacity)
            fixed = summarize(requests, fixed_starts, fixed_ends, capacity=run.capacity)
            replays: List[Tuple[str, Dict[str, Any]]] = [("fixed_order", fixed)]
            if run.scheduler_kind == "bounded":
                own = replay_policy(
                    requests,
                    run.capacity,
                    run.selection_policy,
                    run.predictor_mode,
                    {},
                    calibration if run.predictor_mode == "calibrated" else None,
                )
                replays.append(("own_policy", own))
            for label, replayed in replays:
                fidelity_rows.append({
                    "group": group,
                    "realization": run.name,
                    "scheduler_kind": run.scheduler_kind,
                    "applicable": run.scheduler_kind == "bounded",
                    "mode": label,
                    "capacity": run.capacity,
                    "measured_response_mean": measured["response_mean"],
                    "replay_response_mean": replayed["response_mean"],
                    "response_mean_rel_err_pct": round(
                        (replayed["response_mean"] - measured["response_mean"])
                        / measured["response_mean"] * 100.0, 3
                    ),
                    "measured_queue_mean": measured["queue_mean"],
                    "replay_queue_mean": replayed["queue_mean"],
                    "queue_mean_rel_err_pct": round(
                        (replayed["queue_mean"] - measured["queue_mean"])
                        / measured["queue_mean"] * 100.0, 3
                    ) if measured["queue_mean"] else None,
                    "measured_overtake_pairs": measured["overtake_pairs"],
                    "replay_overtake_pairs": replayed["overtake_pairs"],
                })

            # 策略扫描：同一份服务实现下跑全部策略。
            per_policy: Dict[str, Dict[str, Any]] = {}
            for label, policy, predictor_mode, selection_params in POLICIES:
                metrics = replay_policy(
                    requests, capacity, policy, predictor_mode, selection_params,
                    calibration if predictor_mode == "calibrated" else None,
                )
                per_policy[label] = metrics
                run_rows.append({
                    "group": group,
                    "realization": run.name,
                    "source_capacity": run.capacity,
                    "policy": label,
                    "selection_policy": policy,
                    "predictor": predictor_mode,
                    "selection_params": json.dumps(selection_params, ensure_ascii=False, sort_keys=True),
                    **{key: metrics.get(key) for key in METRIC_COLUMNS},
                })
            realizations[run.name] = per_policy

            reference = per_policy["fifo"]
            for label, metrics in per_policy.items():
                if label == "fifo":
                    continue
                result = verdict(metrics, reference)
                paired_rows.append({
                    "group": group,
                    "realization": run.name,
                    "policy": label,
                    "response_mean_diff": round(metrics["response_mean"] - reference["response_mean"], 3),
                    "response_p95_diff": round(metrics["response_p95"] - reference["response_p95"], 3),
                    "queue_mean_diff": round(metrics["queue_mean"] - reference["queue_mean"], 3),
                    "long_p99_diff": (
                        round(metrics["long_p99_queue_wait_ms"] - reference["long_p99_queue_wait_ms"], 3)
                        if metrics["long_p99_queue_wait_ms"] is not None
                        and reference["long_p99_queue_wait_ms"] is not None
                        else None
                    ),
                    "jain_diff": (
                        round(metrics["jain_slowdown"] - reference["jain_slowdown"], 4)
                        if metrics["jain_slowdown"] is not None and reference["jain_slowdown"] is not None
                        else None
                    ),
                    **result,
                })

        # 噪声底噪：同一策略跨服务实现。
        # 两套口径：全部实现；以及按源容量分桶后仅取同容量的实现（避免把
        # 并发上限不同造成的系统性服务时间差异算进"纯噪声"）。
        capacity_buckets: Dict[int, List[str]] = {}
        for run in members:
            capacity_buckets.setdefault(run.capacity, []).append(run.name)
        scopes: List[Tuple[str, List[str]]] = [("all", list(realizations))]
        for source_capacity, names in sorted(capacity_buckets.items()):
            if len(names) >= 2:
                scopes.append((f"src_capacity={source_capacity}", names))

        for scope, names in scopes:
            for label in ("fifo", "hrrn_sliding", "hrrn_calibrated", "shortest_sliding"):
                values = [realizations[name][label] for name in names if label in realizations[name]]
                if len(values) < 2:
                    continue
                for metric in (
                    "response_mean", "response_p95", "queue_mean",
                    "long_p99_queue_wait_ms", "jain_slowdown",
                ):
                    clean = [value[metric] for value in values if value.get(metric) is not None]
                    if len(clean) < 2:
                        continue
                    noise_rows.append({
                        "group": group,
                        "scope": scope,
                        "policy": label,
                        "metric": metric,
                        "n_realizations": len(clean),
                        **_spread(clean),
                    })

    def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
        if not rows:
            return
        columns = list(rows[0])
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    write_csv(args.out / "replay_runs.csv", run_rows)
    write_csv(args.out / "replay_noise.csv", noise_rows)
    write_csv(args.out / "replay_fidelity.csv", fidelity_rows)
    write_csv(args.out / "replay_paired.csv", paired_rows)

    # H5 判定
    fifo_noise = [
        row for row in noise_rows
        if row["policy"] == "fifo" and row["metric"] == "response_mean"
    ]
    h51 = any(row["range_pct"] >= 2.0 for row in fifo_noise)
    # H5.2 只对 bounded 调度器的运行判定：batched 调度器按批补位、存在批次间隔，
    # 与重放器的"有空位立即补位"语义不同，其固定顺序重放不可用于保真度判定。
    fidelity_errors = [
        abs(row["response_mean_rel_err_pct"])
        for row in fidelity_rows
        if row["mode"] == "fixed_order" and row["applicable"]
    ]
    fidelity_not_applicable = [
        row["realization"] for row in fidelity_rows if not row["applicable"]
    ]
    h52 = bool(fidelity_errors) and max(fidelity_errors) <= 2.0
    hrrn_rows = [row for row in paired_rows if row["policy"] == "hrrn_sliding"]
    h53 = bool(hrrn_rows) and all(row["mean_gain"] for row in hrrn_rows)
    h54 = bool(hrrn_rows) and all(
        row["p95_ok"] and row["long_ok"] and row["jain_ok"] for row in hrrn_rows
    )
    ratio_rows = [row for row in paired_rows if row["policy"].startswith("ratio_")]
    ratio_by_policy: Dict[str, List[Dict[str, Any]]] = {}
    for row in ratio_rows:
        ratio_by_policy.setdefault(row["policy"], []).append(row)
    ratio_strict_all = sorted(
        policy for policy, items in ratio_by_policy.items()
        if items and all(item["verdict"] == "strict_win_over_fifo" for item in items)
    )
    ratio_strict_any = sorted(
        policy for policy, items in ratio_by_policy.items()
        if any(item["verdict"] == "strict_win_over_fifo" for item in items)
    )
    aging_vs_fifo = [
        row for row in run_rows if row["policy"] == "aging_5"
    ]
    fifo_rows = [row for row in run_rows if row["policy"] == "fifo"]
    aging_identical = all(
        any(
            other["realization"] == row["realization"]
            and other["group"] == row["group"]
            and other["response_mean"] == row["response_mean"]
            and other["overtake_pairs"] == row["overtake_pairs"]
            for other in fifo_rows
        )
        for row in aging_vs_fifo
    )

    # 配对效应的跨实现离散度：判断"策略效应"相对"服务时间噪声"的稳定性。
    paired_spread: List[Dict[str, Any]] = []
    by_policy: Dict[str, List[Dict[str, Any]]] = {}
    for row in paired_rows:
        by_policy.setdefault(row["policy"], []).append(row)
    for policy, items in by_policy.items():
        diffs = [item["response_mean_diff"] for item in items]
        ratios = [item["mean_ratio"] for item in items if item["mean_ratio"] is not None]
        paired_spread.append({
            "policy": policy,
            "n_realizations": len(items),
            "diff": _spread(diffs),
            "mean_ratio": _spread(ratios) if ratios else None,
            "n_strict_win": sum(1 for item in items if item["verdict"] == "strict_win_over_fifo"),
            "n_mean_gain": sum(1 for item in items if item["mean_gain"]),
            "n_p95_ok": sum(1 for item in items if item["p95_ok"]),
            "n_long_ok": sum(1 for item in items if item["long_ok"]),
            "n_jain_ok": sum(1 for item in items if item["jain_ok"]),
        })
    paired_spread.sort(key=lambda item: (item["mean_ratio"]["mean"] if item["mean_ratio"] else 9.9))

    write_csv(
        args.out / "replay_paired_spread.csv",
        [
            {
                "policy": row["policy"],
                "n_realizations": row["n_realizations"],
                "diff_mean": row["diff"]["mean"],
                "diff_min": row["diff"]["min"],
                "diff_max": row["diff"]["max"],
                "ratio_mean": row["mean_ratio"]["mean"] if row["mean_ratio"] else None,
                "ratio_min": row["mean_ratio"]["min"] if row["mean_ratio"] else None,
                "ratio_max": row["mean_ratio"]["max"] if row["mean_ratio"] else None,
                "n_strict_win": row["n_strict_win"],
                "n_mean_gain": row["n_mean_gain"],
                "n_p95_ok": row["n_p95_ok"],
                "n_long_ok": row["n_long_ok"],
                "n_jain_ok": row["n_jain_ok"],
            }
            for row in paired_spread
        ],
    )

    summary = {
        "root": str(args.root),
        "runs": args.runs,
        "capacity": args.capacity,
        "calibration_mode": args.calibration_mode,
        "calibration_root": str(calibration_root),
        "criteria": {
            "mean_ratio_max": round(1.0 - WIN_MEAN_IMPROVEMENT, 2),
            "p95_ratio_max": WIN_P95_TOLERANCE,
            "long_p99_ratio_max": WIN_LONG_P99_TOLERANCE,
            "jain_drop_max": WIN_JAIN_DROP_TOLERANCE,
        },
        "hypotheses": {
            "H5.1_noise_floor_ge_2pct": h51,
            "H5.2_fixed_order_fidelity_le_2pct": h52,
            "H5.3_hrrn_mean_gain_all_realizations": h53,
            "H5.4_hrrn_tail_and_fairness_all_realizations": h54,
            "H5.5_ratio_k_strict_win_all_realizations": ratio_strict_all,
            "H5.5_ratio_k_strict_win_any_realization": ratio_strict_any,
            "H5.5_aging5_identical_to_fifo": aging_identical,
        },
        "fidelity_max_abs_rel_err_pct": max(fidelity_errors) if fidelity_errors else None,
        "fidelity_not_applicable": sorted(set(fidelity_not_applicable)),
        "noise": noise_rows,
        "fidelity": fidelity_rows,
        "paired_spread": paired_spread,
    }
    (args.out / "replay_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# E5 真实服务时间重放（离线）")
    lines.append("")
    lines.append(f"- 真实运行目录：`{args.root}`；重放容量 C={args.capacity}；标定方式 `{args.calibration_mode}`")
    lines.append(f"- 服务实现：{[run.name for run in runs]}")
    lines.append("")
    lines.append("## 噪声底噪（同一策略跨服务实现）")
    lines.append("")
    lines.append("`all` 用全部服务实现；`src_capacity=N` 只用实测并发上限同为 N 的实现，")
    lines.append("避免把并发上限不同造成的系统性服务时间差异算进纯噪声。")
    lines.append("")
    lines.append("| 场景 | 口径 | 策略 | 指标 | 实现数 | min | max | 极差 | 极差% |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in noise_rows:
        lines.append(
            f"| {row.get('group', '-')} | {row['scope']} | {row['policy']} | {row['metric']} | "
            f"{row['n_realizations']} | {row['min']} | {row['max']} | {row['range']} | {row['range_pct']} |"
        )
    lines.append("")
    lines.append("## 保真度（重放 vs 实测）")
    lines.append("")
    lines.append("`batched` 调度器按批补位且有批次间隔，与重放器的“有空位立即补位”语义不同，")
    lines.append("其固定顺序重放只作记录，不参与 H5.2 判定。")
    lines.append("")
    lines.append("| 实现 | 调度器 | 模式 | 实测响应均值 | 重放响应均值 | 相对误差% | 实测越位对 | 重放越位对 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in fidelity_rows:
        note = "" if row["applicable"] else "（不适用）"
        lines.append(
            f"| {row['realization']} | {row['scheduler_kind']} | {row['mode']}{note} | "
            f"{row['measured_response_mean']} | {row['replay_response_mean']} | "
            f"{row['response_mean_rel_err_pct']} | {row['measured_overtake_pairs']} | "
            f"{row['replay_overtake_pairs']} |"
        )
    lines.append("")
    lines.append("## 配对效应的跨实现离散度")
    lines.append("")
    lines.append("同一份服务实现内策略相对 FIFO 的差值，再跨实现看离散度；最后一列是满足")
    lines.append("对应条件的实现数（分母为实现数）。")
    lines.append("")
    lines.append("| 策略 | 实现数 | 均值差均值 | 均值差范围 | 均值比均值 | 均值比范围 | 严格胜出 | 均值达标 | P95 达标 | 长 P99 达标 | Jain 达标 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in paired_spread:
        ratio = row["mean_ratio"]
        ratio_mean = ratio["mean"] if ratio else "—"
        ratio_range = f"{ratio['min']} ~ {ratio['max']}" if ratio else "—"
        lines.append(
            f"| {row['policy']} | {row['n_realizations']} | {row['diff']['mean']} | "
            f"{row['diff']['min']} ~ {row['diff']['max']} | {ratio_mean} | {ratio_range} | "
            f"{row['n_strict_win']} | {row['n_mean_gain']} | {row['n_p95_ok']} | "
            f"{row['n_long_ok']} | {row['n_jain_ok']} |"
        )
    lines.append("")
    lines.append("## 策略相对 fifo（同一服务实现内配对）")
    lines.append("")
    lines.append("| 实现 | 策略 | 响应均值差 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in paired_rows:
        lines.append(
            f"| {row['realization']} | {row['policy']} | {row['response_mean_diff']} | "
            f"{row['mean_ratio']} | {row['p95_ratio']} | {row['long_p99_ratio']} | "
            f"{row['jain_slowdown']} / {row['jain_slowdown_ref']} | {row['verdict']} |"
        )
    lines.append("")
    lines.append("## H5 判定")
    lines.append("")
    for key, value in summary["hypotheses"].items():
        lines.append(f"- {key}: {value}")
    if summary["fidelity_not_applicable"]:
        lines.append(
            f"- H5.2 未纳入的实现（非 bounded 调度器）：{summary['fidelity_not_applicable']}"
        )
    lines.append("")
    lines.append(
        "H5.5 的预注册口径是“四项标准在全部服务实现上成立”，对应 `*_all_realizations`；"
        "`*_any_realization` 只是探索性扫描，不作为结论。"
    )
    lines.append("")
    (args.out / "replay_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[real-replay] 写入 {args.out}")
    for key, value in summary["hypotheses"].items():
        print(f"[real-replay] {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
