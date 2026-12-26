"""E12：判据形状旋钮 γ —— 把 FIFO、HRRN 与 SPT 统一成一个参数（离线、确定性）。

`hrrn` 的判据取 `argmax(等待 / 预测^γ)`。γ→0 时得分只依赖等待时长，派发顺序等价 FIFO；
γ=1 是标准 HRRN；γ→∞ 时短预测者必胜，趋近 SPT。`argmax(等待/预测^γ)` 对等待与预测的
正缩放都不变，因此这个族不需要调单位，唯一破坏它的是实现里的 `max(1.0, ·)` 截断。

复用 E11 的确定性重放器与同一批冻结的真实服务时间实现，不发起网络调用、不使用墙钟。

假设与判定标准在运行前写定于 `docs-4v4/results-v2/PREREG_v2.md` 的 E12 节。

输出（默认 `docs-4v4/results-v2/hrrn-gamma/`）：
  gamma_runs.csv        每个（实现 × 基线估计器 × γ）一行，含相对同实现 fifo 的判定
  gamma_reference.csv   每个（实现 × 基线估计器）的 fifo 与 shortest 参考
  gamma_summary.json    全部结果 + H12.1~H12.4 判定
  gamma_report.md       可读摘要
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .experiments_info import _spearman
from .experiments_rank_scale import (
    BASE_PREDICTORS,
    DEFAULT_CALIBRATION_ROOT,
    DEFAULT_ROOTS,
    IDENTITY,
    _replay,
    _trajectory_delta,
    calibration_rows,
    discover,
    resolve_calibration,
)
from .real_replay import build_requests, load_run, verdict

DEFAULT_OUT = Path("docs-4v4/results-v2/hrrn-gamma")
GAMMAS = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0]

RUN_FIELDNAMES = [
    "realization", "root", "base_predictor", "gamma", "capacity", "requests",
    "response_mean", "response_p95", "response_p99", "queue_mean",
    "long_p99_queue_wait_ms", "jain_slowdown", "mean_ratio", "p95_ratio",
    "long_p99_ratio", "jain_delta", "verdict", "n_start_changed_vs_fifo",
    "n_start_changed_vs_shortest",
]
REFERENCE_FIELDNAMES = [
    "realization", "root", "base_predictor", "policy", "capacity", "requests",
    "response_mean", "response_p95", "response_p99", "queue_mean",
    "long_p99_queue_wait_ms", "jain_slowdown",
]


def _gamma_fn(gamma: float):
    if gamma == 0.0:
        return lambda value: 1.0
    return lambda value: value ** gamma


def _ratios(row: Dict[str, Any], reference: Dict[str, Any]) -> Dict[str, Any]:
    def ratio(key: str) -> Optional[float]:
        value = row.get(key)
        base = reference.get(key)
        if value is None or base in (None, 0):
            return None
        return round(value / base, 4)

    return {
        "mean_ratio": ratio("response_mean"),
        "p95_ratio": ratio("response_p95"),
        "long_p99_ratio": ratio("long_p99_queue_wait_ms"),
        "jain_delta": (
            round(row["jain_slowdown"] - reference["jain_slowdown"], 4)
            if row.get("jain_slowdown") is not None and reference.get("jain_slowdown") is not None
            else None
        ),
    }


def collect(
    roots: Sequence[Path],
    calibration_mode: str = "pool",
    calibration_root: Path = DEFAULT_CALIBRATION_ROOT,
    loocv_roots: Sequence[str] = (),
    capacity_override: Optional[int] = None,
    exclude: Sequence[str] = (),
) -> Dict[str, Any]:
    realizations = discover(roots, exclude)
    if not realizations:
        raise SystemExit("没有找到可用的真实运行目录")
    rows_by_realization = {
        f"{root_name}/{relative}": calibration_rows(run_dir)
        for root_name, relative, run_dir in realizations
    }
    if calibration_mode == "replay":
        for name in loocv_roots:
            if name != calibration_root.name:
                raise SystemExit(
                    f"--loocv-roots {name} 只能用于 --calibration-root 自身所在的 root，"
                    f"当前 calibration root 是 {calibration_root.name}"
                )

    runs: List[Dict[str, Any]] = []
    references: List[Dict[str, Any]] = []
    gamma_zero_vs_fifo: List[Dict[str, Any]] = []

    for root_name, relative, run_dir in realizations:
        label = f"{root_name}/{relative}"
        run = load_run(run_dir, label)
        requests = build_requests(run)
        capacity = capacity_override if capacity_override else run.capacity
        calibration = resolve_calibration(
            label, root_name, rows_by_realization, calibration_mode,
            calibration_root, loocv_roots,
        )

        for mode in BASE_PREDICTORS:
            fifo_starts, fifo_ends, fifo_metrics, _ = _replay(
                requests, capacity, mode, calibration, "fifo", {}, IDENTITY
            )
            short_starts, short_ends, short_metrics, _ = _replay(
                requests, capacity, mode, calibration, "shortest", {}, IDENTITY
            )
            for policy_name, metrics in (("fifo", fifo_metrics), ("shortest", short_metrics)):
                references.append(
                    {
                        "realization": label,
                        "root": root_name,
                        "base_predictor": mode,
                        "policy": policy_name,
                        "capacity": capacity,
                        "requests": metrics["requests"],
                        "response_mean": metrics["response_mean"],
                        "response_p95": metrics["response_p95"],
                        "response_p99": metrics["response_p99"],
                        "queue_mean": metrics["queue_mean"],
                        "long_p99_queue_wait_ms": metrics["long_p99_queue_wait_ms"],
                        "jain_slowdown": metrics["jain_slowdown"],
                    }
                )

            for gamma in GAMMAS:
                starts, ends, metrics, _ = _replay(
                    requests, capacity, mode, calibration, "hrrn", {}, _gamma_fn(gamma)
                )
                delta_fifo = _trajectory_delta((fifo_starts, fifo_ends), (starts, ends))
                delta_short = _trajectory_delta((short_starts, short_ends), (starts, ends))
                ratios = _ratios(metrics, fifo_metrics)
                label_verdict = verdict(metrics, fifo_metrics)["verdict"]
                runs.append(
                    {
                        "realization": label,
                        "root": root_name,
                        "base_predictor": mode,
                        "gamma": gamma,
                        "capacity": capacity,
                        "requests": metrics["requests"],
                        "response_mean": metrics["response_mean"],
                        "response_p95": metrics["response_p95"],
                        "response_p99": metrics["response_p99"],
                        "queue_mean": metrics["queue_mean"],
                        "long_p99_queue_wait_ms": metrics["long_p99_queue_wait_ms"],
                        "jain_slowdown": metrics["jain_slowdown"],
                        **ratios,
                        "verdict": label_verdict,
                        "n_start_changed_vs_fifo": delta_fifo["n_start_changed"],
                        "n_start_changed_vs_shortest": delta_short["n_start_changed"],
                    }
                )
                if gamma == 0.0:
                    gamma_zero_vs_fifo.append(
                        {
                            "realization": label,
                            "base_predictor": mode,
                            "max_abs_start_delta_s": delta_fifo["max_abs_start_delta_s"],
                            "max_abs_end_delta_s": delta_fifo["max_abs_end_delta_s"],
                            "n_start_changed": delta_fifo["n_start_changed"],
                            "identical": delta_fifo["identical"],
                        }
                    )

    return {
        "realizations": [f"{root_name}/{relative}" for root_name, relative, _ in realizations],
        "runs": runs,
        "references": references,
        "gamma_zero_vs_fifo": gamma_zero_vs_fifo,
        "calibration": {
            "mode": calibration_mode,
            "root": calibration_root.as_posix(),
            "loocv_roots": list(loocv_roots),
        },
        "capacity": capacity_override if capacity_override else "source",
    }


def _spearman_pair(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    if len(xs) < 3 or len(xs) != len(ys):
        return None
    return _spearman(list(xs), list(ys))


def analyze(payload: Dict[str, Any]) -> Dict[str, Any]:
    runs = payload["runs"]

    h12_1 = {
        "n_comparisons": len(payload["gamma_zero_vs_fifo"]),
        "n_identical": sum(1 for row in payload["gamma_zero_vs_fifo"] if row["identical"]),
        "max_abs_start_delta_s": max(
            (row["max_abs_start_delta_s"] for row in payload["gamma_zero_vs_fifo"]), default=0.0
        ),
    }
    h12_1["passed"] = bool(
        payload["gamma_zero_vs_fifo"] and h12_1["n_identical"] == h12_1["n_comparisons"]
    )

    by_gamma: Dict[float, Dict[str, Any]] = {}
    for gamma in GAMMAS:
        items = [row for row in runs if row["gamma"] == gamma]
        wins = [row for row in items if row["verdict"] == "strict_win_over_fifo"]
        mean_wins = [row for row in items if row["verdict"] == "mean_oriented_conditional_win"]
        by_gamma[gamma] = {
            "n": len(items),
            "n_strict_win": len(wins),
            "n_mean_oriented": len(mean_wins),
            "strict_win_cells": [
                {"realization": row["realization"], "base_predictor": row["base_predictor"],
                 "mean_ratio": row["mean_ratio"], "p95_ratio": row["p95_ratio"],
                 "long_p99_ratio": row["long_p99_ratio"], "jain_delta": row["jain_delta"]}
                for row in wins
            ],
            "mean_ratio_mean": round(fmean(
                row["mean_ratio"] for row in items if row["mean_ratio"] is not None
            ), 4),
            "long_p99_ratio_mean": round(fmean(
                row["long_p99_ratio"] for row in items if row["long_p99_ratio"] is not None
            ), 4),
            "mean_ratio_median": round(median(
                row["mean_ratio"] for row in items if row["mean_ratio"] is not None
            ), 4),
            "long_p99_ratio_median": round(median(
                row["long_p99_ratio"] for row in items if row["long_p99_ratio"] is not None
            ), 4),
        }
    h12_2 = {
        "by_gamma": {str(gamma): value for gamma, value in by_gamma.items()},
        "total_strict_wins": sum(value["n_strict_win"] for value in by_gamma.values()),
        "best_gamma": max(
            GAMMAS, key=lambda gamma: by_gamma[gamma]["n_strict_win"]
        ),
    }
    h12_2["passed"] = None  # 探索性：只报告

    mean_series = [by_gamma[gamma]["mean_ratio_mean"] for gamma in GAMMAS]
    long_series = [by_gamma[gamma]["long_p99_ratio_mean"] for gamma in GAMMAS]
    cell_rho_mean: List[float] = []
    cell_rho_long: List[float] = []
    cells: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        cells.setdefault((row["realization"], row["base_predictor"]), []).append(row)
    for items in cells.values():
        ordered = sorted(items, key=lambda row: row["gamma"])
        xs = [row["gamma"] for row in ordered]
        ys_mean = [row["mean_ratio"] for row in ordered if row["mean_ratio"] is not None]
        ys_long = [row["long_p99_ratio"] for row in ordered if row["long_p99_ratio"] is not None]
        if len(ys_mean) == len(xs):
            value = _spearman_pair(xs, ys_mean)
            if value is not None:
                cell_rho_mean.append(value)
        if len(ys_long) == len(xs):
            value = _spearman_pair(xs, ys_long)
            if value is not None:
                cell_rho_long.append(value)
    h12_3 = {
        "pooled_rho_mean_vs_gamma": _spearman_pair(GAMMAS, mean_series),
        "pooled_rho_long_vs_gamma": _spearman_pair(GAMMAS, long_series),
        "mean_ratio_by_gamma": mean_series,
        "long_p99_ratio_by_gamma": long_series,
        "n_cells": len(cells),
        "cell_rho_mean_median": round(median(cell_rho_mean), 4) if cell_rho_mean else None,
        "cell_rho_long_median": round(median(cell_rho_long), 4) if cell_rho_long else None,
        "n_cells_mean_negative": sum(1 for value in cell_rho_mean if value <= -0.8),
        "n_cells_long_positive": sum(1 for value in cell_rho_long if value >= 0.8),
    }
    h12_3["passed"] = bool(
        h12_3["pooled_rho_mean_vs_gamma"] is not None
        and h12_3["pooled_rho_long_vs_gamma"] is not None
        and h12_3["pooled_rho_mean_vs_gamma"] <= -0.8
        and h12_3["pooled_rho_long_vs_gamma"] >= 0.8
    )

    baseline = {
        (row["realization"], row["base_predictor"]): row
        for row in runs
        if row["gamma"] == 1.0
    }
    pareto: List[Dict[str, Any]] = []
    for row in runs:
        if row["gamma"] == 1.0:
            continue
        base = baseline.get((row["realization"], row["base_predictor"]))
        if base is None:
            continue
        if row["mean_ratio"] is None or row["long_p99_ratio"] is None:
            continue
        if base["mean_ratio"] is None or base["long_p99_ratio"] is None:
            continue
        if row["mean_ratio"] < base["mean_ratio"] and row["long_p99_ratio"] < base["long_p99_ratio"]:
            pareto.append(
                {
                    "realization": row["realization"],
                    "base_predictor": row["base_predictor"],
                    "gamma": row["gamma"],
                    "mean_ratio": row["mean_ratio"],
                    "mean_ratio_at_1": base["mean_ratio"],
                    "long_p99_ratio": row["long_p99_ratio"],
                    "long_p99_ratio_at_1": base["long_p99_ratio"],
                }
            )
    h12_4 = {
        "n_cells": len(cells),
        "n_pareto": len(pareto),
        "cells": pareto,
    }
    h12_4["passed"] = None  # 探索性：只报告

    return {
        "n_realizations": len(payload["realizations"]),
        "n_runs": len(runs),
        "H12.1": h12_1,
        "H12.2": h12_2,
        "H12.3": h12_3,
        "H12.4": h12_4,
    }


def render(payload: Dict[str, Any], result: Dict[str, Any]) -> str:
    h1, h2, h3, h4 = result["H12.1"], result["H12.2"], result["H12.3"], result["H12.4"]
    cal = payload.get("calibration", {})
    if cal.get("mode") == "replay":
        loocv = cal.get("loocv_roots") or []
        cal_line = (
            f"标定口径：replay（逐位沿用 E5/E6/E7 重放的 `real_replay.calibration_for`，"
            f"标定根 `{cal.get('root')}`"
            + (f"；loocv root：{', '.join(loocv)}" if loocv else "；全部 root 用 frozen")
            + "）。"
        )
    else:
        cal_line = "标定口径：pool（同 root 内留一实现）。"
    cap = payload.get("capacity", "source")
    cap_line = (
        "重放容量：各实现自身的实测并发上限（E11/E12 原口径）。"
        if cap == "source"
        else f"重放容量：C={cap}（覆盖源容量，与 E5/E7 重放同口径）。"
    )
    lines = [
        "# E12 判据形状旋钮 γ",
        "",
        f"离线、确定性重放。{result['n_realizations']} 个实现 × {len(BASE_PREDICTORS)} 个基线估计器 "
        f"× {len(GAMMAS)} 个 γ，共 {result['n_runs']} 次重放；参考为同实现的 `fifo` 与同估计器的 `shortest`。",
        cal_line,
        cap_line,
        "",
        "## H12.1 γ=0 等价 FIFO（验证性）",
        "",
        f"- {h1['n_identical']}/{h1['n_comparisons']} 逐请求相同，最大起点差 {h1['max_abs_start_delta_s']:.3e} s。",
        f"- 判定：**{'通过' if h1['passed'] else '不通过'}**。",
        "",
        "## H12.2 是否存在严格胜出的 γ（探索性）",
        "",
        "| γ | n | 严格胜出 | 仅均值胜出 | 平均均值比 | 平均长请求 P99 比 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for gamma in GAMMAS:
        value = h2["by_gamma"][str(gamma)]
        lines.append(
            f"| {gamma} | {value['n']} | {value['n_strict_win']} | {value['n_mean_oriented']} | "
            f"{value['mean_ratio_mean']} | {value['long_p99_ratio_mean']} |"
        )
    lines += [
        "",
        f"- 全部 γ 合计严格胜出 {h2['total_strict_wins']} 次；严格胜出最多的 γ = {h2['best_gamma']}。",
        "- 探索性假设（γ 网格在看到 E11 结果后选定），不判定通过与否。",
        "",
        "## H12.3 γ 增大时均值改善、尾部恶化（验证性，方向）",
        "",
        f"- 合并 {len(GAMMAS)} 个 γ：均值比与 γ 的 Spearman ρ = {h3['pooled_rho_mean_vs_gamma']}，"
        f"长请求 P99 比与 γ 的 ρ = {h3['pooled_rho_long_vs_gamma']}。",
        f"- 逐格（{h3['n_cells']} 格）：均值比 ρ 的中位数 {h3['cell_rho_mean_median']}，"
        f"长请求 P99 比 ρ 的中位数 {h3['cell_rho_long_median']}；"
        f"ρ ≤ −0.8 的格 {h3['n_cells_mean_negative']} 个，ρ ≥ +0.8 的格 {h3['n_cells_long_positive']} 个。",
        f"- 判定：**{'通过' if h3['passed'] else '不通过'}**。",
        "",
        "| γ | 平均均值比 | 平均长请求 P99 比 |",
        "| --- | --- | --- |",
    ]
    for gamma, mean_value, long_value in zip(GAMMAS, h3["mean_ratio_by_gamma"], h3["long_p99_ratio_by_gamma"]):
        lines.append(f"| {gamma} | {mean_value} | {long_value} |")
    lines += [
        "",
        "## H12.4 是否存在相对 γ=1 的帕累托改进（探索性）",
        "",
        f"- {h4['n_pareto']}/{h4['n_cells']} 个格存在 γ 使均值比与长请求 P99 比同时低于 γ=1。",
        "- 探索性假设，不判定通过与否；若无改进，如实报告 null。",
        "",
    ]
    return "\n".join(lines)


def _write_csv(path: Path, fieldnames: Sequence[str], rows: Sequence[Dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(fieldnames), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roots", nargs="*", type=Path, default=DEFAULT_ROOTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--calibration-mode", choices=["pool", "replay"], default="pool",
        help="pool：同 root 内留一实现（E11/E12 原口径）；replay：逐位沿用 E5/E6/E7 重放的标定",
    )
    parser.add_argument("--calibration-root", type=Path, default=DEFAULT_CALIBRATION_ROOT)
    parser.add_argument(
        "--loocv-roots", nargs="*", default=[],
        help="replay 口径下走 loocv 的 root，必须等于 --calibration-root 所在的 root",
    )
    parser.add_argument(
        "--capacity", type=int, default=None,
        help="覆盖重放容量；默认用各实现自身的实测并发上限（E11/E12 原口径）",
    )
    parser.add_argument(
        "--exclude", nargs="*", default=[],
        help="排除的实现标签（root/相对路径），用于复现某个历史实现集合",
    )
    args = parser.parse_args(argv)

    payload = collect(
        args.roots, args.calibration_mode, args.calibration_root, args.loocv_roots,
        args.capacity, args.exclude,
    )
    result = analyze(payload)
    args.out.mkdir(parents=True, exist_ok=True)
    _write_csv(args.out / "gamma_runs.csv", RUN_FIELDNAMES, payload["runs"])
    _write_csv(args.out / "gamma_reference.csv", REFERENCE_FIELDNAMES, payload["references"])
    (args.out / "gamma_summary.json").write_text(
        json.dumps(
            {"summary": result, "realizations": payload["realizations"],
             "calibration": payload["calibration"], "capacity": payload["capacity"],
             "gamma_zero_vs_fifo": payload["gamma_zero_vs_fifo"]},
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    (args.out / "gamma_report.md").write_text(render(payload, result), encoding="utf-8")
    print(
        f"[hrrn-gamma] {result['n_runs']} runs / {result['n_realizations']} realizations "
        f"/ calibration={args.calibration_mode} / capacity={payload['capacity']} -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
