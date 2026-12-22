"""E3b-3：实盘框架的时间保真度测量（预注册见 PREREG_v2.md §E3b-3）。

只读观察，不修改任何生产代码：用 `benchmark.runner.build_scheduler` 构造同一个
`BoundedScheduler`，把 `selection` 包一层只读观察器，记录每次选择调用时的 `now` 与
等待列表里每个请求的 `_scheduler_enqueue_monotonic`（策略实际使用的等待基准），随后
原样委托给 `make_selection` 得到的真实策略函数。除此之外（探针 sink、估计器、syscall
执行器、`run_scenario`、`analyze`）与 `run_once` 完全一致。

产物：`docs-4v4/results-v2/aging-fidelity/{fidelity.csv,summary.json,summary.md}`。
"""

from __future__ import annotations

import csv
import json
import math
import shutil
import time
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from aios.scheduler.policies import make_selection
from aios.syscall.syscall import create_syscall_executor
from aios.utils import probe

from .experiments_aging import CALIBRATION_SEED_OFFSET, CONDITIONS, CONFIG_DIR
from .metrics import analyze
from .mock_backend import MockLLMAdapter
from .predictors import fit_calibration, make_predictor
from .runner import build_scheduler
from .scenario import generate, load_config
from .tracer import JsonlSink
from .workload import run_scenario

OUT_ROOT = Path("docs-4v4/results-v2/aging-fidelity")
TMP_ROOT = Path(".v3_tmp_aging_fidelity")
SCENARIO = "v2_continuous_overload"
SEEDS = (0, 1)
LABELS = ("fifo", "shortest")

QUANTITIES = (
    "enqueue_gap_ms",
    "collector_delay_ms",
    "sched_wait_ms",
    "sleep_ms",
    "sleep_overshoot_ms",
    "service_measured_ms",
    "service_error_ms",
    "observe_elapsed_ms",
    "observe_error_ms",
    "notify_lag_ms",
    "wakeup_gap_ms",
    "policy_wait_ms",
    "queue_wait_ms",
)


class _SelectionObserver:
    """记录每次选择调用的 now 与等待基准，再原样委托给真实策略。"""

    def __init__(self, inner: Any) -> None:
        self._inner = inner
        self.calls: List[Dict[str, Any]] = []

    def __call__(self, waiting: Sequence[Any], now: float) -> int:
        snapshot: List[Tuple[Optional[str], Optional[float]]] = []
        for syscall in waiting:
            query = getattr(syscall, "query", None)
            snapshot.append(
                (
                    getattr(query, "bench_request_id", None),
                    getattr(syscall, "_scheduler_enqueue_monotonic", None),
                )
            )
        index = self._inner(list(waiting), now)
        chosen_id: Optional[str] = None
        chosen_stamp: Optional[float] = None
        if 0 <= index < len(snapshot):
            chosen_id, chosen_stamp = snapshot[index]
        self.calls.append(
            {
                "now": now,
                "index": index,
                "chosen": chosen_id,
                "chosen_stamp": chosen_stamp,
                "waiting": snapshot,
            }
        )
        return index


def _run_observed(
    job_dir: Path,
    rows: List[Dict[str, Any]],
    config: Dict[str, Any],
    policy: str,
    selection_params: Dict[str, Any],
    calibration: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, Any]]:
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    with (job_dir / "scenario.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    sink = JsonlSink(str(job_dir / "events.jsonl"))
    probe.set_sink(sink)
    observer: Optional[_SelectionObserver] = None
    summary: Dict[str, Any] = {}
    try:
        llm = MockLLMAdapter(model_name="mock-model")
        predictor = make_predictor(
            "calibrated",
            model_name=llm.llm_configs[0].name,
            cold_start_ms=500.0,
            window=32,
            params={"calibration": calibration},
        )
        inner = make_selection(policy, predictor, selection_params)
        observer = _SelectionObserver(inner)
        scheduler = build_scheduler(
            batch_interval=float(config.get("batch_interval", 0.1)),
            llm=llm,
            max_concurrency=int(config.get("max_concurrency", 4)),
            selection=observer,
            predictor=predictor,
            request_timeout=None,
            scheduler_kind="bounded",
        )
        execute_request, _, _ = create_syscall_executor()
        scheduler.start()
        started = time.monotonic()
        try:
            summary = run_scenario(rows, execute_request, start_mono=started)
        finally:
            scheduler.stop()
    finally:
        probe.clear_sink()
        sink.close()

    analyzed = analyze(str(job_dir))
    return observer.calls if observer else [], summary, analyzed


def _read_events(path: Path) -> Tuple[Dict[str, Dict[str, List[float]]], List[float]]:
    per_request: Dict[str, Dict[str, List[float]]] = {}
    stamps: List[float] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            stamps.append(float(record["ts"]))
            request_id = record.get("bench_request_id")
            if not request_id:
                continue
            entry = per_request.setdefault(request_id, {})
            entry.setdefault(record["event"], []).append(float(record["ts"]))
    return per_request, stamps


def _first(entry: Dict[str, List[float]], name: str) -> Optional[float]:
    values = entry.get(name)
    return values[0] if values else None


def _ms(end: Optional[float], start: Optional[float]) -> Optional[float]:
    if end is None or start is None:
        return None
    return (end - start) * 1000.0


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


def _timestamp_resolution(stamps: Sequence[float]) -> Dict[str, Any]:
    integer_ms = sum(1 for value in stamps if abs(value * 1000.0 - round(value * 1000.0)) < 1e-9)
    distinct = sorted(set(stamps))
    gaps = [round(b - a, 6) for a, b in zip(distinct, distinct[1:])]
    return {
        "events": len(stamps),
        "distinct_ts": len(distinct),
        "integer_ms_share": round(integer_ms / len(stamps), 6) if stamps else None,
        "min_gap_s": min(gaps) if gaps else None,
        "median_gap_s": median(gaps) if gaps else None,
        "max_gap_s": max(gaps) if gaps else None,
    }


def main() -> int:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    conditions = {label: (policy, params) for label, policy, params in CONDITIONS}
    base_config = load_config(str(CONFIG_DIR / f"{SCENARIO}.yaml"))

    records: List[Dict[str, Any]] = []
    per_run: List[Dict[str, Any]] = []
    resolutions: List[Dict[str, Any]] = []
    order = 0

    for seed in SEEDS:
        config = dict(base_config)
        config["seed"] = seed
        rows = generate(config)
        calibration_config = dict(base_config)
        calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
        calibration = fit_calibration(generate(calibration_config))

        for label in LABELS:
            policy, params = conditions[label]
            job_dir = TMP_ROOT / SCENARIO / f"{label}_seed{seed}"
            calls, summary, analyzed = _run_observed(
                job_dir, rows, config, policy, params, calibration
            )
            overview = analyzed["combined"]["overview"]
            if overview["delivered"] != overview["requests"]:
                raise SystemExit(
                    f"[fidelity] {label}/seed{seed} delivered={overview['delivered']} "
                    f"!= requests={overview['requests']}，按排除规则需重跑并记录原因"
                )

            events, stamps = _read_events(job_dir / "events.jsonl")
            resolutions.append({"run": f"{label}/seed{seed}", **_timestamp_resolution(stamps)})

            stamp_by_request: Dict[str, float] = {}
            selected_now: Dict[str, float] = {}
            for call in calls:
                for request_id, stamp in call["waiting"]:
                    if request_id is not None and stamp is not None:
                        stamp_by_request.setdefault(request_id, float(stamp))
                if call["chosen"] is not None:
                    selected_now.setdefault(call["chosen"], float(call["now"]))

            planned = {row["request_id"]: float(row["service_ms"]) for row in rows}
            for request_id, entry in events.items():
                arrive = _first(entry, "arrive")
                enqueue = _first(entry, "enqueue")
                batch = _first(entry, "batch")
                exec_start = _first(entry, "exec_start")
                backend_start = _first(entry, "backend_start")
                backend_done = _first(entry, "backend_done")
                notify = _first(entry, "notify")
                returned = _first(entry, "return")
                release = _first(entry, "release")
                stamp = stamp_by_request.get(request_id)
                now_at_selection = selected_now.get(request_id)
                plan = planned[request_id]

                sleep_ms = _ms(backend_done, backend_start)
                service_measured = _ms(backend_done, exec_start)
                observe_elapsed = _ms(release, batch)
                record = {
                    "run": f"{label}/seed{seed}",
                    "order": order,
                    "label": label,
                    "seed": seed,
                    "request_id": request_id,
                    "planned_service_ms": plan,
                    "enqueue_gap_ms": _ms(enqueue, arrive),
                    "collector_delay_ms": _ms(stamp, enqueue),
                    "sched_wait_ms": _ms(exec_start, batch),
                    "sleep_ms": sleep_ms,
                    "sleep_overshoot_ms": (sleep_ms - plan) if sleep_ms is not None else None,
                    "service_measured_ms": service_measured,
                    "service_error_ms": (service_measured - plan) if service_measured is not None else None,
                    "observe_elapsed_ms": observe_elapsed,
                    "observe_error_ms": (observe_elapsed - plan) if observe_elapsed is not None else None,
                    "notify_lag_ms": _ms(notify, backend_done),
                    "wakeup_gap_ms": _ms(returned, notify),
                    "policy_wait_ms": _ms(now_at_selection, stamp),
                    "queue_wait_ms": _ms(exec_start, enqueue),
                }
                records.append(record)

            per_run.append({
                "run": f"{label}/seed{seed}",
                "order": order,
                "label": label,
                "seed": seed,
                "requests": overview["requests"],
                "delivered": overview["delivered"],
                "peak_concurrency": overview["peak_concurrency"],
                "notify_missing": overview["notify_missing"],
                "notify_duplicate": overview["notify_duplicate"],
                "selection_calls": len(calls),
                "wall_ms": summary.get("wall_ms"),
                "response_mean": analyzed["combined"]["groups"]["all"]["metrics"]["response_ms"]["mean"],
            })
            print(
                f"[fidelity] order={order} {label}/seed{seed} "
                f"delivered={overview['delivered']}/{overview['requests']} "
                f"selection_calls={len(calls)} wall={summary.get('wall_ms', 0) / 1000:.2f}s",
                flush=True,
            )
            order += 1
            shutil.rmtree(job_dir, ignore_errors=True)

    pooled = {name: _describe([record[name] for record in records]) for name in QUANTITIES}
    by_label = {
        label: {
            name: _describe([record[name] for record in records if record["label"] == label])
            for name in QUANTITIES
        }
        for label in LABELS
    }

    payload = {
        "scenario": SCENARIO,
        "seeds": list(SEEDS),
        "labels": list(LABELS),
        "runs": per_run,
        "pooled": pooled,
        "by_label": by_label,
        "timestamp_resolution": resolutions,
        "quantities": list(QUANTITIES),
    }
    (OUT_ROOT / "summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    fieldnames = ["run", "order", "label", "seed", "request_id", "planned_service_ms"] + list(QUANTITIES)
    with (OUT_ROOT / "fidelity.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for record in records:
            writer.writerow({
                key: (round(value, 4) if isinstance(value, float) else value)
                for key, value in record.items()
            })

    def _fmt(value: Optional[float], digits: int = 3) -> str:
        return "—" if value is None else f"{value:.{digits}f}"

    lines: List[str] = []
    lines.append("# E3b-3 实盘框架时间保真度（2026-12-23）")
    lines.append("")
    lines.append("预注册见 `PREREG_v2.md` §E3b-3；脚本 `benchmark/experiments_aging_fidelity.py`。")
    lines.append("只读观察，不修改生产代码；4 次运行，未做任何选择性重跑。")
    lines.append("")
    lines.append("## 一、运行")
    lines.append("")
    lines.append("| 全局序号 | 条件 | 种子 | 请求/送达 | 峰值并发 | 通知缺失/重复 | 选择调用次数 | 墙钟 s | response_mean |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in per_run:
        lines.append(
            f"| {item['order']} | {item['label']} | {item['seed']} | "
            f"{item['delivered']}/{item['requests']} | {item['peak_concurrency']} | "
            f"{item['notify_missing']}/{item['notify_duplicate']} | {item['selection_calls']} | "
            f"{_fmt((item['wall_ms'] or 0) / 1000.0, 2)} | {_fmt(item['response_mean'])} |"
        )
    lines.append("")
    lines.append("## 二、时间戳分辨率（P1-D）")
    lines.append("")
    lines.append("| 运行 | 事件数 | 不同 ts 数 | ts 为 1 ms 整数倍的比例 | 最小相邻间隔 s | 中位相邻间隔 s |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in resolutions:
        lines.append(
            f"| {item['run']} | {item['events']} | {item['distinct_ts']} | "
            f"{_fmt(item['integer_ms_share'], 6)} | {_fmt(item['min_gap_s'], 6)} | "
            f"{_fmt(item['median_gap_s'], 6)} |"
        )
    lines.append("")
    lines.append("## 三、逐测量量（4 次运行合并，n = 请求数）")
    lines.append("")
    lines.append("| 测量量 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name in QUANTITIES:
        stats = pooled[name]
        lines.append(
            f"| {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
            f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | {_fmt(stats['max'])} |"
        )
    lines.append("")
    lines.append("## 四、分条件中位数")
    lines.append("")
    lines.append("| 测量量 | " + " | ".join(LABELS) + " |")
    lines.append("| --- | " + " | ".join("---" for _ in LABELS) + " |")
    for name in QUANTITIES:
        cells = [_fmt(by_label[label][name]["median"]) for label in LABELS]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## 五、判据")
    lines.append("")
    overshoot = pooled["sleep_overshoot_ms"]
    collector = pooled["collector_delay_ms"]
    sched = pooled["sched_wait_ms"]
    p1a = (overshoot["median"] or 0.0) >= 1.0 or (overshoot["p95"] or 0.0) >= 10.0
    p1b = (collector["median"] or 0.0) > 0.0 and (collector["p95"] or 0.0) > 1.0
    p1c = (sched["median"] or 0.0) >= 1.0
    lines.append(
        f"- **P1-A（服务保真）**：`sleep_overshoot_ms` 中位 {_fmt(overshoot['median'])} ms、"
        f"p95 {_fmt(overshoot['p95'])} ms → "
        f"{'实盘服务时间系统性偏离计划值' if p1a else '服务时间在实盘可视为计划值'}。"
    )
    lines.append(
        f"- **P1-B（等待基准）**：`collector_delay_ms` 中位 {_fmt(collector['median'])} ms、"
        f"p95 {_fmt(collector['p95'])} ms → "
        f"{'策略等待基准系统性晚于指标排队起点' if p1b else 'δ_c 视为 0'}。"
    )
    lines.append(
        f"- **P1-C（派发延迟）**：`sched_wait_ms` 中位 {_fmt(sched['median'])} ms、"
        f"p95 {_fmt(sched['p95'])} ms → "
        f"{'E3c 的「派发即执行」是乐观假设' if p1c else '派发延迟可忽略'}。"
    )
    min_gap = min(
        (item["min_gap_s"] for item in resolutions if item["min_gap_s"] is not None),
        default=None,
    )
    lines.append(
        f"- **P1-D（量化下限）**：全部运行中相邻不同 `ts` 的最小间隔 "
        f"{_fmt(min_gap, 6)} s → 实盘单请求时间分辨率下限约 "
        f"{_fmt((min_gap or 0.0) * 1000.0, 3)} ms；小于该下限的单请求差异在实盘不可观测。"
    )
    lines.append("")
    (OUT_ROOT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[fidelity] records={len(records)} runs={len(per_run)}")
    for name in QUANTITIES:
        stats = pooled[name]
        print(f"[fidelity] {name}: median={stats['median']} p95={stats['p95']} n={stats['n']}")
    print(f"[fidelity] wrote {OUT_ROOT / 'summary.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
