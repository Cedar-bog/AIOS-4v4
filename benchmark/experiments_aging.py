"""E3：老化阈值与比值阈值扫描（合成负载，验证性）。

v2 的 `aging_shortest` 用固定 5 s 等待阈值，而合成 v2 负载的平均服务时间只有
200 ms 量级、排队通常远小于 5 s，阈值可能从未触发，使"老化"名不副实。这里做两件事：

1. 扫描绝对阈值 θ ∈ {0.25, 1, 5} s，记录每个条件下的最大排队时长——若 max 排队 < θ，
   老化规则在数学上不可能触发（决策时的等待不会超过该请求最终的排队时长）；
2. 扫描无量纲的比值阈值 k（等待/预计耗时），k=0 等价 HRRN、k→∞ 等价最短优先，
   用来检验"阈值应当按预计耗时的比例而不是绝对秒数来设"。

除常规指标外，还从 requests.csv + scenario.jsonl 计算越位指标：晚到却先派发的
请求对数、被越位的请求数、单请求最多被越位次数。

输出：
  docs-4v4/results-v2/aging/raw_runs.csv
  docs-4v4/results-v2/aging/aging_summary.csv
  docs-4v4/results-v2/aging/aging_paired.csv
"""

import argparse
import csv
import json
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
DEFAULT_OUT = Path("docs-4v4/results-v2/aging")
DEFAULT_TMP = Path(".v3_tmp_aging")
DEFAULT_SCENARIOS = ["v2_continuous_overload"]
CALIBRATION_SEED_OFFSET = 1000

CONDITIONS: List[Tuple[str, str, Dict[str, Any]]] = [
    ("fifo", "fifo", {}),
    ("shortest", "shortest", {}),
    ("hrrn", "hrrn", {}),
    ("aging_0.25", "aging_shortest", {"max_wait_seconds": 0.25}),
    ("aging_1.0", "aging_shortest", {"max_wait_seconds": 1.0}),
    ("aging_5.0", "aging_shortest", {"max_wait_seconds": 5.0}),
    ("ratio_0", "ratio_threshold", {"k": 0.0}),
    ("ratio_0.5", "ratio_threshold", {"k": 0.5}),
    ("ratio_1", "ratio_threshold", {"k": 1.0}),
    ("ratio_2", "ratio_threshold", {"k": 2.0}),
    ("ratio_4", "ratio_threshold", {"k": 4.0}),
    ("ratio_inf", "ratio_threshold", {"k": 1e9}),
]

RUN_COLUMNS = [
    "key", "scenario", "seed", "label", "policy", "selection_params", "predictor",
    "response_mean", "response_p50", "response_p95", "response_p99",
    "queue_mean", "queue_p95", "queue_max",
    "long_p99_queue_wait_ms", "jain_slowdown", "jain_response",
    "goodput_rps", "total_completion_ms", "peak_concurrency",
    "pred_mae", "pred_bias", "pred_spearman",
    "overtake_pairs", "overtaken_requests", "max_overtaken",
    "delivered", "requests", "notify_missing", "notify_duplicate",
]

SUMMARY_METRICS = [
    "response_mean", "response_p95", "response_p99", "queue_mean", "queue_p95",
    "queue_max", "long_p99_queue_wait_ms", "jain_slowdown", "jain_response",
    "goodput_rps", "pred_mae", "overtake_pairs", "overtaken_requests", "max_overtaken",
]
PAIRED_METRICS = [
    "response_mean", "response_p95", "response_p99", "queue_mean",
    "long_p99_queue_wait_ms", "jain_slowdown", "jain_response", "goodput_rps",
    "overtake_pairs", "max_overtaken",
]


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
    denominator = (
        sum((a - mean_x) ** 2 for a in rx) * sum((b - mean_y) ** 2 for b in ry)
    ) ** 0.5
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
        return {"pred_mae": None, "pred_bias": None, "pred_spearman": None}
    errors = [p - s for p, s in zip(predicted, service)]
    return {
        "pred_mae": round(fmean(abs(value) for value in errors), 3),
        "pred_bias": round(fmean(errors), 3),
        "pred_spearman": _spearman(predicted, service),
    }


def _overtaking(job_dir: Path) -> Dict[str, Any]:
    """晚到先派发的越位统计。派发时刻用 到达偏移 + 排队时长 近似。"""
    arrival: Dict[str, float] = {}
    with (job_dir / "scenario.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("arrival_offset_ms") is not None:
                arrival[row["request_id"]] = float(row["arrival_offset_ms"])
    records: List[Tuple[str, float, float]] = []
    with (job_dir / "requests.csv").open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            request_id = record["request_id"]
            if request_id not in arrival or record.get("queue_wait_ms") in (None, ""):
                continue
            records.append(
                (request_id, arrival[request_id], arrival[request_id] + float(record["queue_wait_ms"]))
            )
    records.sort(key=lambda item: item[1])
    pairs = 0
    overtaken = 0
    max_overtaken = 0
    for index, (_, arrive_i, dispatch_i) in enumerate(records):
        count = 0
        for _, arrive_j, dispatch_j in records[index + 1:]:
            if arrive_j > arrive_i and dispatch_j < dispatch_i:
                count += 1
        if count:
            pairs += count
            overtaken += 1
            max_overtaken = max(max_overtaken, count)
    return {
        "overtake_pairs": pairs,
        "overtaken_requests": overtaken,
        "max_overtaken": max_overtaken,
    }


def _run_job(
    job_dir: Path,
    rows: List[Dict[str, Any]],
    config: Dict[str, Any],
    policy: str,
    selection_params: Dict[str, Any],
    calibration: Dict[str, Any],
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
        predictor_mode="calibrated",
        predictor_params={"calibration": calibration},
        selection_params=selection_params,
        scheduler_kind="bounded",
    )
    summary = analyze(str(job_dir))
    combined = summary["combined"]
    overview = combined["overview"]
    metrics = combined["groups"]["all"]["metrics"]
    return {
        "overview": overview,
        "metrics": metrics,
        "accuracy": _prediction_accuracy(job_dir / "requests.csv"),
        "overtaking": _overtaking(job_dir),
    }


def _extract_row(
    key: str,
    scenario: str,
    seed: int,
    label: str,
    policy: str,
    selection_params: Dict[str, Any],
    result: Dict[str, Any],
) -> Dict[str, Any]:
    overview = result["overview"]
    metrics = result["metrics"]
    row = {
        "key": key,
        "scenario": scenario,
        "seed": seed,
        "label": label,
        "policy": policy,
        "selection_params": json.dumps(selection_params, ensure_ascii=False, sort_keys=True),
        "predictor": "calibrated",
        "response_mean": metrics["response_ms"]["mean"],
        "response_p50": metrics["response_ms"]["p50"],
        "response_p95": metrics["response_ms"]["p95"],
        "response_p99": metrics["response_ms"]["p99"],
        "queue_mean": metrics["queue_wait_ms"]["mean"],
        "queue_p95": metrics["queue_wait_ms"]["p95"],
        "queue_max": metrics["queue_wait_ms"]["max"],
        "long_p99_queue_wait_ms": overview["long_p99_queue_wait_ms"],
        "jain_slowdown": overview["jain_slowdown"],
        "jain_response": overview["jain_response"],
        "goodput_rps": overview["goodput_rps"],
        "total_completion_ms": overview["total_completion_ms"],
        "peak_concurrency": overview["peak_concurrency"],
        "delivered": overview["delivered"],
        "requests": overview["requests"],
        "notify_missing": overview["notify_missing"],
        "notify_duplicate": overview["notify_duplicate"],
    }
    row.update(result["accuracy"])
    row.update(result["overtaking"])
    return row


def _ci(values: Sequence[float]) -> Tuple[float, float, float]:
    n = len(values)
    mean = fmean(values)
    if n < 2:
        return mean, mean, mean
    half = T_CRITICAL.get(n - 1, 1.96) * stdev(values) / (n ** 0.5)
    return mean, mean - half, mean + half


def aggregate(out_root: Path) -> None:
    raw_csv = out_root / "raw_runs.csv"
    with raw_csv.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        print("[aging] 没有可聚合的结果")
        return

    grouped: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault((row["scenario"], row["label"]), []).append(row)

    with (out_root / "aging_summary.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["scenario", "label", "policy", "n_seeds", "metric", "mean", "ci_low", "ci_high"])
        for (scenario, label), items in sorted(grouped.items()):
            for metric in SUMMARY_METRICS:
                values = [float(item[metric]) for item in items if item.get(metric) not in (None, "")]
                if not values:
                    continue
                mean, low, high = _ci(values)
                writer.writerow([scenario, label, items[0]["policy"], len(values), metric,
                                 round(mean, 3), round(low, 3), round(high, 3)])

    reference: Dict[Tuple[str, str], Dict[str, str]] = {}
    for row in rows:
        if row["label"] == "fifo":
            reference[(row["scenario"], row["seed"])] = row

    paired: Dict[Tuple[str, str], List[Dict[str, str]]] = {}
    for row in rows:
        if row["label"] == "fifo":
            continue
        base = reference.get((row["scenario"], row["seed"]))
        if base is None:
            continue
        paired.setdefault((row["scenario"], row["label"]), []).append({"row": row, "base": base})

    with (out_root / "aging_paired.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["scenario", "label", "n_seeds", "metric", "mean_diff", "ci_low", "ci_high",
                         "base_mean", "ratio"])
        for (scenario, label), items in sorted(paired.items()):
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
                writer.writerow([scenario, label, len(diffs), metric, round(mean, 3),
                                 round(low, 3), round(high, 3), round(base_mean, 3), ratio])
    print(f"[aging] aggregated {len(rows)} runs -> {out_root}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", nargs="*", default=DEFAULT_SCENARIOS)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--tmp", type=Path, default=DEFAULT_TMP)
    parser.add_argument("--conditions", nargs="*", default=[item[0] for item in CONDITIONS])
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--aggregate-only", action="store_true")
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    if args.aggregate_only:
        aggregate(args.out)
        return 0

    raw_csv = args.out / "raw_runs.csv"
    done = set()
    if raw_csv.exists() and not args.force:
        with raw_csv.open(encoding="utf-8", newline="") as fh:
            done = {record["key"] for record in csv.DictReader(fh)}
    elif args.force and raw_csv.exists():
        raw_csv.unlink()

    selected = [item for item in CONDITIONS if item[0] in args.conditions]
    if not selected:
        print("[aging] 没有匹配的条件。")
        return 2

    for scenario in args.scenarios:
        base_config = load_config(str(CONFIG_DIR / f"{scenario}.yaml"))
        for seed in range(args.seeds):
            config = dict(base_config)
            config["seed"] = seed
            rows = generate(config)

            calibration_config = dict(base_config)
            calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
            calibration = fit_calibration(generate(calibration_config))

            for label, policy, selection_params in selected:
                key = f"{scenario}/{label}/seed{seed}"
                if key in done:
                    continue
                job_dir = args.tmp / scenario / f"{label}_seed{seed}"
                result = _run_job(job_dir, rows, config, policy, selection_params, calibration)
                row = _extract_row(key, scenario, seed, label, policy, selection_params, result)
                write_header = not raw_csv.exists()
                with raw_csv.open("a", encoding="utf-8", newline="") as fh:
                    writer = csv.DictWriter(fh, fieldnames=RUN_COLUMNS, extrasaction="ignore")
                    if write_header:
                        writer.writeheader()
                    writer.writerow(row)
                print(
                    f"[aging] {key} response_mean={row['response_mean']} "
                    f"p95={row['response_p95']} long_p99_queue={row['long_p99_queue_wait_ms']} "
                    f"queue_max={row['queue_max']} overtake_pairs={row['overtake_pairs']}",
                    flush=True,
                )
                shutil.rmtree(job_dir, ignore_errors=True)

    aggregate(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
