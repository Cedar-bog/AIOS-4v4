"""E3c：E3 老化/比值扫描的确定性虚拟时间重放（预注册见 PREREG_v2.md §E3c）。

**这是确定性模型实验，不是实盘复测。** 策略函数（`aios.scheduler.policies.make_selection`）、
估计器（`aios.scheduler.duration.CalibratedPredictor`）、请求对象（`BenchLLMQuery`）与提示构造
（`benchmark.workload._build_messages`）全部使用真实代码；被替换的只有线程、墙钟与
`time.sleep`，换成虚拟时间事件循环。指标仍然走 `benchmark.metrics.analyze`，因此列口径与 E3
完全一致。

模型与变体参数在预注册中写定，参数只从 `aging-fidelity/summary.json` 的实测中位数读取，
不做任何手工调整。

产物：`docs-4v4/results-v2/aging-replay/`。
"""

from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aios.scheduler.policies import make_selection

from .experiments_aging import (
    CALIBRATION_SEED_OFFSET,
    CONDITIONS,
    CONFIG_DIR,
    RUN_COLUMNS,
    _extract_row,
    _overtaking,
    _prediction_accuracy,
    _spearman,
)
from .experiments_aging_verdicts import SCENARIOS, monotone_pairs, verdict_row
from .metrics import analyze
from .predictors import fit_calibration, make_predictor
from .query import BenchLLMQuery
from .scenario import generate, load_config
from .workload import _build_messages

ROOT = Path(__file__).resolve().parents[1]
OUT_ROOT = ROOT / "docs-4v4" / "results-v2" / "aging-replay"
TMP_ROOT = ROOT / ".v3_tmp_aging_replay"
FIDELITY = ROOT / "docs-4v4" / "results-v2" / "aging-fidelity" / "summary.json"
E3_RAW = ROOT / "docs-4v4" / "results-v2" / "aging" / "raw_runs.csv"

MAIN_SEEDS = {
    "v2_continuous_overload": tuple(range(0, 5)),
    "v2_continuous_long_heavy": tuple(range(0, 3)),
}
EXTENDED_SEEDS = {
    "v2_continuous_overload": tuple(range(5, 20)),
    "v2_continuous_long_heavy": tuple(range(3, 13)),
}

TICK_SECONDS = 0.015625
IDENTITY_COLUMNS = ("key", "scenario", "seed", "label", "policy", "selection_params", "predictor")
NUMERIC_COLUMNS = tuple(name for name in RUN_COLUMNS if name not in IDENTITY_COLUMNS)
EXTRA_COLUMNS = (
    "variant",
    "seed_set",
    "aging_fired",
    "aging_fired_requests",
    "ratio_fired",
    "ratio_fired_requests",
    "max_wait_at_selection_ms",
    "selection_calls",
    "branch_mismatch",
)
SELFCHECK_CASES = (
    ("R0", "v2_continuous_overload", 0, "fifo"),
    ("R0", "v2_continuous_overload", 0, "shortest"),
    ("R0", "v2_continuous_long_heavy", 0, "aging_1.0"),
)


class _ReplaySyscall:
    """策略与估计器实际读取的字段：`.query` 与 `._scheduler_enqueue_monotonic`。"""

    __slots__ = ("query", "_scheduler_enqueue_monotonic", "created_time", "row_index")

    def __init__(self, query: BenchLLMQuery, row_index: int) -> None:
        self.query = query
        self._scheduler_enqueue_monotonic = 0.0
        self.created_time = 0.0
        self.row_index = row_index


class _BranchObserver:
    """统计老化分支 / 比值分支的触发次数，并核对真实选择与分支条件一致。

    只在真实选择调用**之后**读取估计器（`predict` 无副作用），因此不会改变决策。
    """

    def __init__(self, inner: Any, predictor: Any, theta: Optional[float], k: Optional[float]) -> None:
        self._inner = inner
        self._predictor = predictor
        self._theta = theta
        self._k = k
        self.calls = 0
        self.aging_fired = 0
        self.aging_fired_requests = 0
        self.ratio_fired = 0
        self.ratio_fired_requests = 0
        self.max_wait_ms = 0.0
        self.branch_mismatch = 0

    @staticmethod
    def _wait(syscall: _ReplaySyscall, now: float) -> float:
        return max(0.0, now - syscall._scheduler_enqueue_monotonic)

    def __call__(self, waiting: Sequence[_ReplaySyscall], now: float) -> int:
        index = self._inner(list(waiting), now)
        self.calls += 1
        waits = [self._wait(item, now) for item in waiting]
        if waits:
            self.max_wait_ms = max(self.max_wait_ms, max(waits) * 1000.0)
        if self._theta is not None and waits:
            oldest = max(range(len(waiting)), key=lambda position: waits[position])
            if waits[oldest] >= self._theta:
                self.aging_fired += 1
                self.aging_fired_requests += 1
                if index != oldest:
                    self.branch_mismatch += 1
        if self._k is not None and waiting:
            ratios = []
            for item, wait in zip(waiting, waits):
                predicted = max(1.0, self._predictor.predict(item))
                ratios.append(wait * 1000.0 / predicted)
            best = max(range(len(waiting)), key=lambda position: ratios[position])
            if ratios[best] >= self._k:
                self.ratio_fired += 1
                self.ratio_fired_requests += 1
                if index != best:
                    self.branch_mismatch += 1
        return index


def _variant_parameters() -> Dict[str, Dict[str, Any]]:
    payload = json.loads(FIDELITY.read_text(encoding="utf-8"))
    pooled = payload["pooled"]
    delta_c = float(pooled["collector_delay_ms"]["median"] or 0.0)
    overshoot = float(pooled["sleep_overshoot_ms"]["median"] or 0.0)
    return {
        "R0": {"delta_c_ms": 0.0, "service_extra_ms": 0.0, "quantize": False,
               "quantize_clock": False, "phase_s": 0.0, "preregistered": True},
        "R1": {"delta_c_ms": delta_c, "service_extra_ms": 0.0, "quantize": False,
               "quantize_clock": False, "phase_s": 0.0, "preregistered": True},
        "R2": {"delta_c_ms": 0.0, "service_extra_ms": overshoot, "quantize": False,
               "quantize_clock": False, "phase_s": 0.0, "preregistered": True},
        "R3": {"delta_c_ms": 0.0, "service_extra_ms": 0.0, "quantize": True,
               "quantize_clock": False, "phase_s": 0.0, "preregistered": True},
        "R3b": {"delta_c_ms": 0.0, "service_extra_ms": 0.0, "quantize": True,
                "quantize_clock": False, "phase_s": TICK_SECONDS / 2.0, "preregistered": True},
        # 事后变体（未预注册）：连策略使用的时钟一起量化。不参与任何预注册判定。
        "R3c-post": {"delta_c_ms": 0.0, "service_extra_ms": 0.0, "quantize": True,
                     "quantize_clock": True, "phase_s": 0.0, "preregistered": False},
    }


def _quantize(value: float, phase: float) -> float:
    return round(math.floor((value + phase) / TICK_SECONDS) * TICK_SECONDS - phase, 3)


def _simulate(
    rows: Sequence[Dict[str, Any]],
    policy: str,
    selection_params: Dict[str, Any],
    calibration: Dict[str, Any],
    max_concurrency: int,
    params: Dict[str, Any],
    noise: Optional[Sequence[Tuple[float, float]]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, int]]:
    """`noise` 为 None 时行为与 E3c 完全一致。

    非 None 时按请求下标给出 `(服务偏差 ms, 估计器输入偏差 ms)`：实际服务时长加上前者，
    喂给估计器的观测时长改用 `计划服务 + 后者`，从而复现 E3b-3 测到的估计器输入偏差。
    """
    predictor = make_predictor(
        "calibrated",
        model_name="mock-model",
        cold_start_ms=500.0,
        window=32,
        params={"calibration": calibration},
    )
    theta = None
    k = None
    if policy == "aging_shortest":
        theta = float(selection_params.get("max_wait_seconds", 5.0))
    if policy == "ratio_threshold":
        k = float(selection_params.get("k", 1.0))
    inner = make_selection(policy, predictor, selection_params)
    observer = _BranchObserver(inner, predictor, theta, k)

    delta_c = float(params["delta_c_ms"]) / 1000.0
    extra = float(params["service_extra_ms"]) / 1000.0
    quantize = bool(params["quantize"])
    quantize_clock = bool(params["quantize_clock"])
    phase = float(params["phase_s"])

    def clock(value: float) -> float:
        return _quantize(value, phase) if quantize_clock else value

    syscalls: List[_ReplaySyscall] = []
    for index, row in enumerate(rows):
        if int(row["step_index"]) != 0:
            raise SystemExit("[replay] 场景出现多步请求，模型未定义链式到达，直接报错")
        query = BenchLLMQuery(
            messages=_build_messages(int(row["prompt_tokens"]), row.get("prompt_class")),
            max_new_tokens=int(row["max_tokens"]),
            action_type="chat",
            temperature=None,
            bench_request_id=row["request_id"],
            bench_task_id=row["task_id"],
            bench_step_index=int(row["step_index"]),
            bench_service_ms=float(row["service_ms"]),
            bench_fault=row.get("fault") or "ok",
            bench_output_tokens=int(row.get("output_tokens") or 0),
        )
        syscalls.append(_ReplaySyscall(query, index))

    order = sorted(range(len(rows)), key=lambda index: (float(rows[index]["arrival_offset_ms"]), index))
    arrivals = [(float(rows[index]["arrival_offset_ms"]) / 1000.0, index) for index in order]

    events: List[Dict[str, Any]] = []
    waiting: List[_ReplaySyscall] = []
    in_flight: Dict[int, float] = {}
    completions: List[Tuple[float, int, int]] = []
    cursor = 0
    seq = 0
    clamped = {"service": 0, "observe": 0}

    def emit(name: str, syscall: _ReplaySyscall, ts: float, **fields: Any) -> None:
        record = {
            "event": name,
            "ts": _quantize(ts, phase) if quantize else round(ts, 6),
            "bench_request_id": syscall.query.bench_request_id,
            "bench_task_id": syscall.query.bench_task_id,
            "bench_step_index": syscall.query.bench_step_index,
        }
        record.update(fields)
        events.append(record)

    def dispatch(now: float) -> None:
        nonlocal seq
        while waiting and len(in_flight) < max_concurrency:
            index = observer(waiting, clock(now))
            syscall = waiting.pop(index)
            in_flight[syscall.row_index] = now
            emit("batch", syscall, now)
            emit("admit", syscall, now, in_flight=len(in_flight))
            emit("predict", syscall, now,
                 predicted_ms=round(predictor.predict(syscall), 3))
            emit("exec_start", syscall, now)
            emit("backend_start", syscall, now)
            service = float(rows[syscall.row_index]["service_ms"]) / 1000.0 + extra
            if noise is not None:
                service += noise[syscall.row_index][0] / 1000.0
                if service < 0.001:
                    service = 0.001
                    clamped["service"] += 1
            done = now + service
            seq += 1
            heapq.heappush(completions, (done, seq, syscall.row_index))

    while True:
        next_arrival = arrivals[cursor][0] if cursor < len(arrivals) else math.inf
        next_completion = completions[0][0] if completions else math.inf
        if next_arrival == math.inf and next_completion == math.inf:
            break
        now = min(next_arrival, next_completion)

        while completions and completions[0][0] <= now:
            done, _, row_index = heapq.heappop(completions)
            syscall = syscalls[row_index]
            fault = rows[row_index].get("fault") or "ok"
            emit("backend_done", syscall, done, fault=fault)
            emit("notify", syscall, done)
            emit("return", syscall, done, status_code=200, error=None)
            elapsed_ms = (done - in_flight[row_index]) * 1000.0
            if noise is not None:
                observed = float(rows[row_index]["service_ms"]) + noise[row_index][1]
                if observed < 0.0:
                    observed = 0.0
                    clamped["observe"] += 1
                predictor.observe(syscall, observed)
            else:
                predictor.observe(syscall, elapsed_ms)
            in_flight.pop(row_index)
            emit("release", syscall, done, in_flight=len(in_flight))

        while cursor < len(arrivals) and arrivals[cursor][0] <= now:
            arrive_time, row_index = arrivals[cursor]
            cursor += 1
            syscall = syscalls[row_index]
            emit("arrive", syscall, arrive_time)
            emit("enqueue", syscall, arrive_time)
            syscall._scheduler_enqueue_monotonic = clock(arrive_time + delta_c)
            waiting.append(syscall)

        dispatch(now)

    if waiting or in_flight or completions:
        raise SystemExit("[replay] 仿真结束时仍有未完成请求，模型实现有误")

    instrumentation = {
        "aging_fired": observer.aging_fired,
        "aging_fired_requests": observer.aging_fired_requests,
        "ratio_fired": observer.ratio_fired,
        "ratio_fired_requests": observer.ratio_fired_requests,
        "max_wait_at_selection_ms": round(observer.max_wait_ms, 3),
        "selection_calls": observer.calls,
        "branch_mismatch": observer.branch_mismatch,
    }
    return events, instrumentation, clamped


def _run_replay(
    job_dir: Path,
    rows: Sequence[Dict[str, Any]],
    config: Dict[str, Any],
    policy: str,
    selection_params: Dict[str, Any],
    calibration: Dict[str, Any],
    params: Dict[str, Any],
    noise: Optional[Sequence[Tuple[float, float]]] = None,
) -> Dict[str, Any]:
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    with (job_dir / "scenario.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    events, instrumentation, clamped = _simulate(
        rows, policy, selection_params, calibration,
        int(config.get("max_concurrency", 4)), params, noise,
    )
    with (job_dir / "events.jsonl").open("w", encoding="utf-8") as fh:
        for record in events:
            fh.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")

    summary = analyze(str(job_dir))
    combined = summary["combined"]
    return {
        "overview": combined["overview"],
        "metrics": combined["groups"]["all"]["metrics"],
        "accuracy": _prediction_accuracy(job_dir / "requests.csv"),
        "overtaking": _overtaking(job_dir),
        "instrumentation": instrumentation,
        "clamping": clamped,
    }


def _scenario_cache(scenario: str, seed: int) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]:
    base_config = load_config(str(CONFIG_DIR / f"{scenario}.yaml"))
    config = dict(base_config)
    config["seed"] = seed
    rows = generate(config)
    calibration_config = dict(base_config)
    calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
    calibration = fit_calibration(generate(calibration_config))
    return rows, config, calibration


def _replay_one(
    variant: str,
    params: Dict[str, Any],
    scenario: str,
    seed: int,
    label: str,
    policy: str,
    selection_params: Dict[str, Any],
    seed_set: str,
    cache: Dict[Tuple[str, int], Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]],
) -> Dict[str, Any]:
    key = (scenario, seed)
    if key not in cache:
        cache[key] = _scenario_cache(scenario, seed)
    rows, config, calibration = cache[key]
    job_dir = TMP_ROOT / variant / scenario / f"{label}_seed{seed}"
    result = _run_replay(job_dir, rows, config, policy, selection_params, calibration, params)
    row = _extract_row(
        f"{variant}/{scenario}/{label}/seed{seed}",
        scenario, seed, label, policy, selection_params, result,
    )
    row["variant"] = variant
    row["seed_set"] = seed_set
    row.update(result["instrumentation"])
    shutil.rmtree(job_dir, ignore_errors=True)
    return row


def _selfcheck_payload() -> List[Dict[str, Any]]:
    variants = _variant_parameters()
    cache: Dict[Tuple[str, int], Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]] = {}
    conditions = {label: (policy, params) for label, policy, params in CONDITIONS}
    payload = []
    for variant, scenario, seed, label in SELFCHECK_CASES:
        policy, selection_params = conditions[label]
        row = _replay_one(variant, variants[variant], scenario, seed, label,
                          policy, selection_params, "main", cache)
        payload.append({name: row[name] for name in NUMERIC_COLUMNS})
    return payload


def _fidelity_checks(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    fifo_violations = [row for row in rows if row["label"] == "fifo" and float(row["overtake_pairs"]) != 0]
    delivered_violations = [row for row in rows if row["delivered"] != row["requests"]]
    peak_violations = [row for row in rows if int(row["peak_concurrency"]) > 8]
    notify_violations = [
        row for row in rows
        if int(row["notify_missing"]) != 0 or int(row["notify_duplicate"]) != 0
    ]
    mismatch = [row for row in rows if int(row["branch_mismatch"]) != 0]
    return {
        "fifo_overtake_violations": len(fifo_violations),
        "delivered_violations": len(delivered_violations),
        "peak_concurrency_violations": len(peak_violations),
        "notify_violations": len(notify_violations),
        "branch_mismatch_runs": len(mismatch),
        "passed": not (fifo_violations or delivered_violations or peak_violations
                       or notify_violations or mismatch),
    }


def _identity(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    index = {(row["variant"], row["scenario"], row["label"], int(row["seed"])): row for row in rows}
    pairs = (("ratio_0", "hrrn"), ("ratio_inf", "shortest"))
    entries: List[Dict[str, Any]] = []
    for variant in sorted({row["variant"] for row in rows}):
        for scenario in SCENARIOS:
            seeds = sorted({int(row["seed"]) for row in rows
                            if row["variant"] == variant and row["scenario"] == scenario
                            and row["seed_set"] == "main"})
            for left, right in pairs:
                compared = 0
                mismatches: List[Dict[str, Any]] = []
                for seed in seeds:
                    a = index.get((variant, scenario, left, seed))
                    b = index.get((variant, scenario, right, seed))
                    if a is None or b is None:
                        continue
                    for column in NUMERIC_COLUMNS:
                        compared += 1
                        if a[column] != b[column]:
                            mismatches.append({"seed": seed, "column": column,
                                               "left": a[column], "right": b[column]})
                entries.append({
                    "variant": variant,
                    "scenario": scenario,
                    "left": left,
                    "right": right,
                    "seeds": len(seeds),
                    "values_compared": compared,
                    "mismatches": len(mismatches),
                    "examples": mismatches[:5],
                })
    return entries


def _monotone(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    index = {(row["variant"], row["scenario"], row["label"], int(row["seed"])): row for row in rows}
    ratio_labels = ("ratio_0", "ratio_0.5", "ratio_1", "ratio_2", "ratio_4", "ratio_inf")
    aging_labels = ("aging_0.25", "aging_1.0", "aging_5.0")
    entries: List[Dict[str, Any]] = []
    for variant in sorted({row["variant"] for row in rows}):
        for scenario in SCENARIOS:
            seeds = sorted({int(row["seed"]) for row in rows
                            if row["variant"] == variant and row["scenario"] == scenario
                            and row["seed_set"] == "main"})
            if not seeds:
                continue
            runs = {(scenario, row["label"], int(row["seed"])): row for row in rows
                    if row["variant"] == variant and row["scenario"] == scenario}
            for labels, column, expect_decrease in (
                (ratio_labels, "response_mean", True),
                (aging_labels, "long_p99_queue_wait_ms", False),
            ):
                pairs = monotone_pairs(runs, scenario, labels, column, seeds, expect_decrease)
                spearmans = []
                for seed in seeds:
                    values = [float(runs[(scenario, label, seed)][column]) for label in labels]
                    rho = _spearman(list(range(len(labels))), values)
                    if rho is not None:
                        spearmans.append(rho)
                for pair in pairs:
                    pair["variant"] = variant
                    pair["scenario"] = scenario
                    pair["seeds"] = len(seeds)
                    pair["spearman_mean"] = round(fmean(spearmans), 4) if spearmans else None
                    pair["spearman_min"] = round(min(spearmans), 4) if spearmans else None
                    pair["spearman_max"] = round(max(spearmans), 4) if spearmans else None
                    entries.append(pair)
    return entries


def _crosscheck(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    with E3_RAW.open(encoding="utf-8", newline="") as fh:
        e3_rows = list(csv.DictReader(fh))
    labels = [label for label, _policy, _params in CONDITIONS]
    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        replay_means = []
        e3_means = []
        per_label = []
        for label in labels:
            values = [float(row["response_mean"]) for row in rows
                      if row["variant"] == "R0" and row["scenario"] == scenario
                      and row["label"] == label and row["seed_set"] == "main"]
            archived = [float(row["response_mean"]) for row in e3_rows
                        if row["scenario"] == scenario and row["label"] == label]
            if not values or not archived:
                continue
            replay_mean = fmean(values)
            e3_mean = fmean(archived)
            replay_means.append(replay_mean)
            e3_means.append(e3_mean)
            per_label.append({
                "label": label,
                "replay_mean": round(replay_mean, 3),
                "e3_mean": round(e3_mean, 3),
                "ratio": round(replay_mean / e3_mean, 4) if e3_mean else None,
            })
        rho = _spearman(replay_means, e3_means) if len(replay_means) >= 3 else None
        if rho is None:
            verdict = "无法计算"
        elif rho >= 0.7:
            verdict = "模型可复现 E3 的条件排序"
        elif rho >= 0.3:
            verdict = "部分一致"
        else:
            verdict = "不一致：E3 的条件差异不能由该确定性模型解释"
        entries.append({
            "scenario": scenario,
            "labels": len(per_label),
            "spearman": rho,
            "verdict": verdict,
            "per_label": per_label,
        })
    return {"entries": entries}


def _verdicts(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    main_rows = [row for row in rows if row["variant"] == "R0" and row["seed_set"] == "main"]
    entries: List[Dict[str, Any]] = []
    for scenario in SCENARIOS:
        subset = [row for row in main_rows if row["scenario"] == scenario]
        if not subset:
            continue
        for label, _policy, _params in CONDITIONS:
            if label == "fifo":
                continue
            entries.append(verdict_row(subset, scenario, label))
    return entries


def _write_outputs(rows: Sequence[Dict[str, Any]], params: Dict[str, Dict[str, Any]],
                   checks: Dict[str, Any], determinism: Dict[str, Any],
                   identity: Sequence[Dict[str, Any]], monotone: Sequence[Dict[str, Any]],
                   crosscheck: Dict[str, Any], verdicts: Sequence[Dict[str, Any]]) -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    fieldnames = list(RUN_COLUMNS) + list(EXTRA_COLUMNS)
    with (OUT_ROOT / "raw_runs.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    payload = {
        "variants": params,
        "runs": len(rows),
        "fidelity_checks": checks,
        "determinism": determinism,
        "identity": list(identity),
        "monotone": list(monotone),
        "crosscheck": crosscheck,
        "verdicts": list(verdicts),
    }
    (OUT_ROOT / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    def _fmt(value: Any, digits: int = 3) -> str:
        if value is None:
            return "—"
        if isinstance(value, float):
            return f"{value:.{digits}f}"
        return str(value)

    lines: List[str] = []
    lines.append("# E3c 确定性虚拟时间重放（2026-12-23）")
    lines.append("")
    lines.append("预注册见 `PREREG_v2.md` §E3c；脚本 `benchmark/experiments_aging_replay.py`。")
    lines.append("**这是确定性模型实验，不是实盘复测。** 策略函数、估计器、请求对象与提示构造"
                 "使用真实代码；线程、墙钟与 `time.sleep` 被替换为虚拟时间事件循环。")
    lines.append("")
    lines.append("## 一、变体参数（全部取自 E3b-3 实测中位数，未手工调整）")
    lines.append("")
    lines.append("| 变体 | δ_c (ms) | 服务超额 (ms) | 事件 ts 量化 | 策略时钟量化 | 相位 (s) | 预注册 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for name in sorted(params):
        item = params[name]
        lines.append(
            f"| {name} | {_fmt(item['delta_c_ms'], 3)} | {_fmt(item['service_extra_ms'], 3)} | "
            f"{'是' if item['quantize'] else '否'} | {'是' if item['quantize_clock'] else '否'} | "
            f"{_fmt(item['phase_s'], 6)} | {'是' if item['preregistered'] else '否（事后）'} |"
        )
    lines.append("")
    lines.append(f"- 运行总数 {len(rows)}（主集 {sum(1 for row in rows if row['seed_set'] == 'main')}，"
                 f"扩展集 {sum(1 for row in rows if row['seed_set'] == 'extended')}）。")
    lines.append("")
    lines.append("## 二、保真自检（H3c-8）")
    lines.append("")
    lines.append("| 检查 | 违反数 |")
    lines.append("| --- | --- |")
    lines.append(f"| `fifo` 的 `overtake_pairs != 0` | {checks['fifo_overtake_violations']} |")
    lines.append(f"| `delivered != requests` | {checks['delivered_violations']} |")
    lines.append(f"| `peak_concurrency > 8` | {checks['peak_concurrency_violations']} |")
    lines.append(f"| 通知缺失或重复 | {checks['notify_violations']} |")
    lines.append(f"| 分支条件与真实选择不一致 | {checks['branch_mismatch_runs']} |")
    lines.append("")
    lines.append(f"- 跨进程确定性：{determinism['verdict']}"
                 f"（比较 {determinism['cases']} 个 (变体, 场景, 种子, 条件)，"
                 f"共 {determinism['values']} 个数值）。")
    if determinism.get("examples"):
        lines.append(f"- 不一致示例：`{json.dumps(determinism['examples'], ensure_ascii=False)}`")
    lines.append(f"- 自检总结：{'全部通过' if checks['passed'] and determinism['passed'] else '存在违反，见上'}。")
    lines.append("")
    (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    identity_lines: List[str] = []
    identity_lines.append("# E3c 恒等性（H3c-1 / H3c-2）")
    identity_lines.append("")
    identity_lines.append("| 变体 | 场景 | 比较 | 种子数 | 比较值数 | 不一致数 |")
    identity_lines.append("| --- | --- | --- | --- | --- | --- |")
    for entry in identity:
        identity_lines.append(
            f"| {entry['variant']} | {entry['scenario']} | {entry['left']} vs {entry['right']} | "
            f"{entry['seeds']} | {entry['values_compared']} | {entry['mismatches']} |"
        )
    identity_lines.append("")
    for entry in identity:
        if entry["examples"]:
            identity_lines.append(
                f"- `{entry['variant']}/{entry['scenario']}/{entry['left']} vs {entry['right']}` "
                f"首个不一致：`{json.dumps(entry['examples'][0], ensure_ascii=False)}`"
            )
    identity_lines.append("")
    (OUT_ROOT / "identity.md").write_text("\n".join(identity_lines) + "\n", encoding="utf-8")

    monotone_lines: List[str] = []
    monotone_lines.append("# E3c 单调性（H3c-4 / H3c-5）")
    monotone_lines.append("")
    monotone_lines.append("| 变体 | 场景 | 指标 | 相邻对 | 预期 | 严格 | 持平 | 反向 | 一致 | Spearman 均值 |")
    monotone_lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for entry in monotone:
        monotone_lines.append(
            f"| {entry['variant']} | {entry['scenario']} | {entry['column']} | "
            f"{entry['left']}→{entry['right']} | {entry['expect']} | {entry['strict_expected']} | "
            f"{entry['ties']} | {entry['reverse']} | "
            f"{'是' if entry['direction_consistent'] else '否'} | "
            f"{_fmt(entry.get('spearman_mean'), 4)} |"
        )
    monotone_lines.append("")
    (OUT_ROOT / "monotone.md").write_text("\n".join(monotone_lines) + "\n", encoding="utf-8")

    cross_lines: List[str] = []
    cross_lines.append("# E3c 与 E3 归档的一致性（H3c-6）与模型内阈值重判（H3c-7）")
    cross_lines.append("")
    for entry in crosscheck["entries"]:
        cross_lines.append(f"## {entry['scenario']}")
        cross_lines.append("")
        cross_lines.append(f"- 12 条件 `response_mean` 均值的 Spearman ρ = **{_fmt(entry['spearman'], 4)}**"
                           f" → {entry['verdict']}。")
        cross_lines.append("")
        cross_lines.append("| 条件 | R0 均值 | E3 归档均值 | R0/E3 |")
        cross_lines.append("| --- | --- | --- | --- |")
        for item in entry["per_label"]:
            cross_lines.append(
                f"| {item['label']} | {_fmt(item['replay_mean'])} | {_fmt(item['e3_mean'])} | "
                f"{_fmt(item['ratio'], 4)} |"
            )
        cross_lines.append("")
    cross_lines.append("## 模型内阈值重判（R0 主集）")
    cross_lines.append("")
    cross_lines.append("**必须同时读**：模型内判定不能迁移到实盘；实盘 MDE 为 0.16–0.28"
                       "（`aging-repeat/noise_power.md`），且模型使用计划服务时间与零延迟。")
    cross_lines.append("")
    cross_lines.append("| 场景 | 条件 | mean 比值 | p95 比值 | long_p99 比值 | jain 差 | verdict |")
    cross_lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for entry in verdicts:
        cross_lines.append(
            f"| {entry['scenario']} | {entry['label']} | {_fmt(entry['mean_response_ratio'], 4)} | "
            f"{_fmt(entry['p95_response_ratio'], 4)} | {_fmt(entry['long_p99_wait_ratio'], 4)} | "
            f"{_fmt(entry['jain_slowdown_diff'], 4)} | {entry['verdict']} |"
        )
    cross_lines.append("")
    (OUT_ROOT / "crosscheck.md").write_text("\n".join(cross_lines) + "\n", encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["full", "selfcheck"], default="full")
    args = parser.parse_args(argv)

    if args.mode == "selfcheck":
        print(json.dumps(_selfcheck_payload(), ensure_ascii=False, sort_keys=True))
        return 0

    params = _variant_parameters()
    conditions = {label: (policy, selection_params) for label, policy, selection_params in CONDITIONS}
    cache: Dict[Tuple[str, int], Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]] = {}

    rows: List[Dict[str, Any]] = []
    for variant in ("R0", "R1", "R2", "R3", "R3b", "R3c-post"):
        for scenario in SCENARIOS:
            for seed in MAIN_SEEDS[scenario]:
                for label, policy, selection_params in CONDITIONS:
                    row = _replay_one(variant, params[variant], scenario, seed, label,
                                      policy, selection_params, "main", cache)
                    rows.append(row)
        if variant == "R0":
            for scenario in SCENARIOS:
                for seed in EXTENDED_SEEDS[scenario]:
                    for label, policy, selection_params in CONDITIONS:
                        row = _replay_one(variant, params[variant], scenario, seed, label,
                                          policy, selection_params, "extended", cache)
                        rows.append(row)
        print(f"[replay] {variant} 完成，累计 {len(rows)} 次重放", flush=True)

    checks = _fidelity_checks(rows)

    process = subprocess.run(
        [sys.executable, "-m", "benchmark.experiments_aging_replay", "--mode", "selfcheck"],
        capture_output=True, text=True, check=True, cwd=str(ROOT),
    )
    remote = json.loads(process.stdout.strip().splitlines()[-1])
    index = {(row["variant"], row["scenario"], row["label"], int(row["seed"])): row
             for row in rows}
    mismatches: List[Dict[str, Any]] = []
    values = 0
    for case, payload in zip(SELFCHECK_CASES, remote):
        variant, scenario, seed, label = case
        local = index[(variant, scenario, label, seed)]
        for name in NUMERIC_COLUMNS:
            values += 1
            if local[name] != payload[name]:
                mismatches.append({"case": list(case), "column": name,
                                   "main": local[name], "subprocess": payload[name]})
    determinism = {
        "cases": len(SELFCHECK_CASES),
        "values": values,
        "mismatches": len(mismatches),
        "examples": mismatches[:5],
        "passed": not mismatches,
        "verdict": "两个独立进程的结果逐位相同" if not mismatches else "两个独立进程的结果不一致",
    }

    identity = _identity(rows)
    monotone = _monotone(rows)
    crosscheck = _crosscheck(rows)
    verdicts = _verdicts(rows)
    _write_outputs(rows, params, checks, determinism, identity, monotone, crosscheck, verdicts)

    print(f"[replay] runs={len(rows)} checks_passed={checks['passed']} "
          f"determinism_passed={determinism['passed']}")
    print(f"[replay] wrote {OUT_ROOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
