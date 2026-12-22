"""策略 × 信息质量实验（E2）。

在同一份场景与种子上，把选择策略与估计器交叉，量化"预测准确度 → 策略收益"的关系。
估计器包括零信息基线（全局均值）、现有滑动均值、离线标定线性模型、计划服务时间加
对数正态噪声（σ 越大信息越少）与 oracle。同一场景同一种子下所有组合共用一份
scenario，保证服务时间逐请求一致。

输出：
  docs-4v4/results-v2/info/raw_runs.csv      每个作业一行的汇总
  docs-4v4/results-v2/info/requests.csv      逐请求明细（带作业标签）
  docs-4v4/results-v2/info/info_summary.csv  按 (场景, 策略, 估计器) 聚合的均值与 CI
  docs-4v4/results-v2/info/info_paired.csv   相对同种子 fifo 的配对差与 CI
"""

import argparse
import csv
import json
import math
import shutil
from pathlib import Path
from statistics import fmean, stdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .aggregate_v2 import T_CRITICAL
from .metrics import analyze
from .predictors import fit_calibration
from .runner import run_once
from .scenario import generate, load_config

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/info")
DEFAULT_TMP = Path(".v3_tmp_runs")
DEFAULT_SCENARIOS = ["v2_continuous_steady", "v2_continuous_overload"]
POLICIES = ["shortest", "hrrn"]
NOISE_SIGMAS = [0.3, 0.6, 1.0]
CALIBRATION_SEED_OFFSET = 1000

RUN_COLUMNS = [
    "key", "scenario", "seed", "policy", "predictor", "predictor_mode", "sigma",
    "response_mean", "response_p50", "response_p95", "response_p99",
    "queue_mean", "queue_p95", "service_mean",
    "goodput_rps", "total_completion_ms", "peak_concurrency",
    "jain_slowdown", "jain_response", "long_p99_queue_wait_ms",
    "pred_n", "pred_mae", "pred_bias", "pred_abs_p95", "pred_spearman",
    "delivered", "requests", "notify_missing", "notify_duplicate",
]

REQUEST_COLUMNS = [
    "key", "scenario", "seed", "policy", "predictor",
    "request_id", "prompt_tokens", "max_tokens", "planned_service_ms",
    "predicted_ms", "service_ms", "queue_wait_ms", "response_ms", "slowdown",
]

SUMMARY_METRICS = [
    "response_mean", "response_p95", "response_p99", "queue_mean", "queue_p95",
    "service_mean", "goodput_rps", "total_completion_ms", "jain_slowdown",
    "jain_response", "long_p99_queue_wait_ms", "pred_mae", "pred_bias",
    "pred_spearman",
]
PAIRED_METRICS = [
    "response_mean", "response_p95", "response_p99", "queue_mean",
    "long_p99_queue_wait_ms", "jain_slowdown", "jain_response",
    "total_completion_ms", "goodput_rps",
]


def _predictor_jobs(seed: int, calibration: Dict[str, Any]) -> List[Tuple[str, str, Dict[str, Any]]]:
    """返回 (标签, 模式, 参数) 列表。"""
    jobs: List[Tuple[str, str, Dict[str, Any]]] = [
        ("global_mean", "global_mean", {}),
        ("sliding", "sliding", {}),
        ("calibrated", "calibrated", {"calibration": calibration}),
    ]
    for sigma in NOISE_SIGMAS:
        jobs.append((f"noisy_{sigma}", "noisy_service", {"sigma": sigma, "seed": seed}))
    jobs.append(("oracle", "oracle", {}))
    return jobs


def _ranks(values: Sequence[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position
        while end + 1 < len(order) and values[order[end + 1]] == values[order[position]]:
            end += 1
        average = (position + end) / 2.0 + 1.0
        for index in range(position, end + 1):
            ranks[order[index]] = average
        position = end + 1
    return ranks


def _spearman(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    if len(xs) < 3:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mean_x, mean_y = fmean(rx), fmean(ry)
    numerator = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry))
    denominator = math.sqrt(
        sum((a - mean_x) ** 2 for a in rx) * sum((b - mean_y) ** 2 for b in ry)
    )
    return round(numerator / denominator, 4) if denominator > 0 else None


def _prediction_accuracy(requests_csv: Path) -> Dict[str, Any]:
    predicted: List[float] = []
    service: List[float] = []
    with requests_csv.open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            if record.get("predicted_ms") in (None, "") or record.get("service_ms") in (None, ""):
                continue
            predicted.append(float(record["predicted_ms"]))
            service.append(float(record["service_ms"]))
    if not predicted:
        return {"pred_n": 0, "pred_mae": None, "pred_bias": None,
                "pred_abs_p95": None, "pred_spearman": None}
    errors = [p - s for p, s in zip(predicted, service)]
    absolute = sorted(abs(value) for value in errors)
    index = max(0, min(len(absolute) - 1, math.ceil(0.95 * len(absolute)) - 1))
    return {
        "pred_n": len(predicted),
        "pred_mae": round(fmean(absolute), 3),
        "pred_bias": round(fmean(errors), 3),
        "pred_abs_p95": round(absolute[index], 3),
        "pred_spearman": _spearman(predicted, service),
    }


def _run_job(
    job_dir: Path,
    rows: List[Dict[str, Any]],
    config: Dict[str, Any],
    policy: str,
    predictor_mode: str,
    predictor_params: Dict[str, Any],
    cold_start_ms: float = 500.0,
) -> Dict[str, Any]:
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    with (job_dir / "scenario.jsonl").open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    run_once(
        rows=rows,
        out_dir=job_dir,
        batch_interval=float(config.get("batch_interval", 0.1)),
        max_concurrency=int(config.get("max_concurrency", 4)),
        selection_policy=policy,
        predictor_mode=predictor_mode,
        predictor_params=predictor_params,
        cold_start_ms=cold_start_ms,
        scheduler_kind="bounded",
    )
    summary = analyze(str(job_dir))
    combined = summary["combined"]
    overview = combined["overview"]
    metrics = combined["groups"]["all"]["metrics"]
    accuracy = _prediction_accuracy(job_dir / "requests.csv")
    return {
        "overview": overview,
        "metrics": metrics,
        "accuracy": accuracy,
    }


def _extract_row(
    key: str,
    scenario: str,
    seed: int,
    policy: str,
    label: str,
    predictor_mode: str,
    params: Dict[str, Any],
    result: Dict[str, Any],
) -> Dict[str, Any]:
    overview = result["overview"]
    metrics = result["metrics"]
    row = {
        "key": key,
        "scenario": scenario,
        "seed": seed,
        "policy": policy,
        "predictor": label,
        "predictor_mode": predictor_mode,
        "sigma": params.get("sigma", ""),
        "response_mean": metrics["response_ms"]["mean"],
        "response_p50": metrics["response_ms"]["p50"],
        "response_p95": metrics["response_ms"]["p95"],
        "response_p99": metrics["response_ms"]["p99"],
        "queue_mean": metrics["queue_wait_ms"]["mean"],
        "queue_p95": metrics["queue_wait_ms"]["p95"],
        "service_mean": metrics["service_ms"]["mean"],
        "goodput_rps": overview["goodput_rps"],
        "total_completion_ms": overview["total_completion_ms"],
        "peak_concurrency": overview["peak_concurrency"],
        "jain_slowdown": overview["jain_slowdown"],
        "jain_response": overview["jain_response"],
        "long_p99_queue_wait_ms": overview["long_p99_queue_wait_ms"],
        "delivered": overview["delivered"],
        "requests": overview["requests"],
        "notify_missing": overview["notify_missing"],
        "notify_duplicate": overview["notify_duplicate"],
    }
    row.update(result["accuracy"])
    return row


def _append_requests(out_csv: Path, key: str, meta: Dict[str, Any], requests_csv: Path) -> None:
    exists = out_csv.exists()
    with requests_csv.open(encoding="utf-8", newline="") as source, out_csv.open(
        "a", encoding="utf-8", newline=""
    ) as target:
        reader = csv.DictReader(source)
        writer = csv.DictWriter(target, fieldnames=REQUEST_COLUMNS, extrasaction="ignore")
        if not exists:
            writer.writeheader()
        for record in reader:
            payload = {name: record.get(name, "") for name in REQUEST_COLUMNS}
            payload.update(meta)
            payload["key"] = key
            writer.writerow(payload)


def _ci(values: Sequence[float]) -> Tuple[float, float, float]:
    n = len(values)
    mean = fmean(values)
    if n < 2:
        return mean, mean, mean
    critical = T_CRITICAL.get(n - 1, 1.96)
    half = critical * stdev(values) / math.sqrt(n)
    return mean, mean - half, mean + half


def aggregate(out_root: Path) -> None:
    raw_csv = out_root / "raw_runs.csv"
    with raw_csv.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        print("[info] 没有可聚合的结果")
        return

    grouped: Dict[Tuple[str, str, str], List[Dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault((row["scenario"], row["policy"], row["predictor"]), []).append(row)

    with (out_root / "info_summary.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["scenario", "policy", "predictor", "n_seeds", "metric", "mean", "ci_low", "ci_high"])
        for (scenario, policy, predictor), items in sorted(grouped.items()):
            for metric in SUMMARY_METRICS:
                values = [float(item[metric]) for item in items if item.get(metric) not in (None, "")]
                if not values:
                    continue
                mean, low, high = _ci(values)
                writer.writerow([scenario, policy, predictor, len(values), metric,
                                 round(mean, 3), round(low, 3), round(high, 3)])

    reference: Dict[Tuple[str, str], Dict[str, str]] = {}
    for row in rows:
        if row["policy"] == "fifo":
            reference[(row["scenario"], row["seed"])] = row

    paired: Dict[Tuple[str, str, str], List[Dict[str, str]]] = {}
    for row in rows:
        if row["policy"] == "fifo":
            continue
        base = reference.get((row["scenario"], row["seed"]))
        if base is None:
            continue
        paired.setdefault((row["scenario"], row["policy"], row["predictor"]), []).append(
            {"row": row, "base": base}
        )

    with (out_root / "info_paired.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["scenario", "policy", "predictor", "n_seeds", "metric",
                         "mean_diff", "ci_low", "ci_high", "base_mean", "ratio"])
        for (scenario, policy, predictor), items in sorted(paired.items()):
            for metric in PAIRED_METRICS:
                diffs = []
                bases = []
                for item in items:
                    value = item["row"].get(metric)
                    base_value = item["base"].get(metric)
                    if value in (None, "") or base_value in (None, ""):
                        continue
                    diffs.append(float(value) - float(base_value))
                    bases.append(float(base_value))
                if not diffs:
                    continue
                mean, low, high = _ci(diffs)
                base_mean = fmean(bases)
                ratio = round((base_mean + mean) / base_mean, 4) if base_mean else ""
                writer.writerow([scenario, policy, predictor, len(diffs), metric,
                                 round(mean, 3), round(low, 3), round(high, 3),
                                 round(base_mean, 3), ratio])
    print(f"[info] aggregated {len(rows)} runs -> {out_root}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", nargs="*", default=DEFAULT_SCENARIOS)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--tmp", type=Path, default=DEFAULT_TMP)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--aggregate-only", action="store_true")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    if args.aggregate_only:
        aggregate(args.out)
        return 0

    raw_csv = args.out / "raw_runs.csv"
    requests_csv = args.out / "requests.csv"
    done = set()
    if raw_csv.exists() and not args.force:
        with raw_csv.open(encoding="utf-8", newline="") as fh:
            done = {record["key"] for record in csv.DictReader(fh)}
    elif args.force:
        for path in (raw_csv, requests_csv):
            if path.exists():
                path.unlink()

    for scenario in args.scenarios:
        base_config = load_config(str(CONFIG_DIR / f"{scenario}.yaml"))
        for seed in range(args.seeds):
            config = dict(base_config)
            config["seed"] = seed
            rows = generate(config)

            calibration_config = dict(base_config)
            calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
            calibration = fit_calibration(generate(calibration_config))

            jobs: List[Tuple[str, str, str, Dict[str, Any]]] = [
                ("fifo", "global_mean", "global_mean", {})
            ]
            for policy in POLICIES:
                for label, mode, params in _predictor_jobs(seed, calibration):
                    jobs.append((policy, label, mode, params))

            for policy, label, mode, params in jobs:
                key = f"{scenario}/{policy}/{label}/seed{seed}"
                if key in done:
                    continue
                job_dir = args.tmp / scenario / f"{policy}_{label}_seed{seed}"
                result = _run_job(job_dir, rows, config, policy, mode, params)
                row = _extract_row(key, scenario, seed, policy, label, mode, params, result)
                write_header = not raw_csv.exists()
                with raw_csv.open("a", encoding="utf-8", newline="") as fh:
                    writer = csv.DictWriter(fh, fieldnames=RUN_COLUMNS, extrasaction="ignore")
                    if write_header:
                        writer.writeheader()
                    writer.writerow(row)
                _append_requests(
                    requests_csv,
                    key,
                    {"scenario": scenario, "seed": seed, "policy": policy, "predictor": label},
                    job_dir / "requests.csv",
                )
                print(
                    f"[info] {key} response_mean={row['response_mean']} "
                    f"p95={row['response_p95']} mae={row['pred_mae']}",
                    flush=True,
                )
                shutil.rmtree(job_dir, ignore_errors=True)

    aggregate(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
