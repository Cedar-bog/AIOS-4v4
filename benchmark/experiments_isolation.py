"""E8b 进程隔离对照 + 同种子重复方差（预注册见 docs-4v4/results-v2/PREREG_v2.md §E8b）。

E1（`benchmark.experiments_v2`）在**同一个进程**里顺序跑完 270 个作业，每个 (变体, 种子) 只有
一次运行；E8（`benchmark.experiments_hires`）每个作业一个独立子进程并额外开启双时钟仪器。
H8.10 因此失败：同一配置同一种子的 `response_ms_mean` 最大偏差 48%。E8b 走与 E1 **完全相同**
的代码路径（`benchmark.runner`），只改两点——每次运行一个独立子进程、不设置 `BENCH_HIRES`，
并把每个 (变体, 种子) 重复 3 次，从而把"进程隔离 / 运行间方差"与"仪器扰动"分开。

    python -m benchmark.experiments_isolation                 # 4 变体 × 种子 0-4 × 3 次
    python -m benchmark.experiments_isolation --aggregate-only
"""

import argparse
import csv
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from statistics import fmean, variance
from typing import Any, Dict, List, Optional, Sequence

CONFIG = "v2_continuous_steady"
CONFIG_PATH = Path("benchmark/configs") / f"{CONFIG}.yaml"
DEFAULT_OUT = Path("docs-4v4/results-v2/isolation")
E1_CSV = Path("docs-4v4/results-v2/raw/mock_runs.csv")
E8_JSON = Path("docs-4v4/results-v2/hires/hires_summary.json")

# 与 E1 的 MECHANISMS 逐字对应
VARIANTS: Dict[str, Dict[str, str]] = {
    "original": {"scheduler": "original", "selection": "fifo", "predictor": "sliding"},
    "notify": {"scheduler": "notify", "selection": "fifo", "predictor": "sliding"},
    "batched": {"scheduler": "batched", "selection": "fifo", "predictor": "sliding"},
    "bounded_fifo": {"scheduler": "bounded", "selection": "fifo", "predictor": "sliding"},
}

METRIC_STATS = (
    ("response_ms", "mean"),
    ("response_ms", "p50"),
    ("response_ms", "p95"),
    ("response_ms", "p99"),
    ("response_ms", "max"),
    ("queue_wait_ms", "mean"),
    ("service_ms", "mean"),
    ("notify_lag_ms", "p50"),
    ("sched_wait_ms", "p50"),
    ("batch_wait_ms", "p50"),
)
OVERVIEW_KEYS = (
    "requests", "delivered", "successful_requests", "success_rate",
    "peak_concurrency", "total_completion_ms", "jain_slowdown", "jain_response",
)
E1_COLUMNS = {
    "response_mean": "response_ms_mean",
    "response_p95": "response_ms_p95",
    "queue_mean": "queue_wait_ms_mean",
    "service_mean": "service_ms_mean",
    "notify_lag_p50": "notify_lag_ms_p50",
    "sched_wait_p50": "sched_wait_ms_p50",
    "batch_wait_p50": "batch_wait_ms_p50",
    "jain_slowdown": "jain_slowdown",
    "peak_concurrency": "peak_concurrency",
    "total_completion_ms": "total_completion_ms",
}
# 逐格复算的指标 → 单次运行 payload 里的字段名
CELL_METRIC_COLUMNS = {
    "notify_lag_p50": "notify_lag_ms_p50",
    "sched_wait_p50": "sched_wait_ms_p50",
    "batch_wait_p50": "batch_wait_ms_p50",
    "service_mean": "service_ms_mean",
    "queue_mean": "queue_wait_ms_mean",
    "peak_concurrency": "peak_concurrency",
    "jain_slowdown": "jain_slowdown",
}
REPO_ROOT = Path(__file__).resolve().parent.parent


def _float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extract(run_dir: Path) -> Dict[str, Any]:
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    overview = summary["combined"]["overview"]
    metrics = summary["combined"]["groups"]["all"]["metrics"]
    row: Dict[str, Any] = {key: overview.get(key) for key in OVERVIEW_KEYS}
    for metric, stat in METRIC_STATS:
        row[f"{metric}_{stat}"] = metrics.get(metric, {}).get(stat)
    return row


def _run_one(variant: str, seed: int, repeat: int, out_root: Path) -> Dict[str, Any]:
    spec = VARIANTS[variant]
    run_dir = out_root / variant / f"seed{seed}" / f"rep{repeat}"
    marker = run_dir / "isolation_run.json"
    if marker.exists():
        return json.loads(marker.read_text(encoding="utf-8"))

    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env.pop("BENCH_HIRES", None)
    command = [
        sys.executable, "-m", "benchmark.runner",
        "--config", str(CONFIG_PATH),
        "--out", str(run_dir),
        "--scheduler", spec["scheduler"],
        "--selection-policy", spec["selection"],
        "--predictor-mode", spec["predictor"],
        "--seed", str(seed),
    ]
    started = time.time()
    with (run_dir / "stdout.log").open("w", encoding="utf-8") as log:
        completed = subprocess.run(
            command, cwd=str(REPO_ROOT), env=env, stdout=log, stderr=subprocess.STDOUT
        )
    elapsed_ms = round((time.time() - started) * 1000.0, 1)

    payload: Dict[str, Any] = {
        "variant": variant,
        "seed": seed,
        "repeat": repeat,
        "returncode": completed.returncode,
        "elapsed_ms": elapsed_ms,
    }
    if completed.returncode == 0 and (run_dir / "summary.json").exists():
        payload.update(_extract(run_dir))
    else:
        payload["error"] = f"returncode={completed.returncode}"
    marker.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def _e1_reference() -> Dict[str, Dict[str, Any]]:
    reference: Dict[str, Dict[str, Any]] = {}
    with E1_CSV.open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            if record.get("experiment") != "mechanism" or record.get("config") != CONFIG:
                continue
            key = f"{record['variant']}/seed{record['seed']}"
            reference[key] = {name: _float(record.get(column)) for name, column in E1_COLUMNS.items()}
    return reference


def _e8_reference() -> Dict[str, Dict[str, Any]]:
    if not E8_JSON.exists():
        return {}
    data = json.loads(E8_JSON.read_text(encoding="utf-8"))
    reference: Dict[str, Dict[str, Any]] = {}
    for run in data.get("per_run", []):
        metrics = run.get("ms_metrics", {})
        reference[f"{run['variant']}/seed{run['seed']}"] = {
            "response_mean": metrics.get("response_mean"),
            "response_p95": metrics.get("response_p95"),
            "queue_mean": metrics.get("queue_mean"),
            "service_mean": metrics.get("service_mean"),
            "notify_lag_p50": metrics.get("notify_lag_p50"),
            "sched_wait_p50": metrics.get("sched_wait_p50"),
            "batch_wait_p50": metrics.get("batch_wait_p50"),
            "jain_slowdown": metrics.get("jain_slowdown"),
            "peak_concurrency": metrics.get("peak_concurrency"),
            "total_completion_ms": metrics.get("total_completion_ms"),
        }
    return reference


def _dev(value: Optional[float], base: Optional[float]) -> Optional[float]:
    """相对偏差；两者皆 0 记 0，只有基准为 0 时记 None（不可比）。"""
    if value is None or base is None:
        return None
    if base == 0.0:
        return 0.0 if value == 0.0 else None
    return (value - base) / base


def _median(values: Sequence[Optional[float]]) -> Optional[float]:
    items = sorted(value for value in values if value is not None)
    if not items:
        return None
    return round(items[len(items) // 2], 4)


def aggregate(runs: List[Dict[str, Any]], out_root: Path) -> Dict[str, Any]:
    e1 = _e1_reference()
    e8 = _e8_reference()

    cells: Dict[str, Dict[int, List[Dict[str, Any]]]] = {}
    for run in runs:
        if run.get("returncode") != 0:
            continue
        cells.setdefault(run["variant"], {}).setdefault(int(run["seed"]), []).append(run)

    cell_rows: List[Dict[str, Any]] = []
    per_variant: Dict[str, Any] = {}
    for variant in VARIANTS:
        variant_cells: List[Dict[str, Any]] = []
        for seed in sorted(cells.get(variant, {})):
            entries = cells[variant][seed]
            values = [_float(item.get("response_ms_mean")) for item in entries]
            values = [value for value in values if value is not None]
            if not values:
                continue
            key = f"{variant}/seed{seed}"
            cell_mean = fmean(values)
            cell_var = variance(values) if len(values) > 1 else 0.0
            row: Dict[str, Any] = {
                "variant": variant,
                "seed": seed,
                "repeats": len(values),
                "response_mean_values": [round(value, 3) for value in values],
                "response_mean_cell": round(cell_mean, 3),
                "response_mean_min": round(min(values), 3),
                "response_mean_max": round(max(values), 3),
                "response_mean_range": round(max(values) - min(values), 3),
                "response_mean_sd": round(math.sqrt(cell_var), 3),
                "response_mean_cv": round(math.sqrt(cell_var) / cell_mean, 4) if cell_mean else None,
                "e1_response_mean": e1.get(key, {}).get("response_mean"),
                "e8_response_mean": e8.get(key, {}).get("response_mean"),
            }
            row["dev_e1"] = _dev(cell_mean, row["e1_response_mean"])
            row["dev_e8"] = _dev(cell_mean, row["e8_response_mean"])
            row["e1_in_range"] = (
                bool(row["e1_response_mean"] is not None
                     and row["response_mean_min"] <= row["e1_response_mean"] <= row["response_mean_max"])
            )
            with_e1 = list(values)
            if row["e1_response_mean"] is not None:
                with_e1.append(row["e1_response_mean"])
            row["runs_with_e1"] = len(with_e1)
            row["spread_with_e1_range"] = round(max(with_e1) - min(with_e1), 3)
            row["spread_with_e1_range_rel"] = (
                round((max(with_e1) - min(with_e1)) / fmean(with_e1), 4) if with_e1 else None
            )
            for name, column in CELL_METRIC_COLUMNS.items():
                cell_values = [_float(item.get(column)) for item in entries]
                cell_values = [value for value in cell_values if value is not None]
                if not cell_values:
                    continue
                row[f"{name}_cell"] = round(fmean(cell_values), 4)
                row[f"{name}_e1"] = e1.get(key, {}).get(name)
                row[f"{name}_dev_e1"] = _dev(row[f"{name}_cell"], row[f"{name}_e1"])
            cell_rows.append(row)
            variant_cells.append(row)

        if not variant_cells:
            continue
        cell_means = [row["response_mean_cell"] for row in variant_cells]
        cell_vars = [row["response_mean_sd"] ** 2 for row in variant_cells]
        pooled_sd = math.sqrt(fmean(cell_vars)) if cell_vars else 0.0
        pooled_mean = fmean(cell_means)
        per_variant[variant] = {
            "cells": len(variant_cells),
            "runs": sum(row["repeats"] for row in variant_cells),
            "pooled_mean_response": round(pooled_mean, 3),
            "pooled_within_cell_sd": round(pooled_sd, 3),
            "pooled_within_cell_cv": round(pooled_sd / pooled_mean, 4) if pooled_mean else None,
            "max_cell_range": round(max(row["response_mean_range"] for row in variant_cells), 3),
            "max_cell_cv": round(max((row["response_mean_cv"] or 0.0) for row in variant_cells), 4),
            "dev_e1_abs_max": round(max((abs(row["dev_e1"]) for row in variant_cells
                                         if row["dev_e1"] is not None), default=0.0), 4),
            "dev_e8_abs_max": round(max((abs(row["dev_e8"]) for row in variant_cells
                                         if row["dev_e8"] is not None), default=0.0), 4),
            "e1_in_range_cells": sum(1 for row in variant_cells if row["e1_in_range"]),
            "max_spread_with_e1_range_rel": round(max(
                (row["spread_with_e1_range_rel"] for row in variant_cells
                 if row["spread_with_e1_range_rel"] is not None), default=0.0), 4),
        }

    def _cells(variant: str) -> List[Dict[str, Any]]:
        return [row for row in cell_rows if row["variant"] == variant]

    capped = _cells("batched") + _cells("bounded_fifo")
    uncapped = _cells("original") + _cells("notify")

    h8_12_devs = [abs(row["dev_e1"]) for row in capped if row["dev_e1"] is not None]
    h8_13_cv = {
        variant: per_variant.get(variant, {}).get("pooled_within_cell_cv")
        for variant in ("original", "notify")
    }
    h8_15_rows: List[Dict[str, Any]] = []
    for row in _cells("original"):
        h8_15_rows.append({
            "metric": "original.notify_lag_p50", "seed": row["seed"],
            "cell": row.get("notify_lag_p50_cell"), "e1": row.get("notify_lag_p50_e1"),
            "dev": row.get("notify_lag_p50_dev_e1"),
        })
    for row in _cells("bounded_fifo"):
        for metric in ("sched_wait_p50", "batch_wait_p50"):
            h8_15_rows.append({
                "metric": f"bounded_fifo.{metric}", "seed": row["seed"],
                "cell": row.get(f"{metric}_cell"), "e1": row.get(f"{metric}_e1"),
                "dev": row.get(f"{metric}_dev_e1"),
            })
    h8_15_devs = [abs(item["dev"]) for item in h8_15_rows if item["dev"] is not None]
    h8_16_devs = [abs(row["dev_e8"]) for row in cell_rows if row["dev_e8"] is not None]

    verdicts = {
        "H8.12": {
            "criterion": "batched/bounded_fifo 每格均值与 E1 偏差 ≤ 10%",
            "max_abs_dev": round(max(h8_12_devs), 4) if h8_12_devs else None,
            "cells": len(h8_12_devs),
            "pass": bool(h8_12_devs and max(h8_12_devs) <= 0.10),
        },
        "H8.13": {
            "criterion": "original/notify 池化组内 cv ≥ 10% → H8.10 判据对单次运行不可满足",
            "pooled_within_cell_cv": h8_13_cv,
            "pass": bool(all((value or 0.0) >= 0.10 for value in h8_13_cv.values())),
        },
        "H8.14": {
            "criterion": "E1 值落在 E8b 同格 [min,max] 的格数比例（描述性）",
            "cells": len(cell_rows),
            "e1_in_range_cells": sum(1 for row in cell_rows if row["e1_in_range"]),
            "pass": None,
        },
        "H8.15": {
            "criterion": "original.notify_lag_p50 / bounded_fifo.sched_wait_p50 / batch_wait_p50 与 E1 偏差 ≤ 10%",
            "max_abs_dev": round(max(h8_15_devs), 4) if h8_15_devs else None,
            "rows": len(h8_15_devs),
            "incomparable": sum(1 for item in h8_15_rows if item["dev"] is None),
            "pass": bool(h8_15_devs and max(h8_15_devs) <= 0.10),
        },
        "H8.16": {
            "criterion": "E8（开仪器）与 E8b（关仪器）逐格偏差（探索性）",
            "max_abs_dev": round(max(h8_16_devs), 4) if h8_16_devs else None,
            "median_abs_dev": (
                round(sorted(h8_16_devs)[len(h8_16_devs) // 2], 4) if h8_16_devs else None
            ),
            "pass": None,
        },
        "E8b_post_hoc": {
            "criterion": "探索性（运行后补充，非预注册假设）：同格全部运行（E8b 3 次 + E1 1 次）"
                         "的极差占均值比例，用于说明单次运行的可复现性；不设通过线",
            "uncapped_max_range_rel": max(
                (row["spread_with_e1_range_rel"] for row in uncapped
                 if row["spread_with_e1_range_rel"] is not None), default=None),
            "capped_max_range_rel": max(
                (row["spread_with_e1_range_rel"] for row in capped
                 if row["spread_with_e1_range_rel"] is not None), default=None),
            "uncapped_median_range_rel": _median(
                [row["spread_with_e1_range_rel"] for row in uncapped]),
            "capped_median_range_rel": _median(
                [row["spread_with_e1_range_rel"] for row in capped]),
            "pass": None,
        },
    }

    payload = {
        "config": CONFIG,
        "variants": list(VARIANTS),
        "runs_total": len(runs),
        "runs_failed": sum(1 for run in runs if run.get("returncode") != 0),
        "per_variant": per_variant,
        "verdicts": verdicts,
        "cells": cell_rows,
        "h8_15_rows": h8_15_rows,
    }

    fieldnames = ["variant", "seed", "repeat", "returncode", "elapsed_ms"]
    fieldnames += [f"{metric}_{stat}" for metric, stat in METRIC_STATS]
    fieldnames += list(OVERVIEW_KEYS)
    with (out_root / "isolation_runs.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for run in runs:
            writer.writerow({name: run.get(name, "") for name in fieldnames})
    (out_root / "isolation_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _write_markdown(payload, out_root)
    return payload


def _write_markdown(payload: Dict[str, Any], out_root: Path) -> None:
    lines: List[str] = []
    lines.append(f"# E8b 进程隔离与同种子重复方差（{payload['config']}）")
    lines.append("")
    lines.append(
        f"运行 {payload['runs_total']} 次，失败 {payload['runs_failed']} 次；"
        "代码路径与 E1 相同（`benchmark.runner`），差别为独立子进程 + 不开 `BENCH_HIRES`。"
    )
    lines.append("")
    lines.append("## 组内（同样子 3 次）方差")
    lines.append("")
    lines.append("| 变体 | 格数 | 运行数 | 池化均值 ms | 池化组内 sd | 池化组内 cv | 最大格内极差 | 与 E1 最大偏差 | 与 E8 最大偏差 | E1 落在区间内 | 含 E1 的最大极差占比 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for variant, row in payload["per_variant"].items():
        lines.append(
            f"| {variant} | {row['cells']} | {row['runs']} | {row['pooled_mean_response']} | "
            f"{row['pooled_within_cell_sd']} | {row['pooled_within_cell_cv']} | "
            f"{row['max_cell_range']} | {row['dev_e1_abs_max']} | {row['dev_e8_abs_max']} | "
            f"{row['e1_in_range_cells']}/{row['cells']} | {row['max_spread_with_e1_range_rel']} |"
        )
    lines.append("")
    lines.append("## 逐格 response_ms_mean")
    lines.append("")
    lines.append("| 变体 | 种子 | 3 次取值 | 格均值 | E1 | 偏差 | E8 | 偏差 | E1 在区间内 | 含 E1 极差占比 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in payload["cells"]:
        values = " / ".join(f"{value:.1f}" for value in row["response_mean_values"])
        dev_e1 = f"{row['dev_e1']:+.4f}" if row["dev_e1"] is not None else "n/a"
        dev_e8 = f"{row['dev_e8']:+.4f}" if row["dev_e8"] is not None else "n/a"
        lines.append(
            f"| {row['variant']} | {row['seed']} | {values} | {row['response_mean_cell']} | "
            f"{row['e1_response_mean']} | {dev_e1} | {row['e8_response_mean']} | {dev_e8} | "
            f"{'是' if row['e1_in_range'] else '否'} | {row['spread_with_e1_range_rel']} |"
        )
    lines.append("")
    lines.append("## 判定")
    lines.append("")
    for name, verdict in payload["verdicts"].items():
        lines.append(f"- **{name}** pass={verdict['pass']} — {verdict['criterion']}")
        detail = {key: value for key, value in verdict.items()
                  if key not in ("criterion", "pass")}
        lines.append(f"  - {json.dumps(detail, ensure_ascii=False)}")
    lines.append("")
    lines.append("## H8.15 明细（机制数复现）")
    lines.append("")
    lines.append("| 指标 | 种子 | E8b 格均值 | E1 | 偏差 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for item in payload["h8_15_rows"]:
        dev = f"{item['dev']:+.4f}" if item["dev"] is not None else "不可比"
        lines.append(
            f"| {item['metric']} | {item['seed']} | {item['cell']} | {item['e1']} | {dev} |"
        )
    lines.append("")
    (out_root / "isolation_summary.md").write_text("\n".join(lines), encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", default=",".join(VARIANTS))
    parser.add_argument("--seeds", default="0,1,2,3,4")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--aggregate-only", action="store_true")
    args = parser.parse_args(argv)

    variants = [item.strip() for item in args.variants.split(",") if item.strip()]
    seeds = [int(item) for item in args.seeds.split(",") if item.strip()]
    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)

    runs: List[Dict[str, Any]] = []
    if not args.aggregate_only:
        jobs = [(variant, seed, repeat)
                for variant in variants for seed in seeds for repeat in range(args.repeats)]
        for index, (variant, seed, repeat) in enumerate(jobs, 1):
            payload = _run_one(variant, seed, repeat, out_root)
            runs.append(payload)
            print(
                f"[iso] {index}/{len(jobs)} {variant} seed{seed} rep{repeat} "
                f"rc={payload['returncode']} response_mean={payload.get('response_ms_mean')} "
                f"elapsed={payload['elapsed_ms'] / 1000:.1f}s",
                flush=True,
            )
    else:
        for path in sorted(out_root.glob("*/seed*/rep*/isolation_run.json")):
            runs.append(json.loads(path.read_text(encoding="utf-8")))

    payload = aggregate(runs, out_root)
    print(f"[iso] aggregated {len(runs)} runs -> {out_root}")
    for name, verdict in payload["verdicts"].items():
        print(f"[iso] {name}: pass={verdict['pass']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
