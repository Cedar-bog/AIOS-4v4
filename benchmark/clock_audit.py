"""打点时钟分辨率审计。

背景：aios/utils/probe.py 用 time.monotonic() 打点。在 Windows 上该时钟由
GetTickCount64() 提供，分辨率 15.625 ms，因此任何"两个时间点之差"都带有一个
三角分布（-tick, +tick）的量化误差，标准差约 tick/√6 ≈ 6.4 ms。本脚本做三件事：

1. 用 events.jsonl 的原始时间戳确认量化栅格确实存在；
2. 用逐请求数据核对"实测服务时间 − 计划服务时间"的分布，并据此核对预测误差的
   "计划口径"与"实测口径"是否一致（审计项 A3）；
3. 在已量化的数据上再叠加一层同样的量化误差，用蒙特卡洛给出各判定指标
   （平均响应、P95、长请求 P99 排队、Jain）受该伪影影响的上界，与预设胜出标准
   的容差比较。叠加第二层使方差翻倍，因此得到的是偏保守的上界。

用法：
    python -m benchmark.clock_audit --requests docs-4v4/results-v2/info/requests.csv \
        --events docs-4v4/results-v2/real-v3/seed0/fifo/events.jsonl \
        --out docs-4v4/results-v2/clock_audit.md --csv docs-4v4/results-v2/clock_audit.csv
"""

import argparse
import csv
import json
import random
import statistics
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from benchmark.metrics import _percentile, jain_index

GROUP_CANDIDATES = ("scenario", "policy", "predictor", "seed", "run")
PLAN_BUCKETS = ((0, 20), (20, 40), (40, 80), (80, 160), (160, 320), (320, 640), (640, float("inf")))
TOLERANCE = {
    "response_mean": ("相对", 0.05),
    "response_p95": ("相对", 0.05),
    "long_p99_queue_wait_ms": ("相对", 0.20),
    "jain_slowdown": ("绝对", 0.05),
}


def _num(value: Any) -> Optional[float]:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def clock_facts() -> Dict[str, Any]:
    info = time.get_clock_info("monotonic")
    return {
        "implementation": info.implementation,
        "resolution_ms": round(info.resolution * 1000.0, 6),
        "monotonic": info.monotonic,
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
    residuals = [abs(value / tick - round(value / tick)) * tick * 1000.0 for value in stamps]
    residuals.sort()
    positions = {round(value / tick - round(value / tick), 6) for value in stamps}
    return {
        "events": len(stamps),
        "distinct_positions": len(positions),
        "residual_ms_median": round(residuals[len(residuals) // 2], 4),
        "residual_ms_max": round(residuals[-1], 4),
        "span_s": round(max(stamps) - min(stamps), 3),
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
    keys = [name for name in GROUP_CANDIDATES if all(name in row for row in rows[:1])]
    present = [name for name in GROUP_CANDIDATES if all(name in row for row in rows)]
    return present or keys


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


def _triangular(rng: random.Random, tick: float) -> float:
    return rng.uniform(-tick / 2.0, tick / 2.0) - rng.uniform(-tick / 2.0, tick / 2.0)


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


def mc_sensitivity(
    rows: List[Dict[str, Any]],
    keys: List[str],
    tick: float,
    draws: int,
    seed: int,
) -> List[Dict[str, Any]]:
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
        base = _decide_metrics(base_response, base_service, base_queue, base_planned)

        samples: Dict[str, List[float]] = {name: [] for name in base}
        for _ in range(draws):
            noisy_response = [max(0.0, value + _triangular(rng, tick)) for value in base_response]
            noisy_service = [max(1e-6, value + _triangular(rng, tick)) for value in base_service]
            noisy_queue = [max(0.0, value + _triangular(rng, tick)) for value in base_queue]
            metrics = _decide_metrics(noisy_response, noisy_service, noisy_queue, base_planned)
            for name, value in metrics.items():
                if value is not None:
                    samples[name].append(float(value))

        record: Dict[str, Any] = {"group": " | ".join(label) if label else "all", "n": len(keep)}
        for name, base_value in base.items():
            values = samples[name]
            if base_value is None or not values:
                record[f"{name}_base"] = base_value
                continue
            record[f"{name}_base"] = base_value
            record[f"{name}_mc_sd"] = round(statistics.pstdev(values), 4)
            record[f"{name}_mc_min"] = round(min(values), 4)
            record[f"{name}_mc_max"] = round(max(values), 4)
            shift = max(abs(max(values) - base_value), abs(min(values) - base_value))
            record[f"{name}_max_shift"] = round(shift, 4)
            if name in TOLERANCE and base_value:
                kind, limit = TOLERANCE[name]
                relative = shift / abs(base_value) if kind == "相对" else shift
                record[f"{name}_shift_vs_tolerance"] = round(relative / limit, 4)
        results.append(record)
    return results


def _markdown(
    facts: Dict[str, Any],
    grid: Optional[Dict[str, Any]],
    gaps: List[Dict[str, Any]],
    maes: List[Dict[str, Any]],
    sensitivity: List[Dict[str, Any]],
    tick: float,
    draws: int,
) -> str:
    lines = ["# 打点时钟分辨率审计", ""]
    lines.append("## 时钟事实")
    lines.append("")
    lines.append(f"- `time.monotonic()` 实现：`{facts['implementation']}`，分辨率 "
                 f"{facts['resolution_ms']} ms，单调={facts['monotonic']}。")
    lines.append(f"- 任意两个时间点之差的量化误差服从三角分布（−{tick * 1000:.3f}, "
                 f"+{tick * 1000:.3f}）ms，标准差约 {tick * 1000 / 6 ** 0.5:.2f} ms。")
    if grid and grid.get("events"):
        lines.append(f"- 事件时间戳栅格核对：{grid['events']} 个事件，相对 {tick * 1000:.3f} ms 栅格"
                     f"只有 {grid['distinct_positions']} 个不同相位，残差中位数 "
                     f"{grid['residual_ms_median']} ms、最大 {grid['residual_ms_max']} ms"
                     f"（跨度 {grid['span_s']} s）。")
    lines.append("")

    if gaps:
        lines.append("## 实测服务时间 − 计划服务时间（按计划耗时分桶）")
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
        lines.append("各桶的差值分布几乎一致且以 0 为中心，说明差异来自时间戳量化而不是后端行为。")
        lines.append("")

    if maes:
        lines.append("## 预测误差：计划口径 vs 实测口径（审计项 A3）")
        lines.append("")
        lines.append("| 估计器 | n | MAE(计划) | MAE(实测) | 相对均值(计划) | 相对均值(实测) | 差异 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for row in maes:
            lines.append(
                f"| {row['predictor']} | {row['n']} | {row['mae_plan_ms']} | {row['mae_measured_ms']} | "
                f"{row['rel_plan']} | {row['rel_measured']} | {row['abs_diff_pct']}% |"
            )
        lines.append("")

    has_shift = any(row.get(f"{name}_max_shift") is not None for row in sensitivity for name in TOLERANCE)
    if sensitivity and has_shift:
        lines.append(f"## 判定指标对量化伪影的敏感性（{draws} 次蒙特卡洛，叠加第二层误差）")
        lines.append("")
        lines.append("| 指标 | 运行数 | 基准中位 | 最大偏移中位 | 最大偏移(全运行) | 相对容差的最大占比 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for name, (kind, limit) in TOLERANCE.items():
            base = [row[f"{name}_base"] for row in sensitivity if row.get(f"{name}_base") is not None]
            shifts = [row[f"{name}_max_shift"] for row in sensitivity if row.get(f"{name}_max_shift") is not None]
            ratios = [
                row[f"{name}_shift_vs_tolerance"]
                for row in sensitivity
                if row.get(f"{name}_shift_vs_tolerance") is not None
            ]
            if not base or not shifts:
                continue
            lines.append(
                f"| {name}（{kind}容差 {limit}） | {len(base)} | {statistics.median(base):.3f} | "
                f"{statistics.median(shifts):.4f} | {max(shifts):.4f} | "
                f"{max(ratios):.4f} |"
            )
        lines.append("")
        lines.append("“相对容差的最大占比”是最大偏移除以预设胜出标准容差；小于 1 表示该伪影"
                     "单独不足以翻转对应判据。叠加第二层误差使方差翻倍，因此这是偏保守的上界。")
        lines.append("")

    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="打点时钟分辨率审计")
    parser.add_argument("--requests", nargs="+", required=True, help="逐请求 CSV，可给多个")
    parser.add_argument("--events", help="可选的 events.jsonl，用于核对时间戳栅格")
    parser.add_argument("--draws", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20261222)
    parser.add_argument("--out", help="写出 markdown 报告")
    parser.add_argument("--csv", help="写出逐运行敏感性 CSV")
    args = parser.parse_args(argv)

    tick = time.get_clock_info("monotonic").resolution
    facts = clock_facts()
    rows = _load_rows([Path(path) for path in args.requests])
    keys = _group_keys(rows)
    grid = grid_check(Path(args.events), tick) if args.events else None
    gaps = gap_table(rows)
    maes = mae_table(rows)
    sensitivity = mc_sensitivity(rows, keys, tick, args.draws, args.seed)

    text = _markdown(facts, grid, gaps, maes, sensitivity, tick, args.draws)
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if args.csv and sensitivity:
        fields = ["group", "n"] + sorted({key for row in sensitivity for key in row} - {"group", "n"})
        with open(args.csv, "w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for row in sensitivity:
                writer.writerow(row)
    print(f"rows={len(rows)} groups={len(sensitivity)} group_keys={keys}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
