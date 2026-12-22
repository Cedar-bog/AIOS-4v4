"""E8 驱动：按 (变体, 种子) 用独立子进程跑高分辨率双时钟实验，然后汇总与判定。

    python -m benchmark.experiments_hires

每个 (变体, 种子) 单独起一个子进程（`python -m benchmark.hires ...`），避免线程池与 GC
状态跨运行残留；子进程带 `BENCH_HIRES=1`。预注册与阈值见
docs-4v4/results-v2/PREREG_v2.md §E8，判定逻辑写在本文件里，运行前固定。
"""

import argparse
import csv
import json
import math
import os
import subprocess
import sys
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any, Dict, List, Optional, Sequence

from .hires import LATTICE_WIDTH_MS, SCENARIO, SEGMENTS, VARIANTS
from .metrics import jain_index

DEFAULT_OUT = Path("docs-4v4/results-v2/hires")
E1_RAW = Path("docs-4v4/results-v2/raw/mock_runs.csv")
SEGMENT_NAMES = [name for name, _, _ in SEGMENTS]
NON_ORIGINAL = ["notify", "batched", "bounded_fifo", "bounded_hrrn_calibrated"]


def _quantile(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))]


def _dist(values: Sequence[float]) -> Dict[str, Any]:
    clean = sorted(float(value) for value in values)
    if not clean:
        return {"n": 0}
    return {
        "n": len(clean),
        "mean": round(fmean(clean), 4),
        "sd": round(pstdev(clean), 4) if len(clean) > 1 else 0.0,
        "min": round(clean[0], 4),
        "p50": round(_quantile(clean, 0.5), 4),
        "p90": round(_quantile(clean, 0.9), 4),
        "p95": round(_quantile(clean, 0.95), 4),
        "p99": round(_quantile(clean, 0.99), 4),
        "max": round(clean[-1], 4),
        "zero_count": sum(1 for value in clean if value == 0.0),
        "positive_ratio": round(sum(1 for value in clean if value > 0) / len(clean), 4),
    }


def _pool_instrument(run_dirs: List[Path]) -> Dict[str, Any]:
    """跨运行合并 g = ts_hr - ts，重算全局最小值与铺展范围。"""
    gaps: List[float] = []
    for run_dir in run_dirs:
        path = run_dir / "events.jsonl"
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                record = json.loads(line)
                gaps.append((float(record["ts_hr"]) - float(record["ts"])) * 1000.0)
    if not gaps:
        return {"records": 0}
    gaps.sort()
    g_min = gaps[0]
    spread = [value - g_min for value in gaps]
    anomalous = sum(1 for value in spread if value > LATTICE_WIDTH_MS)
    return {
        "records": len(gaps),
        "g_min_ms": round(g_min, 4),
        "spread_min_ms": round(spread[0], 4),
        "spread_p50_ms": round(_quantile(spread, 0.5), 4),
        "spread_p95_ms": round(_quantile(spread, 0.95), 4),
        "spread_max_ms": round(spread[-1], 4),
        "below_minus1": sum(1 for value in spread if value < -1.0),
        "above_16_7": sum(1 for value in spread if value > 16.7),
        "anomalous_records": anomalous,
        "anomalous_record_ratio": round(anomalous / len(gaps), 5),
        "lattice_width_ms": LATTICE_WIDTH_MS,
    }


def _read_segments(run_dir: Path) -> List[Dict[str, str]]:
    with (run_dir / "hires_segments.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _e1_reference() -> Dict[str, float]:
    reference: Dict[str, float] = {}
    if not E1_RAW.exists():
        return reference
    with E1_RAW.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("experiment") != "mechanism" or row.get("config") != SCENARIO:
                continue
            reference[f"{row['variant']}/seed{row['seed']}"] = float(row["response_ms_mean"])
    return reference


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variants", nargs="*", default=sorted(VARIANTS))
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--aggregate-only", action="store_true")
    args = parser.parse_args(argv)

    out_root = Path(args.out)
    out_root.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, BENCH_HIRES="1", PYTHONUTF8="1")

    failures: List[Dict[str, Any]] = []
    run_dirs: List[Path] = []
    for variant in args.variants:
        for seed in range(args.seeds):
            run_dir = out_root / variant / f"seed{seed}"
            run_dirs.append(run_dir)
            if args.aggregate_only:
                continue
            command = [
                sys.executable, "-m", "benchmark.hires",
                "--variant", variant, "--seed", str(seed), "--out", str(run_dir),
            ]
            print(f"[hires] run {variant} seed{seed}", flush=True)
            completed = subprocess.run(
                command, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
            run_dir.mkdir(parents=True, exist_ok=True)
            with (run_dir / "stdout.log").open("w", encoding="utf-8") as fh:
                fh.write(completed.stdout or "")
                fh.write("\n--- stderr ---\n")
                fh.write(completed.stderr or "")
            if completed.returncode != 0:
                failures.append({"variant": variant, "seed": seed, "returncode": completed.returncode})
                print(f"[hires] FAILED {variant} seed{seed} rc={completed.returncode}", flush=True)

    # ---- 汇总 ----
    per_variant_rows: Dict[str, List[Dict[str, str]]] = {}
    per_run: List[Dict[str, Any]] = []
    for run_dir in run_dirs:
        meta_path = run_dir / "hires_run.json"
        if not meta_path.exists():
            continue
        with meta_path.open(encoding="utf-8") as fh:
            per_run.append(json.load(fh))
        variant = run_dir.parent.name
        per_variant_rows.setdefault(variant, []).extend(_read_segments(run_dir))

    with (out_root / "hires_segments.csv").open("w", encoding="utf-8", newline="") as fh:
        fieldnames: List[str] = []
        for run_dir in run_dirs:
            path = run_dir / "hires_segments.csv"
            if path.exists():
                with path.open(encoding="utf-8", newline="") as source:
                    fieldnames = next(csv.reader(source))
                break
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for variant in sorted(per_variant_rows):
            for row in per_variant_rows[variant]:
                writer.writerow(row)

    pooled: Dict[str, Any] = {}
    for variant, rows in sorted(per_variant_rows.items()):
        segments: Dict[str, Any] = {}
        clean_rows = [row for row in rows if row.get("anomalous") == "0"]
        for name in SEGMENT_NAMES:
            hr_values = [float(row[f"{name}_hr_ms"]) for row in rows if row.get(f"{name}_hr_ms") not in ("", None)]
            ms_values = [float(row[f"{name}_ms"]) for row in rows if row.get(f"{name}_ms") not in ("", None)]
            clean_values = [
                float(row[f"{name}_hr_ms"]) for row in clean_rows
                if row.get(f"{name}_hr_ms") not in ("", None)
            ]
            segments[name] = {
                "hr_ms": _dist(hr_values),
                "hr_ms_clean": _dist(clean_values),
                "ms": _dist(ms_values),
            }
        residuals = [
            abs(float(row["identity_residual_ms"]))
            for row in rows if row.get("identity_residual_ms") not in ("", None)
        ]
        complete = [row for row in rows if row.get("complete") == "1"]
        hidden_hr = [
            float(row["enqueue_gap_hr_ms"]) + float(row["notify_lag_hr_ms"]) + float(row["wakeup_gap_hr_ms"])
            for row in complete if row.get("wakeup_gap_hr_ms") not in ("", None)
        ]
        hidden_ms = [
            float(row["enqueue_gap_ms"]) + float(row["notify_lag_ms"]) + float(row["wakeup_gap_ms"])
            for row in complete if row.get("wakeup_gap_ms") not in ("", None)
        ]
        service_err = [
            float(row["service_ms"]) - float(row["service_hr_ms"])
            for row in complete if row.get("service_hr_ms") not in ("", None)
        ]
        response_err = [
            float(row["response_ms"]) - float(row["response_hr_ms"])
            for row in complete if row.get("response_hr_ms") not in ("", None)
        ]
        pooled[variant] = {
            "requests": len(rows),
            "complete": len(complete),
            "anomalous_requests": sum(1 for row in rows if row.get("anomalous") == "1"),
            "jain": {
                "slowdown_ms": jain_index([
                    float(row["slowdown_ms"]) for row in rows if row.get("slowdown_ms") not in ("", None)
                ]),
                "slowdown_hr": jain_index([
                    float(row["slowdown_hr"]) for row in rows if row.get("slowdown_hr") not in ("", None)
                ]),
            },
            "segments": segments,
            "hidden_hr_ms": _dist(hidden_hr),
            "hidden_ms": _dist(hidden_ms),
            "identity": {
                "n": len(residuals),
                "max_abs_residual_ms": round(max(residuals), 6) if residuals else None,
                "within_0_05_ratio": (
                    round(sum(1 for value in residuals if value <= 0.05) / len(residuals), 4)
                    if residuals else None
                ),
                "response_ge_service_ratio": (
                    round(
                        sum(1 for row in complete
                            if float(row["response_hr_ms"]) >= float(row["service_hr_ms"])) / len(complete),
                        4,
                    ) if complete else None
                ),
            },
            "service_err_ms": dict(
                _dist(service_err),
                within_16_ratio=(
                    round(sum(1 for value in service_err if abs(value) <= 16.0) / len(service_err), 4)
                    if service_err else None
                ),
            ),
            "response_err_ms": dict(
                _dist(response_err),
                within_16_ratio=(
                    round(sum(1 for value in response_err if abs(value) <= 16.0) / len(response_err), 4)
                    if response_err else None
                ),
            ),
        }

    instrument = _pool_instrument([run_dir for run_dir in run_dirs if (run_dir / "events.jsonl").exists()])
    quiet = [run.get("quiet_control", {}) for run in per_run]
    quiet_after = [run.get("quiet_control_after", {}) for run in per_run]
    quiet_p99 = [value["p99_us"] for value in quiet + quiet_after if "p99_us" in value]

    # ---- 判定（阈值来自 PREREG_v2.md §E8，运行前固定） ----
    def seg(variant: str, name: str, field: str = "p50") -> Optional[float]:
        return pooled.get(variant, {}).get("segments", {}).get(name, {}).get("hr_ms", {}).get(field)

    original_notify = seg("original", "notify_lag")
    original_ms = pooled.get("original", {}).get("segments", {}).get("notify_lag", {}).get("ms", {}).get("p50")
    original_agree = None
    if "original" in per_variant_rows:
        rows = [row for row in per_variant_rows["original"] if row.get("notify_lag_hr_ms") not in ("", None)]
        if rows:
            agree = sum(
                1 for row in rows
                if abs(float(row["notify_lag_ms"]) - float(row["notify_lag_hr_ms"])) <= 16.0
            )
            original_agree = round(agree / len(rows), 4)

    verdicts: Dict[str, Any] = {
        "H8.0": {
            "original_notify_lag_hr_p50_ms": original_notify,
            "original_notify_lag_ms_p50": original_ms,
            "clock_agreement_ratio": original_agree,
            "pass": bool(
                original_notify is not None and original_notify >= 100.0
                and original_agree is not None and original_agree >= 0.99
            ),
        },
        "H8.1": {
            "bounded_fifo_sched_wait_hr_p50_ms": seg("bounded_fifo", "sched_wait"),
            "pass": bool(seg("bounded_fifo", "sched_wait") is not None and seg("bounded_fifo", "sched_wait") <= 1.0),
        },
        "H8.2": {
            "enqueue_gap_hr_p50_ms": {variant: seg(variant, "enqueue_gap") for variant in sorted(pooled)},
            "pass": bool(pooled) and all(
                seg(variant, "enqueue_gap") is not None and seg(variant, "enqueue_gap") <= 0.5
                for variant in pooled
            ),
        },
        "H8.3": {
            "notify_lag_hr_p50_ms": {variant: seg(variant, "notify_lag") for variant in NON_ORIGINAL if variant in pooled},
            "pass": all(
                seg(variant, "notify_lag") is not None and seg(variant, "notify_lag") <= 1.0
                for variant in NON_ORIGINAL if variant in pooled
            ) and any(variant in pooled for variant in NON_ORIGINAL),
        },
        "H8.4": {
            "wakeup_gap_hr_p50_ms": {variant: seg(variant, "wakeup_gap") for variant in sorted(pooled)},
            "wakeup_gap_hr_p95_ms": {variant: seg(variant, "wakeup_gap", "p95") for variant in sorted(pooled)},
            "pass": all(
                seg(variant, "wakeup_gap") is not None and seg(variant, "wakeup_gap") <= 1.0
                for variant in NON_ORIGINAL if variant in pooled
            ) and any(variant in pooled for variant in NON_ORIGINAL),
        },
        "H8.5": {
            "identity_within_0_05_ratio": {
                variant: payload["identity"]["within_0_05_ratio"] for variant, payload in sorted(pooled.items())
            },
            "max_abs_residual_ms": {
                variant: payload["identity"]["max_abs_residual_ms"] for variant, payload in sorted(pooled.items())
            },
            "response_ge_service_ratio": {
                variant: payload["identity"]["response_ge_service_ratio"] for variant, payload in sorted(pooled.items())
            },
            "pass": bool(pooled) and all(
                payload["identity"]["within_0_05_ratio"] is not None
                and payload["identity"]["within_0_05_ratio"] >= 0.99
                and payload["identity"]["response_ge_service_ratio"] == 1.0
                for payload in pooled.values()
            ),
        },
        "H8.6": {
            "g_min_ms": instrument.get("g_min_ms"),
            "note": "纪元差 E + δ，不是仪器延迟；原判据（≤0.1 ms）作废，见 PREREG 更正",
            "pass": None,
        },
        "H8.6b": {
            "per_run_width_ms": [
                run.get("paired_clock_width", {}).get("width_ms") for run in per_run
            ],
            "max_width_ms": max(
                (run.get("paired_clock_width", {}).get("width_ms") or 0.0) for run in per_run
            ) if per_run else None,
            "bound_ms": round(LATTICE_WIDTH_MS + 0.05, 4),
            "pass": bool(per_run) and all(
                (run.get("paired_clock_width", {}).get("width_ms") or 1e9) <= LATTICE_WIDTH_MS + 0.05
                for run in per_run
            ),
        },
        "H8.7": {
            "instrument": instrument,
            "pass": bool(
                instrument.get("records")
                and instrument["below_minus1"] == 0
                and instrument["above_16_7"] == 0
                and instrument["spread_p95_ms"] is not None
                and instrument["spread_p95_ms"] >= 12.0
            ),
        },
        "H8.8": {
            "service_err_sd_ms": {
                variant: payload["service_err_ms"].get("sd") for variant, payload in sorted(pooled.items())
            },
            "service_err_within_16_ratio": {
                variant: payload["service_err_ms"].get("within_16_ratio") for variant, payload in sorted(pooled.items())
            },
            "pass": bool(pooled) and all(
                payload["service_err_ms"].get("sd") is not None
                and 5.0 <= payload["service_err_ms"]["sd"] <= 8.0
                and (payload["service_err_ms"].get("within_16_ratio") or 0) >= 0.995
                for payload in pooled.values()
            ),
        },
        "H8.9": {
            "predict_cost_hr_ms": {
                variant: pooled[variant]["segments"]["predict_cost"]["hr_ms"]
                for variant in sorted(pooled)
                if pooled[variant]["segments"]["predict_cost"]["hr_ms"].get("n")
            },
            "pass": None,
        },
        "H8.11": {
            "jain_slowdown_ms": {
                variant: payload["jain"]["slowdown_ms"] for variant, payload in sorted(pooled.items())
            },
            "jain_slowdown_hr": {
                variant: payload["jain"]["slowdown_hr"] for variant, payload in sorted(pooled.items())
            },
            "delta_ms_minus_hr": {
                variant: (
                    round(payload["jain"]["slowdown_ms"] - payload["jain"]["slowdown_hr"], 4)
                    if payload["jain"]["slowdown_ms"] is not None and payload["jain"]["slowdown_hr"] is not None
                    else None
                )
                for variant, payload in sorted(pooled.items())
            },
            "per_run_delta": [
                run.get("jain", {}).get("delta_ms_minus_hr") for run in per_run
            ],
            "pass": None,
        },
    }

    # H8.10 无扰动检验：与 E1 同变体同种子的 response_ms_mean 相差 ≤ 10%
    reference = _e1_reference()
    perturbation: List[Dict[str, Any]] = []
    for run in per_run:
        key = f"{run['variant']}/seed{run['seed']}"
        base = reference.get(key)
        if base is None:
            continue
        value = run["ms_metrics"]["response_mean"]
        perturbation.append({
            "key": key,
            "e8_response_mean": value,
            "e1_response_mean": base,
            "ratio": round(value / base, 4) if base else None,
        })
    verdicts["H8.10"] = {
        "compared": len(perturbation),
        "max_abs_dev": round(max((abs(item["ratio"] - 1.0) for item in perturbation), default=0.0), 4),
        "rows": perturbation,
        "pass": bool(perturbation) and all(abs(item["ratio"] - 1.0) <= 0.10 for item in perturbation),
    }

    verdicts["quiet_control"] = {
        "p99_us_max": round(max(quiet_p99), 3) if quiet_p99 else None,
        "pass": bool(quiet_p99) and max(quiet_p99) <= 1000.0,
    }

    summary = {
        "scenario": SCENARIO,
        "variants": sorted(pooled),
        "seeds": args.seeds,
        "failures": failures,
        "instrument": instrument,
        "pooled": pooled,
        "verdicts": verdicts,
        "per_run": per_run,
    }
    with (out_root / "hires_summary.json").open("w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    lines: List[str] = []
    lines.append("# E8 高分辨率双时钟开销量测结果\n")
    lines.append(f"- 场景：`{SCENARIO}`（180 任务，ρ=0.85，C=8，batch_interval=0.1）")
    lines.append(f"- 变体：{', '.join(sorted(pooled))}；种子 0–{args.seeds - 1}")
    lines.append(f"- 失败运行：{len(failures)} 个；机器安静度 P99 最大 {verdicts['quiet_control']['p99_us_max']} µs")
    lines.append("")
    lines.append("## 逐变体高分辨率分段（毫秒）\n")
    lines.append("| 变体 | 请求 | enqueue p50/p95 | batch p50 | sched p50/p95 | notify p50/p95 | wakeup p50/p95 | service p50 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for variant in sorted(pooled):
        payload = pooled[variant]
        def cell(name: str, field: str = "p50") -> str:
            value = payload["segments"][name]["hr_ms"].get(field)
            return "-" if value is None else f"{value:.4f}"
        lines.append(
            f"| {variant} | {payload['requests']} | {cell('enqueue_gap')}/{cell('enqueue_gap','p95')} "
            f"| {cell('batch_wait')} | {cell('sched_wait')}/{cell('sched_wait','p95')} "
            f"| {cell('notify_lag')}/{cell('notify_lag','p95')} "
            f"| {cell('wakeup_gap')}/{cell('wakeup_gap','p95')} | {cell('service')} |"
        )
    lines.append("")
    lines.append("## 节拍格点与误差模型\n")
    lines.append(
        f"- 事件数 {instrument.get('records')}，g_min = {instrument.get('g_min_ms')} ms"
        "（QPC 与 GetTickCount64 的纪元差，不是仪器延迟），"
        f"铺展 p50/p95/max = {instrument.get('spread_p50_ms')}/{instrument.get('spread_p95_ms')}/"
        f"{instrument.get('spread_max_ms')} ms，低于 −1 ms {instrument.get('below_minus1')} 条，"
        f"高于 16.7 ms {instrument.get('above_16_7')} 条。"
    )
    lines.append(
        f"- 超出理论宽度 {instrument.get('lattice_width_ms')} ms 的记录 "
        f"{instrument.get('anomalous_records')} 条（{instrument.get('anomalous_record_ratio')}），"
        "归因于同一次 emit 内两次读钟之间的线程抢占；受影响请求在 `hires_segments.csv` 里 "
        "`anomalous=1`，各段的 `hr_ms_clean` 是剔除这些请求后的敏感性口径。"
    )
    widths = [run.get("paired_clock_width", {}).get("width_ms") for run in per_run]
    lines.append(
        f"- 单线程成对读钟宽度（{len(widths)} 次运行）：最大 "
        f"{max((value or 0.0) for value in widths) if widths else None} ms，"
        f"判据 ≤ {round(LATTICE_WIDTH_MS + 0.05, 3)} ms。"
    )
    for variant in sorted(pooled):
        payload = pooled[variant]
        err = payload["service_err_ms"]
        lines.append(
            f"- {variant}：`service_ms − service_hr` sd={err.get('sd')} ms，"
            f"min/max={err.get('min')}/{err.get('max')} ms，|e|≤16 ms 比例 {err.get('within_16_ratio')}"
        )
    lines.append("")
    lines.append("## ms 口径下被记为 0 的那一项（enqueue + notify + wakeup）\n")
    lines.append("| 变体 | 高分辨率 p50/p95/max（ms） | 严格 > 0 比例 | ms 口径 p50 | ms 口径记为 0 比例 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for variant in sorted(pooled):
        payload = pooled[variant]
        hr_value = payload["hidden_hr_ms"]
        ms_value = payload["hidden_ms"]
        zero_ratio = (
            round(ms_value["zero_count"] / ms_value["n"], 4) if ms_value.get("n") else None
        )
        lines.append(
            f"| {variant} | {hr_value.get('p50')}/{hr_value.get('p95')}/{hr_value.get('max')} "
            f"| {hr_value.get('positive_ratio')} | {ms_value.get('p50')} | {zero_ratio} |"
        )
    lines.append("")
    lines.append("## 格点截断对 Jain 的实际失真\n")
    lines.append("| 变体 | jain(ms) | jain(hr) | 差值 | 异常请求数 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for variant in sorted(pooled):
        payload = pooled[variant]
        ms_value = payload["jain"]["slowdown_ms"]
        hr_value = payload["jain"]["slowdown_hr"]
        delta = round(ms_value - hr_value, 4) if ms_value is not None and hr_value is not None else None
        lines.append(
            f"| {variant} | {ms_value} | {hr_value} | {delta} | {payload['anomalous_requests']} |"
        )
    lines.append("")
    lines.append("## 判定\n")
    for key in sorted(verdicts):
        verdict = verdicts[key]
        lines.append(f"- **{key}**：{'成立' if verdict.get('pass') else ('探索性（不判定）' if verdict.get('pass') is None else '不成立')}")
    lines.append("")
    with (out_root / "hires_summary.md").open("w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print(f"[hires] aggregated {len(per_run)} runs -> {out_root}")
    for key in sorted(verdicts):
        print(f"[hires] {key}: pass={verdicts[key].get('pass')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
