"""E2a：按预注册口径补跑真正的常数估计器档。

预注册的 E2 最低档写作 `constant`（全体均值），实现时被换成了带漂移的 `global_mean`。
本模块按原口径补齐这一档：2 场景 × 2 策略 × 10 种子 = 40 次运行，常数值取 held-out
种子（`seed + 1000`，与 `calibrated` 的标定同口径）生成场景的平均计划服务时间，不读取
被测种子的任何信息。参考仍是同种子 `fifo`，直接复用 E2 已有的 20 次 FIFO 运行，不重跑。

假设与判定标准在运行前写定于 `docs-4v4/results-v2/PREREG_v2.md` 的 E2a 一节。

输出：
  docs-4v4/results-v2/info-constant/raw_runs.csv           每次运行一行
  docs-4v4/results-v2/info-constant/requests.csv           逐请求明细
  docs-4v4/results-v2/info-constant/constant_verdicts.json 判定（机器可读）
  docs-4v4/results-v2/info-constant/constant_verdicts.md   判定（人读）
"""

import argparse
import csv
import json
import shutil
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Tuple

from .experiments_info import (
    CALIBRATION_SEED_OFFSET,
    CONFIG_DIR,
    DEFAULT_SCENARIOS,
    POLICIES,
    REQUEST_COLUMNS,
    RUN_COLUMNS,
    _append_requests,
    _ci,
    _extract_row,
    _run_job,
)
from .scenario import generate, load_config

DEFAULT_OUT = Path("docs-4v4/results-v2/info-constant")
DEFAULT_REFERENCE = Path("docs-4v4/results-v2/info")
DEFAULT_TMP = Path(".v3_tmp_runs_constant")
TICK_MS = 15.625
RUN_FIELDNAMES = RUN_COLUMNS + ["constant_ms"]


def _constant_ms(base_config: Dict[str, Any], seed: int) -> float:
    held_out = dict(base_config)
    held_out["seed"] = seed + CALIBRATION_SEED_OFFSET
    rows = generate(held_out)
    return round(fmean(float(row["service_ms"]) for row in rows), 3)


def run(args: argparse.Namespace) -> None:
    args.out.mkdir(parents=True, exist_ok=True)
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
            constant_ms = _constant_ms(base_config, seed)

            for policy in POLICIES:
                key = f"{scenario}/{policy}/constant/seed{seed}"
                if key in done:
                    continue
                job_dir = args.tmp / scenario / f"{policy}_constant_seed{seed}"
                result = _run_job(
                    job_dir, rows, config, policy, "constant", {}, cold_start_ms=constant_ms
                )
                row = _extract_row(
                    key, scenario, seed, policy, "constant", "constant", {}, result
                )
                row["constant_ms"] = constant_ms
                write_header = not raw_csv.exists()
                with raw_csv.open("a", encoding="utf-8", newline="") as fh:
                    writer = csv.DictWriter(
                        fh, fieldnames=RUN_FIELDNAMES, extrasaction="ignore"
                    )
                    if write_header:
                        writer.writeheader()
                    writer.writerow(row)
                _append_requests(
                    requests_csv,
                    key,
                    {"scenario": scenario, "seed": seed, "policy": policy,
                     "predictor": "constant"},
                    job_dir / "requests.csv",
                )
                print(
                    f"[info-constant] {key} constant={constant_ms} "
                    f"response_mean={row['response_mean']} p95={row['response_p95']}",
                    flush=True,
                )
                shutil.rmtree(job_dir, ignore_errors=True)


def _load_rows(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def analyze(out_root: Path, reference_root: Path) -> Dict[str, Any]:
    rows = _load_rows(out_root / "raw_runs.csv")
    reference = _load_rows(reference_root / "raw_runs.csv")

    fifo: Dict[Tuple[str, int], Dict[str, str]] = {}
    global_mean: Dict[Tuple[str, str, int], Dict[str, str]] = {}
    for record in reference:
        seed = int(record["seed"])
        if record["policy"] == "fifo":
            fifo[(record["scenario"], seed)] = record
        elif record["predictor"] == "global_mean":
            global_mean[(record["scenario"], record["policy"], seed)] = record

    integrity = {
        "n_runs": len(rows),
        "delivered_mismatch": sum(
            1 for row in rows if row["delivered"] != row["requests"]
        ),
        "notify_missing": sum(int(row["notify_missing"]) for row in rows),
        "notify_duplicate": sum(int(row["notify_duplicate"]) for row in rows),
    }

    predictions = {}
    requests_csv = out_root / "requests.csv"
    if requests_csv.exists():
        per_key: Dict[str, set] = {}
        with requests_csv.open(encoding="utf-8", newline="") as fh:
            for record in csv.DictReader(fh):
                if record.get("predicted_ms") in (None, ""):
                    continue
                per_key.setdefault(record["key"], set()).add(record["predicted_ms"])
        predictions = {key: len(values) for key, values in per_key.items()}

    h25_rows: List[Dict[str, Any]] = []
    h26_cells: Dict[Tuple[str, str], List[float]] = {}
    h26_all: List[float] = []
    for row in rows:
        scenario = row["scenario"]
        policy = row["policy"]
        seed = int(row["seed"])
        base = fifo.get((scenario, seed))
        if base is None:
            continue
        delta = float(row["response_mean"]) - float(base["response_mean"])
        h25_rows.append({
            "key": row["key"],
            "scenario": scenario,
            "policy": policy,
            "seed": seed,
            "constant_ms": float(row["constant_ms"]),
            "response_mean": float(row["response_mean"]),
            "fifo_response_mean": float(base["response_mean"]),
            "delta_ms": round(delta, 3),
            "within_tick": abs(delta) <= TICK_MS,
        })
        gm = global_mean.get((scenario, policy, seed))
        if gm is not None:
            diff = float(row["response_mean"]) - float(gm["response_mean"])
            h26_cells.setdefault((scenario, policy), []).append(diff)
            h26_all.append(diff)

    max_abs = max((abs(item["delta_ms"]) for item in h25_rows), default=None)
    n_within = sum(1 for item in h25_rows if item["within_tick"])
    h25 = {
        "n_runs": len(h25_rows),
        "n_within_tick": n_within,
        "max_abs_delta_ms": round(max_abs, 3) if max_abs is not None else None,
        "threshold_ms": TICK_MS,
        "passed": bool(h25_rows) and n_within == len(h25_rows),
    }

    h26_detail = []
    for (scenario, policy), diffs in sorted(h26_cells.items()):
        mean, low, high = _ci(diffs)
        h26_detail.append({
            "scenario": scenario,
            "policy": policy,
            "n": len(diffs),
            "mean_diff_ms": round(mean, 3),
            "ci_low": round(low, 3),
            "ci_high": round(high, 3),
            "ci_excludes_zero": low > 0 or high < 0,
            "constant_better": mean < 0,
        })
    pooled = _ci(h26_all) if h26_all else (0.0, 0.0, 0.0)
    h26 = {
        "n_pairs": len(h26_all),
        "mean_diff_ms": round(pooled[0], 3),
        "ci_low": round(pooled[1], 3),
        "ci_high": round(pooled[2], 3),
        "cells": h26_detail,
        "passed": bool(h26_all) and (pooled[1] > 0 or pooled[2] < 0) and pooled[0] < 0,
    }

    return {
        "integrity": integrity,
        "distinct_predictions": predictions,
        "H2.5": h25,
        "H2.5_runs": h25_rows,
        "H2.6": h26,
    }


def render(result: Dict[str, Any]) -> str:
    integrity = result["integrity"]
    h25 = result["H2.5"]
    h26 = result["H2.6"]
    lines = [
        "# E2a 常数档判定",
        "",
        "## 运行与完整性",
        "",
        f"- 运行数 {integrity['n_runs']}，delivered 与 requests 不一致 {integrity['delivered_mismatch']} 次，"
        f"通知缺失 {integrity['notify_missing']}、重复 {integrity['notify_duplicate']}。",
    ]
    predictions = result["distinct_predictions"]
    if predictions:
        counts = sorted(set(predictions.values()))
        lines.append(
            f"- 每次运行的预测值个数：{counts}（常数档应恰为 1）。"
        )
    lines += [
        "",
        "## H2.5 常数档与同种子 FIFO 无差别（验证性）",
        "",
        f"判据：每次运行的 |Δ响应均值| ≤ {h25['threshold_ms']} ms（一个打点节拍）。",
        "",
        f"- 结果：{h25['n_within_tick']}/{h25['n_runs']} 次满足，最大 |Δ| = {h25['max_abs_delta_ms']} ms。",
        f"- 判定：**{'通过' if h25['passed'] else '不通过'}**。",
        "",
        "| 运行 | 常数值 ms | 响应均值 ms | FIFO 响应均值 ms | Δ ms | 一个节拍内 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in result["H2.5_runs"]:
        lines.append(
            f"| {item['key']} | {item['constant_ms']} | {item['response_mean']} | "
            f"{item['fifo_response_mean']} | {item['delta_ms']} | "
            f"{'是' if item['within_tick'] else '否'} |"
        )
    lines += [
        "",
        "## H2.6 常数档优于 global_mean 档（验证性）",
        "",
        "判据：同种子配对差（constant − global_mean）的 95% CI 不含 0，且方向为 constant 更好。",
        "",
        f"- 合并 {h26['n_pairs']} 对：均值差 {h26['mean_diff_ms']} ms，"
        f"95% CI [{h26['ci_low']}, {h26['ci_high']}]。",
        f"- 判定：**{'通过' if h26['passed'] else '不通过'}**。",
        "",
        "| 场景 | 策略 | n | 均值差 ms | 95% CI | CI 不含 0 | constant 更好 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for cell in h26["cells"]:
        lines.append(
            f"| {cell['scenario']} | {cell['policy']} | {cell['n']} | {cell['mean_diff_ms']} | "
            f"[{cell['ci_low']}, {cell['ci_high']}] | "
            f"{'是' if cell['ci_excludes_zero'] else '否'} | "
            f"{'是' if cell['constant_better'] else '否'} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenarios", nargs="*", default=DEFAULT_SCENARIOS)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--reference-root", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--tmp", type=Path, default=DEFAULT_TMP)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args(argv)

    if not args.analyze_only:
        run(args)

    result = analyze(args.out, args.reference_root)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "constant_verdicts.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (args.out / "constant_verdicts.md").write_text(render(result), encoding="utf-8")
    print(f"[info-constant] verdicts -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
