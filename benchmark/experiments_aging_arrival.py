"""E3f：实盘到达保真与槽位空闲实测（预注册见 PREREG_v2.md §E3f）。

**这是 mock 后端的实盘框架重跑，不是模型实验，也不调用任何真实 API。**
运行配置与 `benchmark/experiments_aging.py::_run_job` 完全一致（`run_once` 原样调用，
`scheduler_kind="bounded"`、`predictor_mode="calibrated"`、`cold_start_ms=500.0`、
`window=32`、`request_timeout=None`、不传 `temperature`），场景 / 种子 / 条件与 E3 主集完全
相同（overload 种子 0–4、long_heavy 种子 0–2、12 个条件，共 96 次运行），执行顺序同为
场景 → 种子 → 条件。

与 `run_once` 的唯一差别：把 `run_scenario` 收到的 `start_mono` 记录下来（只读包装，行为不变），
并把事件流保留到分析结束。**不加任何选择观察器**，以免额外开销破坏与 E3 的可比性。

产物：`docs-4v4/results-v2/aging-arrival/{arrival.csv,runs.csv,summary.json,summary.md}`。
"""

from __future__ import annotations

import argparse
import bisect
import csv
import json
import math
import shutil
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import runner as _runner
from .experiments_aging import CALIBRATION_SEED_OFFSET, CONDITIONS, CONFIG_DIR
from .metrics import analyze
from .predictors import fit_calibration
from .scenario import generate, load_config

OUT_ROOT = Path("docs-4v4/results-v2/aging-arrival")
TMP_ROOT = Path(".v3_tmp_aging_arrival")
E3_RAW = Path("docs-4v4/results-v2/aging/raw_runs.csv")

SCENARIOS = ("v2_continuous_overload", "v2_continuous_long_heavy")
SEEDS = {
    "v2_continuous_overload": tuple(range(0, 5)),
    "v2_continuous_long_heavy": tuple(range(0, 3)),
}

PER_REQUEST_COLUMNS = (
    "run_key", "scenario", "seed", "label", "request_id", "seq_index",
    "arrival_offset_ms", "planned_service_ms", "arrival_dev_ms", "enqueue_gap_ms",
    "sched_wait_ms", "sleep_ms", "service_measured_ms", "service_error_ms",
    "notify_lag_ms", "wakeup_gap_ms", "response_ms",
)

RUN_COLUMNS = (
    "run_key", "scenario", "seed", "label", "started_mono", "requests", "delivered",
    "response_mean", "response_p95", "queue_mean", "long_p99_queue_wait_ms",
    "span_ms", "waiting_ms", "idle_with_waiting_ms", "idle_ratio",
    "release_to_batch_median_ms", "release_to_batch_p95_ms",
    "arrival_dev_median_ms", "arrival_dev_p95_ms", "arrival_dev_max_ms",
    "drift_ms_per_100", "e3_response_mean", "rel_dev_vs_e3",
)

# H-A1 / H-A2 / H-A3 的判定阈值，写死在本文件里，运行后不得调整。
THRESH_ARRIVAL_MEDIAN_MS = 5.0
THRESH_DRIFT_MS_PER_100 = 5.0
THRESH_IDLE_RATIO = 0.05
THRESH_E3_REL_DEV = 0.10


def _quantile(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


def _describe(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return {"n": 0, "mean": None, "median": None, "p05": None, "p95": None,
                "min": None, "max": None}
    return {
        "n": len(clean),
        "mean": round(fmean(clean), 4),
        "median": round(median(clean), 4),
        "p05": round(_quantile(clean, 0.05), 4),
        "p95": round(_quantile(clean, 0.95), 4),
        "min": round(min(clean), 4),
        "max": round(max(clean), 4),
    }


def _slope(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    if len(xs) < 2:
        return None
    mean_x = fmean(xs)
    mean_y = fmean(ys)
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator <= 0:
        return None
    numerator = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    return numerator / denominator


class _StartCapture:
    """只读包装：记录 `run_scenario` 收到的 `start_mono`，行为与原函数完全一致。"""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.started_mono: Optional[float] = None

    def __call__(self, rows: Any, execute_request: Any, start_mono: Optional[float] = None,
                 **kwargs: Any) -> Any:
        self.started_mono = start_mono
        return self._inner(rows, execute_request, start_mono=start_mono, **kwargs)


def _run_job(job_dir: Path, rows: List[Dict[str, Any]], config: Dict[str, Any],
             policy: str, selection_params: Dict[str, Any],
             calibration: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    with (job_dir / "scenario.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    original = _runner.run_scenario
    capture = _StartCapture(original)
    _runner.run_scenario = capture
    try:
        _runner.run_once(
            rows=rows,
            out_dir=job_dir,
            batch_interval=float(config.get("batch_interval", 0.1)),
            max_concurrency=int(config.get("max_concurrency", 4)),
            selection_policy=policy,
            predictor_mode="calibrated",
            predictor_params={"calibration": calibration},
            selection_params=selection_params,
            scheduler_kind="bounded",
        )
    finally:
        _runner.run_scenario = original

    if capture.started_mono is None:
        raise SystemExit("[arrival] 未能捕获 start_mono，实验作废")
    started_mono = float(capture.started_mono)

    meta_path = job_dir / "run_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["started_mono"] = started_mono
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    analyzed = analyze(str(job_dir))
    return started_mono, analyzed


def _read_events(path: Path) -> Tuple[Dict[str, Dict[str, List[float]]], List[Tuple[float, str]]]:
    per_request: Dict[str, Dict[str, List[float]]] = {}
    ordered: List[Tuple[float, str]] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            ts = float(record["ts"])
            name = str(record["event"])
            ordered.append((ts, name))
            request_id = record.get("bench_request_id")
            if not request_id:
                continue
            per_request.setdefault(request_id, {}).setdefault(name, []).append(ts)
    return per_request, ordered


def _slot_timeline(ordered: Sequence[Tuple[float, str]], max_concurrency: int) -> Dict[str, Any]:
    """重建「等待数 / 在飞数」时间线。

    `enqueue` 使等待 +1，`batch` 使等待 -1 且在飞 +1，`release` 使在飞 -1。
    """
    points: List[Tuple[float, int, int]] = []
    waiting = 0
    in_flight = 0
    for ts, name in ordered:
        delta_wait = 0
        delta_flight = 0
        if name == "enqueue":
            delta_wait = 1
        elif name == "batch":
            delta_wait = -1
            delta_flight = 1
        elif name == "release":
            delta_flight = -1
        if delta_wait == 0 and delta_flight == 0:
            continue
        points.append((ts, delta_wait, delta_flight))

    waiting_ms = 0.0
    idle_ms = 0.0
    for index, (ts, delta_wait, delta_flight) in enumerate(points):
        waiting += delta_wait
        in_flight += delta_flight
        if waiting < 0 or in_flight < 0:
            raise SystemExit(f"[arrival] 时间线出现负计数 waiting={waiting} in_flight={in_flight}")
        if index + 1 >= len(points):
            break
        next_ts = points[index + 1][0]
        duration = (next_ts - ts) * 1000.0
        if duration <= 0:
            continue
        if waiting > 0:
            waiting_ms += duration
            if in_flight < max_concurrency:
                idle_ms += duration

    batch_ts = sorted(ts for ts, name in ordered if name == "batch")
    gaps: List[float] = []
    for ts, name in ordered:
        if name != "release":
            continue
        position = bisect.bisect_right(batch_ts, ts)
        if position < len(batch_ts):
            gaps.append((batch_ts[position] - ts) * 1000.0)

    span_ms = (points[-1][0] - points[0][0]) * 1000.0 if points else 0.0
    return {
        "waiting_ms": round(waiting_ms, 3),
        "idle_with_waiting_ms": round(idle_ms, 3),
        "idle_ratio": round(idle_ms / waiting_ms, 6) if waiting_ms > 0 else None,
        "span_ms": round(span_ms, 3),
        "final_waiting": waiting,
        "final_in_flight": in_flight,
        "release_to_batch_gaps": gaps,
    }


def _first(entry: Dict[str, List[float]], name: str) -> Optional[float]:
    values = entry.get(name)
    return values[0] if values else None


def _ms(end: Optional[float], start: Optional[float]) -> Optional[float]:
    if end is None or start is None:
        return None
    return (end - start) * 1000.0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", nargs="*", default=list(SCENARIOS))
    parser.add_argument("--conditions", nargs="*", default=[item[0] for item in CONDITIONS])
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    parser.add_argument("--tmp", type=Path, default=TMP_ROOT)
    args = parser.parse_args(argv)

    out_root: Path = args.out
    tmp_root: Path = args.tmp
    out_root.mkdir(parents=True, exist_ok=True)
    selected = [item for item in CONDITIONS if item[0] in args.conditions]
    if not selected:
        print("[arrival] 没有匹配的条件。")
        return 2

    with E3_RAW.open(encoding="utf-8", newline="") as fh:
        e3_index = {(row["scenario"], row["label"], int(row["seed"])): row
                    for row in csv.DictReader(fh)}

    per_request: List[Dict[str, Any]] = []
    runs: List[Dict[str, Any]] = []
    anomalies: List[str] = []

    for scenario in args.scenarios:
        base_config = load_config(str(CONFIG_DIR / f"{scenario}.yaml"))
        max_concurrency = int(base_config.get("max_concurrency", 4))
        for seed in SEEDS[scenario]:
            config = dict(base_config)
            config["seed"] = seed
            rows = generate(config)
            calibration_config = dict(base_config)
            calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
            calibration = fit_calibration(generate(calibration_config))

            row_by_id = {row["request_id"]: row for row in rows}
            seq_order = sorted(rows, key=lambda item: (float(item["arrival_offset_ms"]),
                                                       item["request_id"]))
            seq_index = {row["request_id"]: index for index, row in enumerate(seq_order)}

            for label, policy, selection_params in selected:
                key = f"{scenario}/{label}/seed{seed}"
                job_dir = tmp_root / scenario / f"{label}_seed{seed}"
                started_mono, analyzed = _run_job(job_dir, rows, config, policy,
                                                  selection_params, calibration)
                overview = analyzed["combined"]["overview"]
                metrics = analyzed["combined"]["groups"]["all"]["metrics"]
                events, ordered = _read_events(job_dir / "events.jsonl")
                timeline = _slot_timeline(ordered, max_concurrency)

                if overview["delivered"] != overview["requests"]:
                    anomalies.append(
                        f"{key} delivered={overview['delivered']}/{overview['requests']}"
                    )
                if timeline["final_waiting"] or timeline["final_in_flight"]:
                    anomalies.append(
                        f"{key} 时间线未归零 waiting={timeline['final_waiting']} "
                        f"in_flight={timeline['final_in_flight']}"
                    )

                devs: List[float] = []
                xs: List[float] = []
                ys: List[float] = []
                for request_id, entry in events.items():
                    source = row_by_id.get(request_id)
                    if source is None:
                        anomalies.append(f"{key} 事件中出现场景外请求 {request_id}")
                        continue
                    arrive = _first(entry, "arrive")
                    enqueue = _first(entry, "enqueue")
                    batch = _first(entry, "batch")
                    exec_start = _first(entry, "exec_start")
                    backend_start = _first(entry, "backend_start")
                    backend_done = _first(entry, "backend_done")
                    notify = _first(entry, "notify")
                    returned = _first(entry, "return")
                    planned = float(source["service_ms"])
                    offset = float(source["arrival_offset_ms"])
                    arrival_dev = None
                    if arrive is not None:
                        arrival_dev = (arrive - started_mono) * 1000.0 - offset
                        devs.append(arrival_dev)
                        xs.append(float(seq_index[request_id]))
                        ys.append(arrival_dev)
                    service_measured = _ms(backend_done, exec_start)
                    per_request.append({
                        "run_key": key,
                        "scenario": scenario,
                        "seed": seed,
                        "label": label,
                        "request_id": request_id,
                        "seq_index": seq_index[request_id],
                        "arrival_offset_ms": round(offset, 4),
                        "planned_service_ms": round(planned, 4),
                        "arrival_dev_ms": None if arrival_dev is None else round(arrival_dev, 4),
                        "enqueue_gap_ms": _ms(enqueue, arrive),
                        "sched_wait_ms": _ms(exec_start, batch),
                        "sleep_ms": _ms(backend_done, backend_start),
                        "service_measured_ms": service_measured,
                        "service_error_ms": None if service_measured is None
                        else service_measured - planned,
                        "notify_lag_ms": _ms(notify, backend_done),
                        "wakeup_gap_ms": _ms(returned, notify),
                        "response_ms": _ms(returned, arrive),
                    })

                gaps = timeline["release_to_batch_gaps"]
                archived = e3_index.get((scenario, label, seed))
                response_mean = metrics["response_ms"]["mean"]
                e3_value = float(archived["response_mean"]) if archived else None
                slope = _slope(xs, ys)
                runs.append({
                    "run_key": key,
                    "scenario": scenario,
                    "seed": seed,
                    "label": label,
                    "started_mono": round(started_mono, 6),
                    "requests": overview["requests"],
                    "delivered": overview["delivered"],
                    "response_mean": response_mean,
                    "response_p95": metrics["response_ms"]["p95"],
                    "queue_mean": metrics["queue_wait_ms"]["mean"],
                    "long_p99_queue_wait_ms": metrics.get("long_p99_queue_wait_ms"),
                    "span_ms": timeline["span_ms"],
                    "waiting_ms": timeline["waiting_ms"],
                    "idle_with_waiting_ms": timeline["idle_with_waiting_ms"],
                    "idle_ratio": timeline["idle_ratio"],
                    "release_to_batch_median_ms": _quantile(gaps, 0.5),
                    "release_to_batch_p95_ms": _quantile(gaps, 0.95),
                    "arrival_dev_median_ms": _quantile(devs, 0.5),
                    "arrival_dev_p95_ms": _quantile(devs, 0.95),
                    "arrival_dev_max_ms": max(devs) if devs else None,
                    "drift_ms_per_100": None if slope is None else round(slope * 100.0, 4),
                    "e3_response_mean": e3_value,
                    "rel_dev_vs_e3": None if not e3_value
                    else round(abs(response_mean - e3_value) / e3_value, 6),
                })
                print(
                    f"[arrival] {key} delivered={overview['delivered']}/{overview['requests']} "
                    f"response_mean={response_mean} idle_ratio={timeline['idle_ratio']} "
                    f"arrival_dev_median={_quantile(devs, 0.5)}",
                    flush=True,
                )
                shutil.rmtree(job_dir, ignore_errors=True)

    shutil.rmtree(tmp_root, ignore_errors=True)

    with (out_root / "arrival.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(PER_REQUEST_COLUMNS))
        writer.writeheader()
        for record in per_request:
            writer.writerow({key: (round(value, 4) if isinstance(value, float) else value)
                             for key, value in record.items()})

    with (out_root / "runs.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(RUN_COLUMNS))
        writer.writeheader()
        for record in runs:
            writer.writerow({key: (round(value, 4) if isinstance(value, float) else value)
                             for key, value in record.items()})

    all_devs = [float(record["arrival_dev_ms"]) for record in per_request
                if record["arrival_dev_ms"] is not None]
    abs_devs = [abs(value) for value in all_devs]
    pooled_slope = _slope([float(record["seq_index"]) for record in per_request
                           if record["arrival_dev_ms"] is not None], all_devs)
    pooled_drift = None if pooled_slope is None else round(pooled_slope * 100.0, 4)

    def _scenario_runs(name: str) -> List[Dict[str, Any]]:
        return [record for record in runs if record["scenario"] == name]

    idle_by_scenario = {
        name: _describe([record["idle_ratio"] for record in _scenario_runs(name)])
        for name in SCENARIOS
    }
    dev_by_scenario = {
        name: _describe([record["arrival_dev_ms"] for record in per_request
                         if record["scenario"] == name and record["arrival_dev_ms"] is not None])
        for name in SCENARIOS
    }
    rel_devs = [record["rel_dev_vs_e3"] for record in runs
                if record["rel_dev_vs_e3"] is not None]
    rel_dev_by_scenario = {
        name: _describe([record["rel_dev_vs_e3"] for record in _scenario_runs(name)
                         if record["rel_dev_vs_e3"] is not None])
        for name in SCENARIOS
    }

    abs_median = _describe(abs_devs)["median"]
    overload_idle = idle_by_scenario["v2_continuous_overload"]["median"]
    rel_median = _describe(rel_devs)["median"]

    hypotheses = {
        "H-A1": {
            "type": "验证性",
            "abs_arrival_dev_median_ms": abs_median,
            "threshold_ms": THRESH_ARRIVAL_MEDIAN_MS,
            "pooled_drift_ms_per_100": pooled_drift,
            "drift_threshold_ms_per_100": THRESH_DRIFT_MS_PER_100,
            "passed": bool(abs_median is not None and abs_median <= THRESH_ARRIVAL_MEDIAN_MS
                           and pooled_drift is not None
                           and abs(pooled_drift) <= THRESH_DRIFT_MS_PER_100),
        },
        "H-A2": {
            "type": "验证性",
            "overload_idle_ratio_median": overload_idle,
            "threshold": THRESH_IDLE_RATIO,
            "passed": bool(overload_idle is not None and overload_idle >= THRESH_IDLE_RATIO),
        },
        "H-A3": {
            "type": "验证性",
            "rel_dev_vs_e3_median": rel_median,
            "threshold": THRESH_E3_REL_DEV,
            "compared": len(rel_devs),
            "passed": bool(rel_median is not None and rel_median <= THRESH_E3_REL_DEV),
        },
        "H-A4": {"type": "探索性", "note": "只记录，不作判定"},
    }

    payload = {
        "scenarios": list(SCENARIOS),
        "seeds": {name: list(values) for name, values in SEEDS.items()},
        "conditions": [item[0] for item in selected],
        "runs": len(runs),
        "per_request_rows": len(per_request),
        "anomalies": anomalies,
        "arrival_dev": _describe(all_devs),
        "arrival_dev_abs": _describe(abs_devs),
        "pooled_drift_ms_per_100": pooled_drift,
        "arrival_dev_by_scenario": dev_by_scenario,
        "idle_ratio_by_scenario": idle_by_scenario,
        "rel_dev_vs_e3": _describe(rel_devs),
        "rel_dev_vs_e3_by_scenario": rel_dev_by_scenario,
        "channels": {
            name: _describe([record[name] for record in per_request])
            for name in ("enqueue_gap_ms", "sched_wait_ms", "sleep_ms",
                         "service_measured_ms", "service_error_ms", "notify_lag_ms",
                         "wakeup_gap_ms", "response_ms")
        },
        "hypotheses": hypotheses,
        "thresholds": {
            "arrival_abs_median_ms": THRESH_ARRIVAL_MEDIAN_MS,
            "drift_ms_per_100": THRESH_DRIFT_MS_PER_100,
            "idle_ratio": THRESH_IDLE_RATIO,
            "e3_rel_dev": THRESH_E3_REL_DEV,
        },
    }
    (out_root / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    def _fmt(value: Any, digits: int = 3) -> str:
        return "—" if value is None else f"{value:.{digits}f}"

    lines: List[str] = []
    lines.append("# E3f：实盘到达保真与槽位空闲实测（预注册）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3f（在看到任何结果之前写定）；脚本 "
                 "`benchmark/experiments_aging_arrival.py`。")
    lines.append("**mock 后端的实盘框架重跑，不调用任何真实 API；不修改任何既有归档。**")
    lines.append("")
    lines.append("## 一、范围")
    lines.append("")
    lines.append(f"- 场景 / 种子 / 条件与 E3 主集完全一致，共 `{len(runs)}` 次运行、"
                 f"`{len(per_request)}` 条逐请求记录。")
    lines.append("- 运行配置与 `experiments_aging.py::_run_job` 完全一致；唯一差别是记录 "
                 "`start_mono` 并保留事件流，未加任何选择观察器。")
    lines.append(f"- 异常记录：`{len(anomalies)}` 条" +
                 ("（见下）" if anomalies else "（无）"))
    for item in anomalies:
        lines.append(f"  - {item}")
    lines.append("")
    lines.append("## 二、到达保真（H-A1）")
    lines.append("")
    lines.append("| 量 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, stats in (("arrival_dev_ms", payload["arrival_dev"]),
                        ("|arrival_dev_ms|", payload["arrival_dev_abs"])):
        lines.append(f"| {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
                     f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | "
                     f"{_fmt(stats['max'])} |")
    lines.append("")
    lines.append(f"- 合并漂移斜率（对请求序号）：`{_fmt(pooled_drift, 4)}` ms / 100 请求。")
    lines.append(f"- **H-A1**（判据：|偏差| 中位 ≤ {THRESH_ARRIVAL_MEDIAN_MS} ms 且漂移 ≤ "
                 f"{THRESH_DRIFT_MS_PER_100} ms / 100 请求）："
                 f"**{'成立' if hypotheses['H-A1']['passed'] else '不成立'}**。")
    lines.append("")
    lines.append("## 三、槽位空闲（H-A2）")
    lines.append("")
    lines.append("| 场景 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name in SCENARIOS:
        stats = idle_by_scenario[name]
        lines.append(f"| {name} | {stats['n']} | {_fmt(stats['mean'], 4)} | "
                     f"{_fmt(stats['median'], 4)} | {_fmt(stats['p05'], 4)} | "
                     f"{_fmt(stats['p95'], 4)} | {_fmt(stats['min'], 4)} | "
                     f"{_fmt(stats['max'], 4)} |")
    lines.append("")
    lines.append("`idle_ratio` = 「有等待且在飞数 < max_concurrency」的时长 / 「有等待」的时长。")
    lines.append(f"- **H-A2**（判据：overload 中位 ≥ {THRESH_IDLE_RATIO}）："
                 f"**{'成立' if hypotheses['H-A2']['passed'] else '不成立'}**。")
    lines.append("")
    lines.append("## 四、与 E3 归档的可复现性（H-A3）")
    lines.append("")
    lines.append("| 场景 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name in SCENARIOS:
        stats = rel_dev_by_scenario[name]
        lines.append(f"| {name} | {stats['n']} | {_fmt(stats['mean'], 4)} | "
                     f"{_fmt(stats['median'], 4)} | {_fmt(stats['p05'], 4)} | "
                     f"{_fmt(stats['p95'], 4)} | {_fmt(stats['min'], 4)} | "
                     f"{_fmt(stats['max'], 4)} |")
    lines.append("")
    lines.append(f"- 合并中位相对偏差 `{_fmt(rel_median, 4)}`（比较 `{len(rel_devs)}` 个单元）。")
    lines.append(f"- **H-A3**（判据：中位 ≤ {THRESH_E3_REL_DEV}）："
                 f"**{'成立' if hypotheses['H-A3']['passed'] else '不成立'}**。")
    lines.append("")
    lines.append("## 五、结构性通道（重算，定义沿用 E3b-3）")
    lines.append("")
    lines.append("| 量 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, stats in payload["channels"].items():
        lines.append(f"| {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
                     f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | "
                     f"{_fmt(stats['max'])} |")
    lines.append("")
    lines.append("## 六、H-A4（探索性）")
    lines.append("")
    lines.append("**探索性，只记录，不作判定**，不得用来加强或削弱任何验证性结论。")
    lines.append("")
    lines.append("| 场景 | 到达偏差中位 ms | 到达偏差 p95 ms | idle_ratio 中位 | 与 E3 相对偏差中位 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for name in SCENARIOS:
        lines.append(f"| {name} | {_fmt(dev_by_scenario[name]['median'])} | "
                     f"{_fmt(dev_by_scenario[name]['p95'])} | "
                     f"{_fmt(idle_by_scenario[name]['median'], 4)} | "
                     f"{_fmt(rel_dev_by_scenario[name]['median'], 4)} |")
    lines.append("")
    lines.append("## 七、判据汇总")
    lines.append("")
    lines.append("| 假设 | 类型 | 结论 |")
    lines.append("| --- | --- | --- |")
    for name in ("H-A1", "H-A2", "H-A3"):
        lines.append(f"| {name} | 验证性 | "
                     f"{'成立' if hypotheses[name]['passed'] else '不成立'} |")
    lines.append("| H-A4 | 探索性 | 只记录，不作判定 |")
    lines.append("")
    lines.append("## 八、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.experiments_aging_arrival 2>&1 | "
                 "tee docs-4v4/results-v2/aging_arrival_run.log")
    lines.append("```")
    lines.append("")
    (out_root / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[arrival] runs={len(runs)} per_request={len(per_request)} anomalies={len(anomalies)}")
    for name in ("H-A1", "H-A2", "H-A3"):
        print(f"[arrival] {name}: passed={hypotheses[name]['passed']}")
    print(f"[arrival] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
