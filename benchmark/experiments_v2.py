"""v2 核心实验批量驱动：多种子重跑机制消融、策略对比、组成敏感性与多步任务。

每个作业都把一次完整实验放到临时目录，抽取 summary.json / requests.csv 的关键
指标后立刻清理原始 events，结果追加到 docs-4v4/results-v2/raw/mock_runs.csv。
支持断点续跑：已在 CSV 中的作业键会跳过。
"""

import argparse
import csv
import json
import shutil
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from benchmark.metrics import _percentile
from benchmark.runner import run_experiment

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/raw/mock_runs.csv")
DEFAULT_TMP = Path(".v2_tmp_runs")

POLICIES = (
    ("fifo", "fifo", "sliding"),
    ("shortest", "shortest", "sliding"),
    ("hrrn", "hrrn", "sliding"),
    ("aging_shortest", "aging_shortest", "sliding"),
    ("mlfq", "mlfq", "sliding"),
    ("oracle_shortest", "shortest", "oracle"),
)
SENSITIVITY_POLICIES = tuple(
    item for item in POLICIES if item[0] not in ("oracle_shortest",)
)
MECHANISMS = (
    ("original", "original", None, 1.0),
    ("notify", "notify", None, 1.0),
    ("batched", "batched", None, 1.0),
    ("bounded_fifo", "bounded", "fifo", 1.0),
)


def _jobs(experiment: str) -> Iterable[Dict[str, Any]]:
    if experiment == "mech":
        for config in ("v2_continuous_steady", "v2_continuous_overload"):
            for label, kind, selection, _batch_scale in MECHANISMS:
                for seed in range(10):
                    yield {
                        "experiment": "mechanism",
                        "config": config,
                        "variant": label,
                        "scheduler_kind": kind,
                        "selection_policy": selection or "fifo",
                        "predictor_mode": "sliding",
                        "seed": seed,
                    }
    elif experiment == "multi":
        config = "v2_continuous_multi_step"
        for label, kind, selection, _batch_scale in MECHANISMS:
            for seed in range(5):
                yield {
                    "experiment": "multi_step",
                    "config": config,
                    "variant": label,
                    "scheduler_kind": kind,
                    "selection_policy": selection or "fifo",
                    "predictor_mode": "sliding",
                    "seed": seed,
                }
    elif experiment == "policies":
        for config in ("v2_continuous_steady", "v2_continuous_overload"):
            for label, selection, predictor_mode in POLICIES:
                for seed in range(10):
                    yield {
                        "experiment": "policies",
                        "config": config,
                        "variant": label,
                        "scheduler_kind": "bounded",
                        "selection_policy": selection,
                        "predictor_mode": predictor_mode,
                        "seed": seed,
                    }
    elif experiment == "sensitivity":
        for config in ("v2_continuous_short_heavy", "v2_continuous_long_heavy"):
            for label, selection, predictor_mode in SENSITIVITY_POLICIES:
                for seed in range(5):
                    yield {
                        "experiment": "sensitivity",
                        "config": config,
                        "variant": label,
                        "scheduler_kind": "bounded",
                        "selection_policy": selection,
                        "predictor_mode": predictor_mode,
                        "seed": seed,
                    }
    else:
        raise ValueError(f"unknown experiment: {experiment}")


def job_key(job: Dict[str, Any]) -> str:
    return (
        f"{job['experiment']}/{job['config']}/{job['variant']}"
        f"/{job['scheduler_kind']}/{job['selection_policy']}"
        f"/{job['predictor_mode']}/seed{job['seed']}"
    )


def _columns() -> List[str]:
    base = [
        "key", "experiment", "config", "variant", "scheduler_kind",
        "selection_policy", "predictor_mode", "seed",
        "requests", "delivered", "successful_requests", "failed_requests",
        "success_rate", "error_rate", "rate_429",
        "throughput_rps", "goodput_rps", "total_completion_ms",
        "peak_concurrency", "notify_missing", "notify_duplicate",
        "jain_slowdown", "jain_response",
        "long_p99_queue_wait_ms", "long_max_queue_wait_ms",
        "wall_ms",
    ]
    metrics = (
        "response_ms", "queue_wait_ms", "service_ms", "slowdown",
        "notify_lag_ms", "batch_wait_ms", "sched_wait_ms",
        "pred_abs_error_ms", "pred_error_ms",
    )
    for metric in metrics:
        for stat in ("mean", "p50", "p90", "p95", "p99", "max"):
            base.append(f"{metric}_{stat}")
    base.extend([
        "long_response_mean", "long_response_p95", "long_queue_wait_mean",
        "long_queue_wait_p95", "long_queue_wait_p99",
        "task_response_mean", "task_response_p95",
        "pred_measured_mae_mean", "pred_measured_bias_mean",
        "pred_measured_abs_p95",
    ])
    return base


def _extract(job: Dict[str, Any], out_root: Path) -> Dict[str, Any]:
    summary = json.loads((out_root / "summary.json").read_text(encoding="utf-8"))
    overview = summary["combined"]["overview"]
    groups = summary["combined"]["groups"]
    all_metrics = groups["all"]["metrics"]
    long_metrics = groups.get("service:long", {}).get("metrics", {})
    tasks = groups.get("tasks", {}).get("task_response_ms", {})

    row: Dict[str, Any] = {
        "key": job_key(job),
        "experiment": job["experiment"],
        "config": job["config"],
        "variant": job["variant"],
        "scheduler_kind": job["scheduler_kind"],
        "selection_policy": job["selection_policy"],
        "predictor_mode": job["predictor_mode"],
        "seed": job["seed"],
        "requests": overview.get("requests"),
        "delivered": overview.get("delivered"),
        "successful_requests": overview.get("successful_requests"),
        "failed_requests": overview.get("failed_requests"),
        "success_rate": overview.get("success_rate"),
        "error_rate": overview.get("error_rate"),
        "rate_429": overview.get("rate_429"),
        "throughput_rps": overview.get("throughput_rps"),
        "goodput_rps": overview.get("goodput_rps"),
        "total_completion_ms": overview.get("total_completion_ms"),
        "peak_concurrency": overview.get("peak_concurrency"),
        "notify_missing": overview.get("notify_missing"),
        "notify_duplicate": overview.get("notify_duplicate"),
        "jain_slowdown": overview.get("jain_slowdown"),
        "jain_response": overview.get("jain_response"),
        "long_p99_queue_wait_ms": overview.get("long_p99_queue_wait_ms"),
        "long_max_queue_wait_ms": overview.get("long_max_queue_wait_ms"),
    }

    for metric in (
        "response_ms", "queue_wait_ms", "service_ms", "slowdown",
        "notify_lag_ms", "batch_wait_ms", "sched_wait_ms",
        "pred_abs_error_ms", "pred_error_ms",
    ):
        stats = all_metrics.get(metric, {})
        for stat in ("mean", "p50", "p90", "p95", "p99", "max"):
            row[f"{metric}_{stat}"] = stats.get(stat)

    row["long_response_mean"] = long_metrics.get("response_ms", {}).get("mean")
    row["long_response_p95"] = long_metrics.get("response_ms", {}).get("p95")
    row["long_queue_wait_mean"] = long_metrics.get("queue_wait_ms", {}).get("mean")
    row["long_queue_wait_p95"] = long_metrics.get("queue_wait_ms", {}).get("p95")
    row["long_queue_wait_p99"] = long_metrics.get("queue_wait_ms", {}).get("p99")
    row["task_response_mean"] = tasks.get("mean")
    row["task_response_p95"] = tasks.get("p95")

    measured_abs: List[float] = []
    measured_signed: List[float] = []
    with (out_root / "requests.csv").open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            predicted = record.get("predicted_ms")
            planned = record.get("planned_service_ms")
            if predicted in (None, "") or planned in (None, ""):
                continue
            diff = float(predicted) - float(planned)
            measured_signed.append(diff)
            measured_abs.append(abs(diff))
    row["pred_measured_mae_mean"] = round(statistics.fmean(measured_abs), 3) if measured_abs else None
    row["pred_measured_bias_mean"] = round(statistics.fmean(measured_signed), 3) if measured_signed else None
    row["pred_measured_abs_p95"] = round(_percentile(measured_abs, 0.95), 3) if measured_abs else None
    return row


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--experiments",
        default="mech,policies,sensitivity,multi",
        help="逗号分隔：mech,policies,sensitivity,multi",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--tmp", type=Path, default=DEFAULT_TMP)
    parser.add_argument("--seeds", type=int, default=None, help="只跑前 N 个种子")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 个待跑作业")
    parser.add_argument("--force", action="store_true", help="忽略已有结果重跑")
    args = parser.parse_args(argv)

    columns = _columns()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if args.out.exists() and not args.force:
        with args.out.open(encoding="utf-8", newline="") as fh:
            for record in csv.DictReader(fh):
                done.add(record["key"])

    jobs: List[Dict[str, Any]] = []
    for experiment in [item.strip() for item in args.experiments.split(",") if item.strip()]:
        for job in _jobs(experiment):
            if args.seeds is not None and job["seed"] >= args.seeds:
                continue
            if job_key(job) in done:
                continue
            jobs.append(job)
    if args.limit is not None:
        jobs = jobs[: args.limit]
    print(f"[v2] pending jobs={len(jobs)} output={args.out}", flush=True)

    mode = "a" if args.out.exists() and not args.force else "w"
    args.tmp.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with args.out.open(mode, encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=columns, extrasaction="ignore")
        if mode == "w":
            writer.writeheader()
        for index, job in enumerate(jobs, 1):
            out_root = args.tmp / "current"
            if out_root.exists():
                shutil.rmtree(out_root)
            t0 = time.time()
            print(
                f"[v2] {index}/{len(jobs)} {job['experiment']} {job['config']} "
                f"{job['variant']} seed={job['seed']}",
                flush=True,
            )
            try:
                run_experiment(
                    config_path=str(CONFIG_DIR / f"{job['config']}.yaml"),
                    out_root=str(out_root),
                    scheduler_kind=job["scheduler_kind"],
                    selection_policy=job["selection_policy"],
                    predictor_mode=job["predictor_mode"],
                    repeats=1,
                    seed=job["seed"],
                    do_analyze=True,
                )
                row = _extract(job, out_root)
                row["wall_ms"] = round((time.time() - t0) * 1000.0, 1)
                writer.writerow(row)
                target.flush()
                print(
                    f"[v2]   response_mean={row['response_ms_mean']} "
                    f"p95={row['response_ms_p95']} goodput={row['goodput_rps']} "
                    f"elapsed={time.time() - t0:.1f}s total={time.time() - started:.0f}s",
                    flush=True,
                )
            finally:
                if out_root.exists():
                    shutil.rmtree(out_root, ignore_errors=True)
    if args.tmp.exists():
        shutil.rmtree(args.tmp, ignore_errors=True)
    print(f"[v2] done jobs={len(jobs)} elapsed={time.time() - started:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
