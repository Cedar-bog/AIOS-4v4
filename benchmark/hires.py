"""E8 高分辨率双时钟开销量测（预注册见 docs-4v4/results-v2/PREREG_v2.md §E8）。

`probe.emit()` 在调用 sink 之前就已经写好 `record["ts"] = time.monotonic()`，所以只要把
`JsonlSink` 包一层 `HighResSink`，在 `__call__` 里先写 `record["ts_hr"] = time.perf_counter()`
再委托给内层 sink，就能给每一条事件补上高分辨率时间戳，而不改动 `aios/utils/probe.py`。
开关由环境变量 `BENCH_HIRES=1` 控制，默认关闭，已归档结果与在跑的真实 API 运行逐位不变。

Windows 上 `time.monotonic()` 是 `GetTickCount64()`（15.625 ms 节拍、整数毫秒），
`time.perf_counter()` 是 QueryPerformanceCounter（1e-07 s），两者**纪元不同**。
`ts_hr` 比 `ts` 晚一个固定的小量 δ（monotonic 调用 + 字典构造 + perf_counter 调用），
段的两端都带同样的 δ，所以段差值无偏；`ts_hr − ts` 的最小值是纪元差 E + δ，
它的**宽度**才反映节拍格点与仪器抖动。

单次运行：`python -m benchmark.hires --variant bounded_fifo --seed 0 --out DIR`
全矩阵：`python -m benchmark.experiments_hires`
"""

import argparse
import csv
import json
import math
import os
import shutil
import time
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .metrics import jain_index

CONFIG_DIR = Path("benchmark/configs")
SCENARIO = "v2_continuous_steady"
CALIBRATION_SEED_OFFSET = 1000
TICK_MS = 15.625
# 一个节拍 + GetTickCount64 整数毫秒取整 1 ms
LATTICE_WIDTH_MS = TICK_MS + 1.0

VARIANTS: Dict[str, Dict[str, str]] = {
    "original": {"scheduler_kind": "original", "selection_policy": "fifo", "predictor_mode": "sliding"},
    "notify": {"scheduler_kind": "notify", "selection_policy": "fifo", "predictor_mode": "sliding"},
    "batched": {"scheduler_kind": "batched", "selection_policy": "fifo", "predictor_mode": "sliding"},
    "bounded_fifo": {"scheduler_kind": "bounded", "selection_policy": "fifo", "predictor_mode": "sliding"},
    "bounded_hrrn_calibrated": {
        "scheduler_kind": "bounded", "selection_policy": "hrrn", "predictor_mode": "calibrated",
    },
}

# (段名, 终点事件, 起点事件)
SEGMENTS: List[Tuple[str, str, str]] = [
    ("enqueue_gap", "enqueue", "arrive"),
    ("batch_wait", "batch", "enqueue"),
    ("sched_wait", "exec_start", "batch"),
    ("queue_wait", "exec_start", "enqueue"),
    ("service", "backend_done", "exec_start"),
    ("notify_lag", "notify", "backend_done"),
    ("wakeup_gap", "return", "notify"),
    ("response", "return", "arrive"),
    ("predict_cost", "predict", "admit"),
]
CORE_EVENTS = ("arrive", "enqueue", "batch", "exec_start", "backend_done", "notify", "return")


class HighResSink:
    """给每条事件补一个 `ts_hr`（QueryPerformanceCounter）后委托给内层 sink。"""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def __call__(self, record: Dict[str, Any]) -> None:
        record["ts_hr"] = time.perf_counter()
        self._inner(record)

    @property
    def count(self) -> int:
        return self._inner.count

    def close(self) -> None:
        self._inner.close()


def quiet_control(draws: int = 2000) -> Dict[str, float]:
    """机器安静度对照：连续两次 perf_counter() 的间隔分布（微秒）。"""
    gaps: List[float] = []
    for _ in range(draws):
        first = time.perf_counter()
        second = time.perf_counter()
        gaps.append((second - first) * 1e6)
    gaps.sort()
    return {
        "draws": draws,
        "median_us": round(gaps[len(gaps) // 2], 3),
        "p99_us": round(gaps[min(len(gaps) - 1, math.ceil(0.99 * len(gaps)) - 1)], 3),
        "max_us": round(gaps[-1], 3),
    }


def paired_clock_width(
    duration_s: float = 2.0, bin_ms: float = 0.005, span_ms: float = 20.0
) -> Dict[str, Any]:
    """单线程紧循环成对读两个时钟，返回 (perf_counter − monotonic) 的宽度与分位数（毫秒）。

    单线程下没有抢占，宽度应当恰好等于"一个节拍 + 整数毫秒取整"；超出的部分就是
    两次读钟之间被抢占的量，多线程运行里会更大。
    """
    bins = int(span_ms / bin_ms)
    hist = [0] * bins
    total = 0
    low = float("inf")
    high = float("-inf")
    deadline = time.perf_counter() + duration_s
    while True:
        first = time.monotonic()
        second = time.perf_counter()
        value = (second - first) * 1000.0
        total += 1
        if value < low:
            low = value
        if value > high:
            high = value
        index = int(value / bin_ms)
        if 0 <= index < bins:
            hist[index] += 1
        if second > deadline:
            break

    def quantile(q: float) -> Optional[float]:
        target = q * total
        seen = 0
        for position, count in enumerate(hist):
            seen += count
            if seen >= target:
                return round(position * bin_ms, 4)
        return None

    return {
        "draws": total,
        "min_ms": round(low, 4),
        "max_ms": round(high, 4),
        "width_ms": round(high - low, 4),
        "p50_ms": quantile(0.5),
        "p95_ms": quantile(0.95),
        "p99_ms": quantile(0.99),
        "bound_ms": round(LATTICE_WIDTH_MS + 0.05, 4),
        "pass": bool((high - low) <= LATTICE_WIDTH_MS + 0.05),
    }


def _dist(values: Sequence[float]) -> Dict[str, Any]:
    clean = sorted(float(value) for value in values)
    if not clean:
        return {"n": 0}
    index = lambda q: clean[max(0, min(len(clean) - 1, math.ceil(q * len(clean)) - 1))]
    return {
        "n": len(clean),
        "mean": round(fmean(clean), 4),
        "sd": round(pstdev(clean), 4) if len(clean) > 1 else 0.0,
        "min": round(clean[0], 4),
        "p50": round(index(0.5), 4),
        "p90": round(index(0.9), 4),
        "p95": round(index(0.95), 4),
        "p99": round(index(0.99), 4),
        "max": round(clean[-1], 4),
        "zero_count": sum(1 for value in clean if value == 0.0),
        "positive_ratio": round(sum(1 for value in clean if value > 0) / len(clean), 4),
    }


def _load_records(path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if "ts_hr" not in record:
                raise ValueError(f"事件缺少 ts_hr（BENCH_HIRES 未开启？）: {path}")
            records.append(record)
    return records


def analyze_run(run_dir: Path, variant: str, seed: int, quiet: Dict[str, float]) -> Dict[str, Any]:
    """按双时钟算出逐请求各段，写出 hires_segments.csv 与 hires_run.json。"""
    all_records = _load_records(run_dir / "events.jsonl")

    # 仪器偏置 g = ts_hr - ts = E + δ + 节拍相位；先取全局最小值，再看铺展宽度。
    gaps = sorted((float(r["ts_hr"]) - float(r["ts"])) * 1000.0 for r in all_records)
    g_min = gaps[0] if gaps else 0.0
    spread = [value - g_min for value in gaps]
    anomalous_records = sum(1 for value in spread if value > LATTICE_WIDTH_MS)

    grouped: Dict[str, Dict[str, List[Tuple[float, float, float]]]] = {}
    for record in all_records:
        request_id = record.get("bench_request_id")
        if not request_id:
            continue
        ts = float(record["ts"])
        ts_hr = float(record["ts_hr"])
        grouped.setdefault(request_id, {}).setdefault(record.get("event", ""), []).append(
            (ts, ts_hr, (ts_hr - ts) * 1000.0 - g_min)
        )

    def first(entry: Dict[str, List[Tuple[float, float, float]]], name: str):
        values = entry.get(name)
        return values[0] if values else None

    rows: List[Dict[str, Any]] = []
    segments_hr: Dict[str, List[float]] = {name: [] for name, _, _ in SEGMENTS}
    segments_ms: Dict[str, List[float]] = {name: [] for name, _, _ in SEGMENTS}
    clean_hr: Dict[str, List[float]] = {name: [] for name, _, _ in SEGMENTS}
    residuals: List[float] = []
    service_err: List[float] = []
    response_err: List[float] = []
    slowdown_ms: List[float] = []
    slowdown_hr: List[float] = []
    complete = 0
    response_ge_service = 0
    compared = 0
    anomalous_requests = 0

    for request_id, entry in sorted(grouped.items()):
        anomalous = any(
            item[2] > LATTICE_WIDTH_MS for values in entry.values() for item in values
        )
        if anomalous:
            anomalous_requests += 1
        row: Dict[str, Any] = {
            "variant": variant, "seed": seed, "request_id": request_id,
            "anomalous": int(anomalous),
        }
        for name, end_event, start_event in SEGMENTS:
            end = first(entry, end_event)
            start = first(entry, start_event)
            if end is None or start is None:
                row[f"{name}_hr_ms"] = ""
                row[f"{name}_ms"] = ""
                continue
            hr_value = (end[1] - start[1]) * 1000.0
            ms_value = (end[0] - start[0]) * 1000.0
            row[f"{name}_hr_ms"] = round(hr_value, 4)
            row[f"{name}_ms"] = round(ms_value, 3)
            segments_hr[name].append(hr_value)
            segments_ms[name].append(ms_value)
            if not anomalous:
                clean_hr[name].append(hr_value)

        has_core = all(first(entry, name) is not None for name in CORE_EVENTS)
        row["complete"] = int(has_core)
        if has_core:
            complete += 1
            total = (
                row["enqueue_gap_hr_ms"] + row["queue_wait_hr_ms"] + row["service_hr_ms"]
                + row["notify_lag_hr_ms"] + row["wakeup_gap_hr_ms"]
            )
            residual = row["response_hr_ms"] - total
            row["identity_residual_ms"] = round(residual, 6)
            residuals.append(abs(residual))
            service_err.append(row["service_ms"] - row["service_hr_ms"])
            response_err.append(row["response_ms"] - row["response_hr_ms"])
            if row["service_hr_ms"] > 0 and row["service_ms"] > 0:
                row["slowdown_hr"] = round(row["response_hr_ms"] / row["service_hr_ms"], 6)
                row["slowdown_ms"] = round(row["response_ms"] / row["service_ms"], 6)
                slowdown_hr.append(row["slowdown_hr"])
                slowdown_ms.append(row["slowdown_ms"])
            compared += 1
            if row["response_hr_ms"] >= row["service_hr_ms"]:
                response_ge_service += 1
        else:
            row["identity_residual_ms"] = ""
            row["slowdown_hr"] = ""
            row["slowdown_ms"] = ""
        rows.append(row)

    fieldnames = ["variant", "seed", "request_id", "anomalous"]
    for name, _, _ in SEGMENTS:
        fieldnames += [f"{name}_hr_ms", f"{name}_ms"]
    fieldnames += ["complete", "identity_residual_ms", "slowdown_hr", "slowdown_ms"]
    with (run_dir / "hires_segments.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})

    within_16 = lambda values: (
        round(sum(1 for value in values if abs(value) <= 16.0) / len(values), 4) if values else None
    )
    jain_ms = jain_index(slowdown_ms)
    jain_hr = jain_index(slowdown_hr)

    payload: Dict[str, Any] = {
        "variant": variant,
        "seed": seed,
        "scenario": SCENARIO,
        "requests": len(grouped),
        "complete_ratio": round(complete / len(grouped), 4) if grouped else None,
        "quiet_control": quiet,
        "instrument": {
            "records": len(all_records),
            "g_min_ms": round(g_min, 4),
            "spread_p50_ms": round(spread[len(spread) // 2], 4) if spread else None,
            "spread_p95_ms": round(
                spread[max(0, min(len(spread) - 1, math.ceil(0.95 * len(spread)) - 1))], 4
            ) if spread else None,
            "spread_max_ms": round(spread[-1], 4) if spread else None,
            "spread_below_minus1": sum(1 for value in spread if value < -1.0),
            "spread_above_16_7": sum(1 for value in spread if value > 16.7),
            "anomalous_records": anomalous_records,
            "anomalous_record_ratio": (
                round(anomalous_records / len(all_records), 5) if all_records else None
            ),
            "anomalous_requests": anomalous_requests,
        },
        "segments_hr_ms": {name: _dist(values) for name, values in segments_hr.items()},
        "segments_hr_ms_clean": {name: _dist(values) for name, values in clean_hr.items()},
        "segments_ms": {name: _dist(values) for name, values in segments_ms.items()},
        "identity": {
            "n": compared,
            "max_abs_residual_ms": round(max(residuals), 6) if residuals else None,
            "within_0_05_ratio": (
                round(sum(1 for value in residuals if value <= 0.05) / len(residuals), 4)
                if residuals else None
            ),
            "response_ge_service_ratio": (
                round(response_ge_service / compared, 4) if compared else None
            ),
        },
        "jain": {
            "slowdown_ms": jain_ms,
            "slowdown_hr": jain_hr,
            "delta_ms_minus_hr": (
                round(jain_ms - jain_hr, 4) if jain_ms is not None and jain_hr is not None else None
            ),
        },
        "service_err_ms": dict(_dist(service_err), within_16=within_16(service_err)),
        "response_err_ms": dict(_dist(response_err), within_16=within_16(response_err)),
    }
    with (run_dir / "hires_run.json").open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    return payload


def main(argv: Optional[List[str]] = None) -> int:
    from .metrics import analyze
    from .predictors import fit_calibration
    from .runner import run_once
    from .scenario import generate, load_config

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", required=True, choices=sorted(VARIANTS))
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    spec = VARIANTS[args.variant]
    base_config = load_config(str(CONFIG_DIR / f"{SCENARIO}.yaml"))
    config = dict(base_config)
    config["seed"] = args.seed
    rows = generate(config)

    predictor_params: Dict[str, Any] = {}
    if spec["predictor_mode"] == "calibrated":
        calibration_config = dict(base_config)
        calibration_config["seed"] = args.seed + CALIBRATION_SEED_OFFSET
        predictor_params = {"calibration": fit_calibration(generate(calibration_config))}

    run_dir = Path(args.out)
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    with (run_dir / "scenario.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    os.environ["BENCH_HIRES"] = "1"
    quiet_before = quiet_control()
    width = paired_clock_width()
    run_once(
        rows=rows,
        out_dir=run_dir,
        batch_interval=float(config.get("batch_interval", 0.1)),
        max_concurrency=int(config.get("max_concurrency", 4)),
        selection_policy=spec["selection_policy"],
        predictor_mode=spec["predictor_mode"],
        predictor_params=predictor_params,
        scheduler_kind=spec["scheduler_kind"],
    )
    quiet_after = quiet_control()

    summary = analyze(str(run_dir))
    payload = analyze_run(run_dir, args.variant, args.seed, quiet_before)
    payload["quiet_control_after"] = quiet_after
    payload["paired_clock_width"] = width
    overview = summary["combined"]["overview"]
    metrics = summary["combined"]["groups"]["all"]["metrics"]
    payload["ms_metrics"] = {
        "response_mean": metrics["response_ms"]["mean"],
        "response_p95": metrics["response_ms"]["p95"],
        "queue_mean": metrics["queue_wait_ms"]["mean"],
        "service_mean": metrics["service_ms"]["mean"],
        "notify_lag_p50": metrics["notify_lag_ms"]["p50"],
        "sched_wait_p50": metrics["sched_wait_ms"]["p50"],
        "batch_wait_p50": metrics["batch_wait_ms"]["p50"],
        "jain_slowdown": overview["jain_slowdown"],
        "delivered": overview["delivered"],
        "requests": overview["requests"],
        "total_completion_ms": overview["total_completion_ms"],
        "peak_concurrency": overview["peak_concurrency"],
    }
    with (run_dir / "hires_run.json").open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(
        f"[hires] {args.variant} seed{args.seed} "
        f"g_min={payload['instrument']['g_min_ms']} ms "
        f"enqueue_hr_p50={payload['segments_hr_ms']['enqueue_gap'].get('p50')} "
        f"sched_hr_p50={payload['segments_hr_ms']['sched_wait'].get('p50')} "
        f"notify_hr_p50={payload['segments_hr_ms']['notify_lag'].get('p50')} "
        f"wakeup_hr_p50={payload['segments_hr_ms']['wakeup_gap'].get('p50')} "
        f"width={width['width_ms']} ms "
        f"quiet_p99={quiet_before['p99_us']} us"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
