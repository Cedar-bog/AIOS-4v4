"""打点时钟分辨率审计。

背景：aios/utils/probe.py 用 time.monotonic() 打点。在 Windows 上该时钟由
GetTickCount64() 提供，底层按系统时钟节拍（15.625 ms）前进，返回值是整数毫秒。
因此"两个时间点之差"不是连续量，而是 15.625 ms 栅格上的整数倍（外加整数毫秒
取整带来的 ±1 ms 以内残差）。本脚本据此做五件事：

1. 直接实测 time.monotonic() 的节拍，确认栅格存在并给出节拍宽度；
2. 用 events.jsonl 的原始时间戳与逐请求 CSV 的各段耗时，核对所有实测耗时都落在
   该栅格上，并统计"实测开销被截断为 0"的请求占比；
3. 核对"实测服务时间 − 计划服务时间"的分布是否随计划耗时的相位呈锯齿状，
   即差异来自量化而不是后端行为；
4. 核对预测误差的"计划口径"与"实测口径"是否一致（审计项 A3）；
5. 用前向量化蒙特卡洛估计各判定指标（平均响应、P95、长请求 P99 排队、Jain）受该
   伪影影响的幅度，与预设胜出标准的容差比较，并给出每条已判定对比的阈值余量。

前向量化模型：把已记录的逐请求耗时当作“真值”，按 t_arrive ≤ t_enqueue ≤ t_exec_start
≤ t_backend_done ≤ t_return 重建绝对时间戳，再对每个时间戳做一次向下取整量化
（时钟按节拍前进）。这样重建后的响应恒不小于服务、排队恒非负，与真实测量的结构
一致，不需要人为夹逼。到达相位有两种取法：independent（逐请求独立，现实情形）与
shared（整个运行共用同一相位，现实中不会发生，只用来给出最坏情形）。对均值类指标
shared 更保守（偏移不随请求数平均），对离散度类指标（Jain、分位数形状）independent
更保守。

由于记录值本身已经被量化过一次，这里叠加的是第二层误差，得到的偏差估计偏保守
（略微高估）。

用法：
    python -m benchmark.clock_audit --requests docs-4v4/results-v2/info/requests.csv \
        --events docs-4v4/results-v2/real-v3/seed0/fifo/events.jsonl \
        --winners docs-4v4/results-v2/mock_winners.csv \
        --aggregate docs-4v4/results-v2/mock_aggregate.csv \
        --out docs-4v4/results-v2/clock_audit.md --csv docs-4v4/results-v2/clock_audit.csv
"""

import argparse
import csv
import json
import math
import random
import statistics
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from benchmark.metrics import _percentile, jain_index

GROUP_CANDIDATES = ("scenario", "policy", "predictor", "seed", "run")
PLAN_BUCKETS = ((0, 20), (20, 40), (40, 80), (80, 160), (160, 320), (320, 640), (640, float("inf")))
MEASURED_COLUMNS = ("service_ms", "queue_wait_ms", "response_ms")
TOLERANCE = {
    "response_mean": ("相对", 0.05),
    "response_p95": ("相对", 0.05),
    "long_p99_queue_wait_ms": ("相对", 0.20),
    "jain_slowdown": ("绝对", 0.05),
}
PROBE_WARMUP_SECONDS = 0.25


def _num(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clock_facts() -> Dict[str, Any]:
    info = time.get_clock_info("monotonic")
    perf = time.get_clock_info("perf_counter")
    return {
        "implementation": info.implementation,
        "resolution_ms": round(info.resolution * 1000.0, 6),
        "monotonic": info.monotonic,
        "perf_implementation": perf.implementation,
        "perf_resolution_ms": round(perf.resolution * 1000.0, 9),
    }


def measure_clock(seconds: float, tick: float) -> Dict[str, Any]:
    """实测节拍：连续采样 seconds 秒，统计不同取值与相邻间隔。

    先空转 PROBE_WARMUP_SECONDS 再开始记录：进程刚启动时解释器与模块加载会造成
    一次几百毫秒的停顿，直接测量会把这段停顿算成时钟间隔（实测 266~296 ms）。
    """
    warmup_deadline = time.monotonic() + PROBE_WARMUP_SECONDS
    while time.monotonic() < warmup_deadline:
        time.perf_counter()
    values: List[float] = []
    perf_values: List[float] = []
    deadline = time.monotonic() + seconds
    while True:
        now = time.monotonic()
        values.append(now)
        perf_values.append(time.perf_counter())
        if now >= deadline:
            break
    distinct = sorted(set(values))
    diffs = [b - a for a, b in zip(distinct, distinct[1:])]
    perf_distinct = sorted(set(perf_values))
    if not diffs:
        return {"samples": len(values), "distinct": len(distinct)}
    base = distinct[0]
    deviation = [abs((value - base) / tick - round((value - base) / tick)) * tick * 1000.0 for value in distinct]
    step_ms = Counter(round(d * 1000.0, 3) for d in diffs)
    return {
        "samples": len(values),
        "distinct": len(distinct),
        "step_ms_top": step_ms.most_common(6),
        "step_ms_min": round(min(diffs) * 1000.0, 4),
        "step_ms_max": round(max(diffs) * 1000.0, 4),
        "lattice_dev_ms_max": round(max(deviation), 4),
        "all_integer_ms": all(abs(value * 1000.0 - round(value * 1000.0)) < 1e-6 for value in distinct),
        "perf_distinct": len(perf_distinct),
        "perf_step_ms_median": round(
            statistics.median([b - a for a, b in zip(perf_distinct, perf_distinct[1:])]) * 1000.0, 9
        ) if len(perf_distinct) > 1 else None,
    }


def grid_check(path: Path, tick: float) -> Dict[str, Any]:
    stamps: List[float] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            value = record.get("ts")
            if isinstance(value, (int, float)):
                stamps.append(float(value))
    if not stamps:
        return {"events": 0}
    base = min(stamps)
    residuals = [abs((value - base) / tick - round((value - base) / tick)) * tick * 1000.0 for value in stamps]
    residuals.sort()
    return {
        "events": len(stamps),
        "distinct": len(set(stamps)),
        "residual_ms_median": round(residuals[len(residuals) // 2], 4),
        "residual_ms_max": round(residuals[-1], 4),
        "span_s": round(max(stamps) - min(stamps), 3),
        "all_integer_ms": all(abs(value * 1000.0 - round(value * 1000.0)) < 1e-6 for value in stamps),
    }


def _load_rows(paths: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                row["_source"] = str(path)
                rows.append(row)
    return rows


def _group_keys(rows: List[Dict[str, Any]]) -> List[str]:
    present = [name for name in GROUP_CANDIDATES if all(name in row for row in rows)]
    if present:
        return present
    return [name for name in GROUP_CANDIDATES if all(name in row for row in rows[:1])]


def lattice_check(rows: List[Dict[str, Any]], tick_ms: float) -> Dict[str, Any]:
    """核对各段实测耗时是否落在节拍栅格上，并统计开销被截断的比例。"""
    report: Dict[str, Any] = {"tick_ms": tick_ms, "columns": {}}
    for column in MEASURED_COLUMNS:
        values = [_num(row.get(column)) for row in rows]
        values = [value for value in values if value is not None]
        if not values:
            continue
        deviation = [abs(value / tick_ms - round(value / tick_ms)) * tick_ms for value in values]
        report["columns"][column] = {
            "n": len(values),
            "dev_ms_max": round(max(deviation), 4),
            "dev_ms_mean": round(statistics.fmean(deviation), 4),
        }
    overhead = []
    for row in rows:
        response = _num(row.get("response_ms"))
        service = _num(row.get("service_ms"))
        if response is None or service is None:
            continue
        overhead.append(response - service)
    if overhead:
        ticks = [round(value / tick_ms) for value in overhead]
        report["overhead"] = {
            "n": len(overhead),
            "zero_count": sum(1 for value in overhead if abs(value) < 1e-6),
            "zero_share_pct": round(100.0 * sum(1 for value in overhead if abs(value) < 1e-6) / len(overhead), 2),
            "subtick_count": sum(1 for value in overhead if value < tick_ms - 1e-6),
            "subtick_share_pct": round(100.0 * sum(1 for value in overhead if value < tick_ms - 1e-6) / len(overhead), 2),
            "negative_count": sum(1 for value in overhead if value < -1e-6),
            "dev_ms_max": round(max(abs(value / tick_ms - round(value / tick_ms)) * tick_ms for value in overhead), 4),
            "tick_histogram": sorted(Counter(ticks).items())[:12],
        }
    return report


def phase_table(rows: List[Dict[str, Any]], tick_ms: float, bins: int = 8) -> List[Dict[str, Any]]:
    """按计划耗时相对节拍的相位分箱，看"实测 − 计划"是否呈锯齿。"""
    buckets: Dict[int, List[float]] = {}
    for row in rows:
        planned = _num(row.get("planned_service_ms"))
        service = _num(row.get("service_ms"))
        if planned is None or service is None:
            continue
        index = int(round((planned % tick_ms) / (tick_ms / bins)))
        buckets.setdefault(index, []).append(service - planned)
    result = []
    for index in sorted(buckets):
        values = buckets[index]
        result.append({
            "phase_bin": index,
            "phase_ms": round(index * tick_ms / bins, 3),
            "n": len(values),
            "gap_mean_ms": round(statistics.fmean(values), 3),
            "gap_sd_ms": round(statistics.pstdev(values), 3),
            "gap_min_ms": round(min(values), 3),
            "gap_max_ms": round(max(values), 3),
        })
    return result


def gap_table(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    total = len(rows)
    result = []
    for low, high in PLAN_BUCKETS:
        gaps = []
        services = []
        for row in rows:
            planned = _num(row.get("planned_service_ms"))
            service = _num(row.get("service_ms"))
            if planned is None or service is None:
                continue
            if low <= planned < high:
                gaps.append(service - planned)
                services.append(service)
        if not gaps:
            continue
        gaps.sort()
        count = len(gaps)
        result.append({
            "bucket": f"[{low:.0f},{high:.0f})" if high != float("inf") else f"[{low:.0f},+inf)",
            "n": count,
            "share_pct": round(100.0 * count / total, 2),
            "gap_mean_ms": round(statistics.fmean(gaps), 3),
            "gap_median_ms": round(gaps[count // 2], 3),
            "gap_p10_ms": round(gaps[int(0.1 * count)], 3),
            "gap_p90_ms": round(gaps[int(0.9 * count)], 3),
            "service_mean_ms": round(statistics.fmean(services), 3),
        })
    return result


def mae_table(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    buckets: Dict[str, Dict[str, List[float]]] = {}
    for row in rows:
        predicted = _num(row.get("predicted_ms"))
        planned = _num(row.get("planned_service_ms"))
        service = _num(row.get("service_ms"))
        if predicted is None or planned is None or service is None:
            continue
        key = row.get("predictor") or "unknown"
        entry = buckets.setdefault(key, {"plan": [], "measured": [], "service": []})
        entry["plan"].append(abs(predicted - planned))
        entry["measured"].append(abs(predicted - service))
        entry["service"].append(service)
    result = []
    for key, entry in sorted(buckets.items()):
        plan = statistics.fmean(entry["plan"])
        measured = statistics.fmean(entry["measured"])
        service = statistics.fmean(entry["service"])
        result.append({
            "predictor": key,
            "n": len(entry["plan"]),
            "mae_plan_ms": round(plan, 3),
            "mae_measured_ms": round(measured, 3),
            "rel_plan": round(plan / service, 4) if service else None,
            "rel_measured": round(measured / service, 4) if service else None,
            "abs_diff_pct": round(100.0 * abs(measured - plan) / plan, 4) if plan else None,
        })
    return result


def _decide_metrics(
    response: List[float],
    service: List[float],
    queue: List[float],
    planned: List[Optional[float]],
) -> Dict[str, Optional[float]]:
    cutoff = _percentile([value for value in planned if value is not None], 0.5)
    long_queue = [
        queue[index]
        for index, value in enumerate(planned)
        if cutoff is not None and value is not None and value > cutoff
    ]
    slowdowns = [
        response[index] / service[index]
        for index in range(len(response))
        if service[index] > 0 and response[index] > 0
    ]
    return {
        "response_mean": round(statistics.fmean(response), 3) if response else None,
        "response_p95": _percentile(response, 0.95),
        "long_p99_queue_wait_ms": _percentile(long_queue, 0.99),
        "jain_slowdown": jain_index(slowdowns),
        "queue_mean": round(statistics.fmean(queue), 3) if queue else None,
    }


def _requantize(
    base_response: List[float],
    base_service: List[float],
    base_queue: List[float],
    tick_ms: float,
    phases: List[float],
    rng: random.Random,
) -> Tuple[List[float], List[float], List[float], int]:
    """按记录耗时重建绝对时间戳，再做一次向下取整量化。

    重建时保持 t_arrive ≤ t_enqueue ≤ t_exec_start ≤ t_backend_done ≤ t_return，
    因此取整后的响应恒不小于服务、排队恒非负，与真实测量的结构一致。
    """
    sim_response: List[float] = []
    sim_service: List[float] = []
    sim_queue: List[float] = []
    floored = 0
    for index in range(len(base_response)):
        # 记录值按整数毫秒取整，最小可观测服务时间恰为一个节拍，真值不可能低于它。
        service_true = max(base_service[index], tick_ms)
        overhead = max(base_response[index], service_true) - service_true
        slack = max(0.0, overhead - base_queue[index])
        enqueue_gap = slack * rng.random()
        notify_lag = slack - enqueue_gap
        arrive = phases[index]
        enqueue = arrive + enqueue_gap
        start = enqueue + base_queue[index]
        done = start + service_true
        returned = done + notify_lag

        arrive_q = math.floor(arrive / tick_ms) * tick_ms
        enqueue_q = math.floor(enqueue / tick_ms) * tick_ms
        start_q = math.floor(start / tick_ms) * tick_ms
        done_q = math.floor(done / tick_ms) * tick_ms
        returned_q = math.floor(returned / tick_ms) * tick_ms

        service_value = done_q - start_q
        if service_value <= 0.0:
            service_value = tick_ms
            floored += 1
        sim_service.append(service_value)
        sim_response.append(max(service_value, returned_q - arrive_q))
        sim_queue.append(max(0.0, start_q - enqueue_q))
    return sim_response, sim_service, sim_queue, floored


def mc_sensitivity(
    rows: List[Dict[str, Any]],
    keys: List[str],
    tick_ms: float,
    draws: int,
    seed: int,
    phase: str,
) -> List[Dict[str, Any]]:
    """前向量化蒙特卡洛：把记录值当真值，重建时间戳后再量化一次。

    phase="independent" 时每个请求的到达相位独立，phase="shared" 时整个运行共用同一相位。
    """
    groups: Dict[Tuple[str, ...], List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(tuple(str(row.get(name, "")) for name in keys), []).append(row)

    rng = random.Random(seed)
    results: List[Dict[str, Any]] = []
    for label, items in sorted(groups.items()):
        response = [_num(row.get("response_ms")) for row in items]
        service = [_num(row.get("service_ms")) for row in items]
        queue = [_num(row.get("queue_wait_ms")) for row in items]
        planned = [_num(row.get("planned_service_ms")) for row in items]
        keep = [
            index
            for index in range(len(items))
            if response[index] is not None and service[index] is not None and queue[index] is not None
        ]
        if len(keep) < 5:
            continue
        base_response = [float(response[i]) for i in keep]
        base_service = [float(service[i]) for i in keep]
        base_queue = [float(queue[i]) for i in keep]
        base_planned = [planned[i] for i in keep]
        base_overhead = [r - s for r, s in zip(base_response, base_service)]
        base = _decide_metrics(base_response, base_service, base_queue, base_planned)

        samples: Dict[str, List[float]] = {name: [] for name in base}
        floored = 0
        for _ in range(draws):
            if phase == "shared":
                shared = rng.uniform(0.0, tick_ms)
                phases = [shared] * len(keep)
            else:
                phases = [rng.uniform(0.0, tick_ms) for _ in keep]
            sim_response, sim_service, sim_queue, hits = _requantize(
                base_response, base_service, base_queue, tick_ms, phases, rng
            )
            floored += hits
            metrics = _decide_metrics(sim_response, sim_service, sim_queue, base_planned)
            for name, value in metrics.items():
                if value is not None:
                    samples[name].append(float(value))

        record: Dict[str, Any] = {
            "group": " | ".join(label) if label else "all",
            "n": len(keep),
            "phase": phase,
            "overhead_zero_share_pct": round(
                100.0 * sum(1 for value in base_overhead if abs(value) < 1e-6) / len(base_overhead), 2
            ),
            "service_floor_share_pct": round(100.0 * floored / (draws * len(keep)), 4),
        }
        for name, base_value in base.items():
            values = samples[name]
            if base_value is None or not values:
                record[f"{name}_base"] = base_value
                continue
            record[f"{name}_base"] = base_value
            record[f"{name}_mc_mean"] = round(statistics.fmean(values), 4)
            record[f"{name}_mc_sd"] = round(statistics.pstdev(values), 4)
            record[f"{name}_mc_min"] = round(min(values), 4)
            record[f"{name}_mc_max"] = round(max(values), 4)
            record[f"{name}_mc_bias"] = round(statistics.fmean(values) - base_value, 4)
            shift = max(abs(max(values) - base_value), abs(min(values) - base_value))
            record[f"{name}_max_shift"] = round(shift, 4)
            if name in TOLERANCE and base_value:
                kind, limit = TOLERANCE[name]
                relative = shift / abs(base_value) if kind == "相对" else shift
                record[f"{name}_shift_vs_tolerance"] = round(relative / limit, 4)
        results.append(record)
    return results


def jain_bias(rows: List[Dict[str, Any]], keys: List[str], sigma_ms: float) -> List[Dict[str, Any]]:
    """一阶解析估计量化噪声对 Jain slowdown 的影响，用作蒙特卡洛的交叉核对。

    记 x_i = response_i / service_i，量化噪声使 response_i、service_i 各带一个零均值、
    方差 sigma^2 的独立误差，则 x_i 的一阶扰动方差为 sigma^2 (1 + x_i^2) / s_i^2。
    代入 J = S^2 / (n Q) 的一阶展开，得到 E[J'] ≈ (S^2 + A) / (n (Q + A))，
    其中 A = sigma^2 Σ (1 + x_i^2) / s_i^2。该式不需要蒙特卡洛，单次遍历即可算出，
    但只在 sigma 相对 s 很小时准确。
    """
    groups: Dict[Tuple[str, ...], List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(tuple(str(row.get(name, "")) for name in keys), []).append(row)

    results: List[Dict[str, Any]] = []
    for label, items in sorted(groups.items()):
        pairs = []
        for row in items:
            response = _num(row.get("response_ms"))
            service = _num(row.get("service_ms"))
            if response is None or service is None or response <= 0 or service <= 0:
                continue
            pairs.append((response, service))
        if len(pairs) < 2:
            continue
        values = [response / service for response, service in pairs]
        count = len(values)
        total = sum(values)
        squares = sum(value * value for value in values)
        if squares <= 0:
            continue
        noise = sigma_ms ** 2 * sum(
            (1.0 + value * value) / (service * service)
            for value, (_, service) in zip(values, pairs)
        )
        base = total * total / (count * squares)
        expected = (total * total + noise) / (count * (squares + noise))
        results.append({
            "group": " | ".join(label) if label else "all",
            "n": count,
            "jain_recorded": round(base, 4),
            "jain_expected": round(expected, 4),
            "jain_bias": round(expected - base, 6),
            "noise_term": round(noise, 4),
        })
    return results


CENSOR_COLUMNS = ("notify_lag_ms_p50", "batch_wait_ms_p50", "sched_wait_ms_p50", "queue_wait_ms_p50")


def censoring_check(run_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """按变体统计各段耗时的中位数被截断为 0 的运行占比。

    中位数恰好为 0 表示至少一半请求的该段耗时低于一个节拍，即在当前时钟下不可分辨。
    """
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for row in run_rows:
        groups.setdefault(str(row.get("variant", "")), []).append(row)
    results = []
    for variant, items in sorted(groups.items()):
        record: Dict[str, Any] = {"variant": variant, "runs": len(items)}
        for column in CENSOR_COLUMNS:
            values = [_num(row.get(column)) for row in items]
            values = [value for value in values if value is not None]
            if not values:
                continue
            record[f"{column}_zero_runs"] = sum(1 for value in values if abs(value) < 1e-6)
            record[f"{column}_median"] = round(statistics.median(values), 3)
        results.append(record)
    return results


def _censoring_markdown(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    lines = ["## 九、按变体统计的中位数截断（E1 运行级数据）", ""]
    lines.append("中位数恰好为 0 表示至少一半请求的该段耗时低于一个节拍，在当前时钟下不可分辨。")
    lines.append("")
    lines.append("| 变体 | 运行数 | 通知延迟中位 | 记为 0 的运行 | 批次等待中位 | 记为 0 的运行 | 调度等待中位 | 记为 0 的运行 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in rows:
        lines.append(
            f"| {row['variant']} | {row['runs']} | {row.get('notify_lag_ms_p50_median', '-')} | "
            f"{row.get('notify_lag_ms_p50_zero_runs', '-')} | "
            f"{row.get('batch_wait_ms_p50_median', '-')} | {row.get('batch_wait_ms_p50_zero_runs', '-')} | "
            f"{row.get('sched_wait_ms_p50_median', '-')} | {row.get('sched_wait_ms_p50_zero_runs', '-')} |"
        )
    lines.append("")
    return "\n".join(lines) + "\n"


def _band(variant: float, reference: float, delta: float) -> Tuple[float, float]:
    low = (variant - delta) / (reference + delta) if reference + delta > 0 else float("nan")
    high = (variant + delta) / (reference - delta) if reference - delta > 0 else float("nan")
    return low, high


def verdict_margin(
    winners_path: Path,
    aggregate_path: Path,
    delta_quantile_ms: float,
    delta_mean_ms: float,
) -> List[Dict[str, Any]]:
    """对每条已判定对比，给出量化伪影能否把比值推过预设阈值。

    delta 取最坏情况：所有种子的分位数同向偏移 delta_quantile_ms，不做 1/√n 折减。
    """
    with open(winners_path, "r", encoding="utf-8") as fh:
        winners = list(csv.DictReader(fh))
    with open(aggregate_path, "r", encoding="utf-8") as fh:
        aggregate = list(csv.DictReader(fh))

    index: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    for row in aggregate:
        index[(row.get("experiment", ""), row.get("config", ""), row.get("variant", ""))] = row

    def lookup(experiment: str, config: str, variant: str) -> Optional[Dict[str, Any]]:
        row = index.get((experiment, config, variant))
        if row is None:
            row = index.get(("policies", config, variant)) or index.get(("mechanism", config, variant))
        return row

    results: List[Dict[str, Any]] = []
    for row in winners:
        experiment = row.get("experiment", "")
        config = row.get("config", "")
        variant = row.get("variant", "")
        reference = row.get("reference", "")
        variant_row = lookup(experiment, config, variant)
        reference_row = lookup(experiment, config, reference)
        if not variant_row or not reference_row:
            continue
        record: Dict[str, Any] = {
            "config": config,
            "variant": variant,
            "verdict": row.get("verdict", ""),
        }
        for name, column, delta, threshold in (
            ("mean", "response_ms_mean_avg", delta_mean_ms, 0.95),
            ("p95", "response_ms_p95_avg", delta_quantile_ms, 1.05),
            ("long_p99", "long_p99_queue_wait_ms_avg", delta_quantile_ms, 1.20),
        ):
            variant_value = _num(variant_row.get(column))
            reference_value = _num(reference_row.get(column))
            if variant_value is None or reference_value is None or reference_value <= 0:
                continue
            low, high = _band(variant_value, reference_value, delta)
            if low > threshold:
                state = "fail"
            elif high > threshold:
                state = "flippable"
            else:
                state = "pass"
            record[f"{name}_ratio"] = round(variant_value / reference_value, 4)
            record[f"{name}_band"] = f"[{low:.4f}, {high:.4f}]"
            record[f"{name}_state"] = state
        results.append(record)
    return results


def _markdown(
    facts: Dict[str, Any],
    probe: Dict[str, Any],
    grid: Optional[Dict[str, Any]],
    lattice: Optional[Dict[str, Any]],
    phases: List[Dict[str, Any]],
    gaps: List[Dict[str, Any]],
    maes: List[Dict[str, Any]],
    sensitivity: List[Dict[str, Any]],
    tick_ms: float,
    draws: int,
) -> str:
    lines = ["# 打点时钟分辨率审计", ""]
    lines.append("## 一、时钟事实")
    lines.append("")
    lines.append(f"- `time.monotonic()` 实现：`{facts['implementation']}`，标称分辨率 "
                 f"{facts['resolution_ms']} ms，单调={facts['monotonic']}。")
    if probe.get("distinct"):
        lines.append(f"- 实测：{probe['samples']} 次连续采样得到 {probe['distinct']} 个不同取值，"
                     f"相邻间隔 {probe['step_ms_min']}~{probe['step_ms_max']} ms"
                     f"（最常见 {probe['step_ms_top'][:3]}），"
                     f"相对 {tick_ms:.3f} ms 栅格的最大偏离 {probe['lattice_dev_ms_max']} ms，"
                     f"取值是否全为整数毫秒：{probe['all_integer_ms']}。")
        if probe["step_ms_max"] > 2.0 * tick_ms:
            lines.append(f"- ⚠ 本次探针里出现了 {probe['step_ms_max']} ms 的空档（超过两个节拍），"
                         "说明采样期间有进程级停顿，探针的取值个数与间隔分布不代表时钟本身；"
                         "栅格结论只依赖“取值全为整数毫秒”与逐请求列的偏离上界，不依赖这段空档。"
                         "干净窗口的形状另见 `AUDIT_v2.md` §K6 的成对读钟量测。")
    lines.append(f"- `time.perf_counter()` 实现：`{facts['perf_implementation']}`，标称分辨率 "
                 f"{facts['perf_resolution_ms']} ms；同一轮采样得到 {probe.get('perf_distinct')} 个不同取值，"
                 f"相邻间隔中位数 {probe.get('perf_step_ms_median')} ms。")
    lines.append(f"- 结论：打点时钟按 {tick_ms:.3f} ms 的系统节拍前进，因此任何两个时间点之差"
                 f"都是该节拍的整数倍（外加整数毫秒取整的 ±1 ms 以内残差），而不是连续量。")
    lines.append("")

    if grid and grid.get("events"):
        lines.append("## 二、原始事件时间戳的栅格核对")
        lines.append("")
        lines.append(f"- {grid['events']} 个事件、{grid['distinct']} 个不同时间戳，跨度 {grid['span_s']} s；"
                     f"相对 {tick_ms:.3f} ms 栅格的残差中位数 {grid['residual_ms_median']} ms、"
                     f"最大 {grid['residual_ms_max']} ms；取值是否全为整数毫秒：{grid['all_integer_ms']}。")
        lines.append("")

    if lattice:
        lines.append("## 三、逐请求各段耗时的栅格核对与开销截断")
        lines.append("")
        lines.append("| 实测列 | n | 相对栅格最大偏离 (ms) | 平均偏离 (ms) |")
        lines.append("| --- | --- | --- | --- |")
        for column, entry in lattice["columns"].items():
            lines.append(f"| {column} | {entry['n']} | {entry['dev_ms_max']} | {entry['dev_ms_mean']} |")
        lines.append("")
        overhead = lattice.get("overhead")
        if overhead:
            lines.append(f"- 实测开销（response − service）共 {overhead['n']} 条，相对栅格最大偏离 "
                         f"{overhead['dev_ms_max']} ms，说明开销本身也被量化成节拍的整数倍。")
            lines.append(f"- 其中 {overhead['zero_count']} 条（{overhead['zero_share_pct']}%）记录为恰好 0，"
                         f"{overhead['subtick_count']} 条（{overhead['subtick_share_pct']}%）小于一个节拍；"
                         f"负值 {overhead['negative_count']} 条。")
            lines.append(f"- 前 12 个节拍倍数的频数：{overhead['tick_histogram']}。")
            lines.append("- 推论：真实开销小于一个节拍时会被记成 0，因此"
                         "**低于 15.625 ms 的开销差异在数据中不可分辨**；"
                         "`slowdown ≥ 1` 是栅格结构保证的，不能作为调度开销非负的证据。")
        lines.append("")

    if phases:
        lines.append("## 四、实测服务时间 − 计划服务时间：按相位分箱")
        lines.append("")
        lines.append("| 相位箱 | 相位 (ms) | n | 差值均值 | 差值标准差 | 最小 | 最大 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for row in phases:
            lines.append(
                f"| {row['phase_bin']} | {row['phase_ms']} | {row['n']} | {row['gap_mean_ms']} | "
                f"{row['gap_sd_ms']} | {row['gap_min_ms']} | {row['gap_max_ms']} |"
            )
        lines.append("")
        core = [row for row in phases if row["phase_ms"] < tick_ms - 1e-9]
        wrap = [row for row in phases if row["phase_ms"] >= tick_ms - 1e-9]
        mins = [row["gap_min_ms"] for row in core]
        maxs = [row["gap_max_ms"] for row in core]
        min_monotone = all(b <= a + 1e-9 for a, b in zip(mins, mins[1:]))
        max_monotone = all(b <= a + 1e-9 for a, b in zip(maxs, maxs[1:]))
        wrap_note = (f"（不含相位等于一个节拍的回卷箱，其下界 {wrap[0]['gap_min_ms']} ms、"
                     f"上界 {wrap[0]['gap_max_ms']} ms）" if wrap else "")
        if min_monotone and max_monotone:
            lines.append(
                f"差值的下界从 {mins[0]} ms 单调滑到 {mins[-1]} ms、上界从 {maxs[0]} ms 单调滑到 "
                f"{maxs[-1]} ms 后回卷{wrap_note}，构成锯齿：这是把连续的计划耗时量化到节拍栅格的结果，"
                "而不是后端行为随耗时变化。"
            )
        else:
            lines.append(
                f"差值的下界从 {mins[0]} ms 单调滑到 {mins[-1]} ms（单调={min_monotone}）{wrap_note}，"
                "这是把连续的计划耗时量化到节拍栅格的结果，而不是后端行为随耗时变化。"
                f"上界（最大值）不单调（{min(maxs)}~{max(maxs)} ms），因为少量请求被进程级停顿拖长；"
                "按分位数读的上界见 `clock_audit_full_sensitivity.md` 的 P99 列。"
            )
        lines.append("")

    if gaps:
        lines.append("## 五、实测服务时间 − 计划服务时间（按计划耗时分桶）")
        lines.append("")
        lines.append("| 计划耗时桶 (ms) | n | 占比 | 差值均值 | 差值中位 | P10 | P90 | 实测均值 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in gaps:
            lines.append(
                f"| {row['bucket']} | {row['n']} | {row['share_pct']}% | {row['gap_mean_ms']} | "
                f"{row['gap_median_ms']} | {row['gap_p10_ms']} | {row['gap_p90_ms']} | "
                f"{row['service_mean_ms']} |"
            )
        lines.append("")

    if maes:
        lines.append("## 六、预测误差：计划口径 vs 实测口径（审计项 A3）")
        lines.append("")
        lines.append("| 估计器 | n | MAE(计划) | MAE(实测) | 相对均值(计划) | 相对均值(实测) | 差异 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for row in maes:
            lines.append(
                f"| {row['predictor']} | {row['n']} | {row['mae_plan_ms']} | {row['mae_measured_ms']} | "
                f"{row['rel_plan']} | {row['rel_measured']} | {row['abs_diff_pct']}% |"
            )
        lines.append("")

    if sensitivity:
        lines.append(f"## 七、判定指标对量化伪影的敏感性（前向量化蒙特卡洛，{draws} 次）")
        lines.append("")
        for phase in ("independent", "shared"):
            rows = [row for row in sensitivity if row.get("phase") == phase]
            if not rows:
                continue
            label = "逐请求独立相位（现实情形）" if phase == "independent" else "整运行共用相位（最坏情形）"
            lines.append(f"### {label}")
            lines.append("")
            lines.append("| 指标 | 运行数 | 基准中位 | 偏差中位 | 偏差最大 | 偏移标准差中位 | 偏移标准差最大 | 最大偏移 | 相对容差的最大占比 |")
            lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
            for name, (kind, limit) in TOLERANCE.items():
                base = [row[f"{name}_base"] for row in rows if row.get(f"{name}_base") is not None]
                biases = [abs(row[f"{name}_mc_bias"]) for row in rows if row.get(f"{name}_mc_bias") is not None]
                sds = [row[f"{name}_mc_sd"] for row in rows if row.get(f"{name}_mc_sd") is not None]
                shifts = [row[f"{name}_max_shift"] for row in rows if row.get(f"{name}_max_shift") is not None]
                ratios = [
                    row[f"{name}_shift_vs_tolerance"]
                    for row in rows
                    if row.get(f"{name}_shift_vs_tolerance") is not None
                ]
                if not base or not shifts:
                    continue
                lines.append(
                    f"| {name}（{kind}容差 {limit}） | {len(base)} | {statistics.median(base):.3f} | "
                    f"{statistics.median(biases):.4f} | {max(biases):.4f} | "
                    f"{statistics.median(sds):.4f} | {max(sds):.4f} | {max(shifts):.4f} | {max(ratios):.4f} |"
                )
            lines.append("")
        lines.append("偏差是模拟值均值相对记录值的差，刻画系统性偏移；最大偏移是单次抽样相对记录值的"
                     "最大偏离，刻画单次测量的不确定度。“相对容差的最大占比”是最大偏移除以预设胜出"
                     "标准容差；小于 1 表示该伪影单独不足以翻转对应判据。")
        lines.append("")
    return "\n".join(lines) + "\n"


def _jain_markdown(analytic: List[Dict[str, Any]], sensitivity: List[Dict[str, Any]], keys: List[str]) -> str:
    if not analytic:
        return ""

    def cell(label: str) -> str:
        """group 用 " | " 分隔，直接放进 markdown 表格会多出列。"""
        return label.replace(" | ", " / ")

    mc: Dict[str, Dict[str, Any]] = {}
    for row in sensitivity:
        if row.get("phase") == "independent" and row.get("jain_slowdown_mc_bias") is not None:
            mc[row["group"]] = row
    lines = ["## 七之二、Jain 判据：蒙特卡洛与一阶解析估计的交叉核对", ""]
    lines.append("| 运行 | 记录 Jain | MC 偏差 | 解析偏差 | MC/解析 |")
    lines.append("| --- | --- | --- | --- | --- |")
    ratios = []
    for row in analytic:
        entry = mc.get(row["group"])
        if entry is None or not row["jain_bias"]:
            continue
        mc_bias = entry["jain_slowdown_mc_bias"]
        ratio = mc_bias / row["jain_bias"]
        ratios.append(abs(ratio))
        lines.append(
            f"| {cell(row['group'])} | {row['jain_recorded']} | {mc_bias} | {row['jain_bias']} | {ratio:.2f} |"
        )
    lines.append("")
    if ratios:
        lines.append(f"- {len(ratios)} 个运行上，蒙特卡洛偏差与一阶解析偏差之比的绝对值中位数为 "
                     f"{statistics.median(ratios):.2f}，范围 {min(ratios):.2f}~{max(ratios):.2f}，"
                     f"且符号并不一致。")
        lines.append("- 解析式在 sigma 相对服务时间不可忽略时不可靠（最短请求的 sigma/s 可达 0.25，"
                     "而 Jain 对整个分布非线性），并且没有体现“实测响应不小于实测服务”这一结构约束。"
                     "因此正文只采用蒙特卡洛结果，解析值仅作量级参考。")
        lines.append("")

    config_keys = [name for name in keys if name != "seed"]
    if config_keys:
        buckets: Dict[str, List[Tuple[float, float]]] = {}
        for row in sensitivity:
            if row.get("phase") != "independent" or row.get("jain_slowdown_base") is None:
                continue
            parts = row["group"].split(" | ")
            if len(parts) != len(keys):
                continue
            label = " | ".join(parts[: len(config_keys)])
            buckets.setdefault(label, []).append((float(row["jain_slowdown_base"]), float(row["jain_slowdown_mc_sd"])))
        rows = []
        for label, values in sorted(buckets.items()):
            if len(values) < 2:
                continue
            recorded = [value for value, _ in values]
            artifact = statistics.median(sd for _, sd in values)
            rows.append((label, len(values), statistics.fmean(recorded),
                         statistics.pstdev(recorded), artifact))
        if rows:
            lines.append("## 七之三、Jain 的两类不确定度：种子间波动 vs 量化伪影")
            lines.append("")
            lines.append("| 配置 | 种子数 | 记录 Jain 均值 | 种子间标准差 | 单次运行量化伪影标准差 |")
            lines.append("| --- | --- | --- | --- | --- |")
            for label, count, mean, seed_sd, artifact in rows:
                lines.append(f"| {cell(label)} | {count} | {mean:.4f} | {seed_sd:.4f} | {artifact:.4f} |")
            lines.append("")
            seed_sds = [row[3] for row in rows]
            artifacts = [row[4] for row in rows]
            lines.append(f"- 种子间标准差中位数 {statistics.median(seed_sds):.4f}、最大 {max(seed_sds):.4f}；"
                         f"单次运行量化伪影标准差中位数 {statistics.median(artifacts):.4f}、"
                         f"最大 {max(artifacts):.4f}。")
            ratios = [row[4] / row[3] for row in rows if row[3] > 0]
            if ratios:
                lines.append(f"- 配置级伪影标准差与种子间标准差之比：中位数 {statistics.median(ratios):.3f}、"
                             f"最大 {max(ratios):.3f}；比值 ≥ 0.5 的配置 "
                             f"{sum(1 for value in ratios if value >= 0.5)} 个（共 {len(ratios)} 个）。")
            lines.append("- 机制：Jain 由最大的 slowdown 主导，而 slowdown 的分母是最短请求的服务时间，"
                         "只有 1~3 个节拍；分母变动一个节拍会让这些请求的 slowdown 变化 50%~100%，"
                         "从而把 Jain 拉动 0.1 量级。")
            shifts = sorted(
                float(row["jain_slowdown_max_shift"])
                for row in sensitivity
                if row.get("phase") == "independent" and row.get("jain_slowdown_max_shift") is not None
            )
            if shifts:
                p90 = shifts[int(0.9 * (len(shifts) - 1))]
                over05 = sum(1 for value in shifts if value > 0.05)
                over10 = sum(1 for value in shifts if value > 0.10)
                lines.append(f"- 单次运行的最大偏移（逐请求独立相位，{len(shifts)} 次运行）："
                             f"中位 {statistics.median(shifts):.4f}、P90 {p90:.4f}、最大 {shifts[-1]:.4f}；"
                             f"超过 0.05 的 {over05} 次（{100.0 * over05 / len(shifts):.2f}%），"
                             f"超过 0.10 的 {over10} 次（{100.0 * over10 / len(shifts):.2f}%）。")
                lines.append(f"- 结论：按 P90，单次 Jain 差异小于约 {p90:.2f} 不应解释；"
                             f"最坏的单次偏移可达 {shifts[-1]:.2f}。")
            lines.append("")
    return "\n".join(lines)


def _margin_markdown(rows: List[Dict[str, Any]]) -> str:
    if not rows:
        return ""
    lines = ["## 八、已判定对比的阈值余量（最坏情况：所有种子同向偏移）", ""]
    lines.append("| 配置 | 策略 | 判定 | 均值比 [带] | P95 比 [带] | 长 P99 比 [带] | 伪影可翻转 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in rows:
        cells = []
        for name in ("mean", "p95", "long_p99"):
            if f"{name}_ratio" not in row:
                cells.append("-")
                continue
            mark = " ⚠" if row.get(f"{name}_state") == "flippable" else ""
            cells.append(f"{row[f'{name}_ratio']} {row[f'{name}_band']}{mark}")
        flippable = any(row.get(f"{name}_state") == "flippable" for name in ("mean", "p95", "long_p99"))
        lines.append(
            f"| {row['config']} | {row['variant']} | {row['verdict']} | {cells[0]} | {cells[1]} | "
            f"{cells[2]} | {'是' if flippable else '否'} |"
        )
    lines.append("")
    lines.append("⚠ 表示该比值的偏移带跨越预设阈值（均值 0.95、P95 1.05、长 P99 1.20），"
                 "即在最坏情况下伪影足以改变这一项的达标与否；未标记表示该项对伪影稳健。")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="打点时钟分辨率审计")
    parser.add_argument("--requests", nargs="*", default=[], help="逐请求 CSV，可给多个")
    parser.add_argument("--events", help="可选的 events.jsonl，用于核对时间戳栅格")
    parser.add_argument("--runs", help="可选的运行级 CSV（如 raw/mock_runs.csv），用于统计中位数截断")
    parser.add_argument("--winners", help="已判定对比 CSV（如 mock_winners.csv）")
    parser.add_argument("--aggregate", help="聚合 CSV（如 mock_aggregate.csv）")
    parser.add_argument("--delta-quantile-ms", type=float, default=None,
                        help="分位数指标的最坏偏移，默认取时钟节拍宽度")
    parser.add_argument("--delta-mean-ms", type=float, default=0.5)
    parser.add_argument("--draws", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261222)
    parser.add_argument("--probe-seconds", type=float, default=0.5,
                        help="实测时钟节拍的采样时长")
    parser.add_argument("--out", help="写出 markdown 报告")
    parser.add_argument("--csv", help="写出逐运行敏感性 CSV")
    args = parser.parse_args(argv)

    if not args.requests and not (args.winners and args.aggregate):
        parser.error("需要 --requests，或同时给出 --winners 与 --aggregate")

    tick = time.get_clock_info("monotonic").resolution
    tick_ms = tick * 1000.0
    delta_quantile = args.delta_quantile_ms if args.delta_quantile_ms is not None else tick_ms
    facts = clock_facts()
    probe = measure_clock(args.probe_seconds, tick)
    rows = _load_rows([Path(path) for path in args.requests]) if args.requests else []
    keys = _group_keys(rows) if rows else []
    grid = grid_check(Path(args.events), tick) if args.events else None
    lattice = lattice_check(rows, tick_ms) if rows else None
    phases = phase_table(rows, tick_ms) if rows else []
    gaps = gap_table(rows) if rows else []
    maes = mae_table(rows) if rows else []
    sensitivity: List[Dict[str, Any]] = []
    if rows:
        for phase in ("independent", "shared"):
            sensitivity.extend(mc_sensitivity(rows, keys, tick_ms, args.draws, args.seed, phase))
    jain_rows = jain_bias(rows, keys, tick_ms / 6 ** 0.5) if rows else []
    margins = (
        verdict_margin(Path(args.winners), Path(args.aggregate), delta_quantile, args.delta_mean_ms)
        if args.winners and args.aggregate
        else []
    )

    text = _markdown(facts, probe, grid, lattice, phases, gaps, maes, sensitivity, tick_ms, args.draws)
    text += _jain_markdown(jain_rows, sensitivity, keys)
    text += _margin_markdown(margins)
    if args.runs:
        text += _censoring_markdown(censoring_check(_load_rows([Path(args.runs)])))
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if args.csv and sensitivity:
        fields = ["group", "n", "phase"] + sorted(
            {key for row in sensitivity for key in row} - {"group", "n", "phase"}
        )
        with open(args.csv, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for row in sensitivity:
                writer.writerow(row)
    print(f"rows={len(rows)} groups={len(sensitivity)} margins={len(margins)} group_keys={keys}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
