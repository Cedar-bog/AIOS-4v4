"""E6：档位信息消融（离线、确定性；探索性，用于限定 E5 结论的适用边界）。

真实场景 `v2_real_*` 把 `max_tokens` 档位与请求类别绑定（short↔32、medium↔128、
long↔1600），因此准入时可见的 `max_tokens` 就是类别标签；prompt 长度对所有类别同分布，
只在末尾追加一句类别指令。本模块在 E5 的重放器上只改一处——把交给估计器的
`query.max_new_tokens` 替换成众数档位——从而量化 E5 的策略收益有多少来自档位信息。

重放器、服务实现、容量、标定方式、选择规则与判定阈值全部复用 `real_replay.py`，
到达时刻与实测服务时间不变。重放完全确定，不涉及线程、网络与计时。

输出（默认 `docs-4v4/results-v2/real-replay-mask/`）：
  mask_runs.csv     每个（信息水平 × 服务实现 × 策略）的重放指标
  mask_paired.csv   同一服务实现内相对 fifo 的配对差与胜出判定
  mask_summary.json 以上全部 + H6.x 判定
  mask_report.md    可读摘要
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .real_replay import (
    CONDITION_DIRS,
    DEFAULT_CAPACITY,
    DEFAULT_ROOT,
    METRIC_COLUMNS,
    ReplayRequest,
    _spread,
    build_requests,
    calibration_for,
    load_run,
    replay_policy,
    verdict,
)

DEFAULT_OUT = Path("docs-4v4/results-v2/real-replay-mask")
E5_RUNS = Path("docs-4v4/results-v2/real-replay/replay_runs.csv")

# 标签与 E5 保持一致，便于逐位比对（H6.4）。
POLICIES: List[Tuple[str, str, str, Dict[str, Any]]] = [
    ("fifo", "fifo", "sliding", {}),
    ("shortest_sliding", "shortest", "sliding", {}),
    ("hrrn_sliding", "hrrn", "sliding", {}),
    ("shortest_calibrated", "shortest", "calibrated", {}),
    ("hrrn_calibrated", "hrrn", "calibrated", {}),
    ("ratio_2", "ratio_threshold", "calibrated", {"k": 2.0}),
    ("oracle_shortest", "shortest", "oracle", {}),
]

# 屏蔽档位不应影响这些策略：fifo 不看预测，oracle 读实测服务时间。
TIER_INDEPENDENT = ("fifo", "oracle_shortest")

# 估计器诊断量：fifo 仍然运行一个滑动估计器并记录其预测，屏蔽档位会改变被记录的
# 预测值，但不会改变派发。H6.3 按预注册口径比较"全部指标"，因此这些列会不一致；
# 下面的补充检查只比较调度结果量，用于区分"口径问题"与"真的派发不同"。
ESTIMATOR_DIAGNOSTICS = ("pred_mae", "pred_bias")
SCHEDULING_METRICS = [key for key in METRIC_COLUMNS if key not in ESTIMATOR_DIAGNOSTICS]

H6_1_MIN_MAE_OVER_SERVICE = 0.35
H6_2_RATIO_BAND = (0.97, 1.03)


def modal_max_tokens(requests: Sequence[ReplayRequest]) -> int:
    counts = Counter(int(request.query.max_new_tokens) for request in requests)
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def mask_requests(
    requests: Sequence[ReplayRequest], masked_max_tokens: int
) -> List[ReplayRequest]:
    masked: List[ReplayRequest] = []
    for request in requests:
        query = SimpleNamespace(
            messages=request.query.messages,
            max_new_tokens=int(masked_max_tokens),
            bench_service_ms=request.query.bench_service_ms,
        )
        masked.append(
            ReplayRequest(
                index=request.index,
                request_id=request.request_id,
                arrival=request.arrival,
                service=request.service,
                prompt_class=request.prompt_class,
                query=query,
                _scheduler_enqueue_monotonic=request._scheduler_enqueue_monotonic,
            )
        )
    return masked


def _read_e5_runs(path: Path) -> Dict[Tuple[str, str], Dict[str, Any]]:
    if not path.exists():
        return {}
    table: Dict[Tuple[str, str], Dict[str, Any]] = {}
    with path.open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            table[(record["realization"], record["policy"])] = record
    return table


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--runs", nargs="*", default=list(CONDITION_DIRS))
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--capacity", type=int, default=DEFAULT_CAPACITY)
    parser.add_argument("--calibration-mode", choices=["loocv", "frozen"], default="loocv")
    parser.add_argument("--e5-runs", type=Path, default=E5_RUNS)
    parser.add_argument(
        "--calibration-root", type=Path, default=None,
        help="标定观测所在目录，默认与 --root 相同",
    )
    args = parser.parse_args(argv)
    calibration_root = args.calibration_root or args.root

    args.out.mkdir(parents=True, exist_ok=True)
    e5_runs = _read_e5_runs(args.e5_runs)

    run_rows: List[Dict[str, Any]] = []
    paired_rows: List[Dict[str, Any]] = []
    masked_tier_by_run: Dict[str, int] = {}
    results: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

    for name in args.runs:
        run = load_run(args.root / name, name)
        requests = build_requests(run)
        masked_tier = modal_max_tokens(requests)
        masked_tier_by_run[name] = masked_tier
        calibration = calibration_for(calibration_root, run.name, args.calibration_mode)
        levels = {
            "full": requests,
            "masked": mask_requests(requests, masked_tier),
        }
        for level, level_requests in levels.items():
            per_policy: Dict[str, Dict[str, Any]] = {}
            for label, policy, predictor_mode, selection_params in POLICIES:
                metrics = replay_policy(
                    level_requests,
                    args.capacity,
                    policy,
                    predictor_mode,
                    selection_params,
                    calibration if predictor_mode == "calibrated" else None,
                )
                per_policy[label] = metrics
                results[(level, name, label)] = metrics
                run_rows.append({
                    "info_level": level,
                    "realization": name,
                    "policy": label,
                    "selection_policy": policy,
                    "predictor": predictor_mode,
                    "selection_params": json.dumps(
                        selection_params, ensure_ascii=False, sort_keys=True
                    ),
                    **{key: metrics.get(key) for key in METRIC_COLUMNS},
                })
            reference = per_policy["fifo"]
            for label, metrics in per_policy.items():
                if label == "fifo":
                    continue
                paired_rows.append({
                    "info_level": level,
                    "realization": name,
                    "policy": label,
                    "response_mean_diff": round(
                        metrics["response_mean"] - reference["response_mean"], 3
                    ),
                    **verdict(metrics, reference),
                })

    def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
        if not rows:
            return
        with path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]), extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    write_csv(args.out / "mask_runs.csv", run_rows)
    write_csv(args.out / "mask_paired.csv", paired_rows)

    # H6.1 屏蔽档位后标定估计器的相对误差。
    mae_over_service: List[Dict[str, Any]] = []
    for name in args.runs:
        for level in ("full", "masked"):
            metrics = results.get((level, name, "hrrn_calibrated"))
            if not metrics or metrics.get("pred_mae") is None:
                continue
            mae_over_service.append({
                "realization": name,
                "info_level": level,
                "pred_mae": metrics["pred_mae"],
                "service_mean": metrics["service_mean"],
                "mae_over_service_mean": round(
                    metrics["pred_mae"] / metrics["service_mean"], 4
                ),
            })
    masked_ratios = [
        row["mae_over_service_mean"] for row in mae_over_service if row["info_level"] == "masked"
    ]
    h61 = bool(masked_ratios) and min(masked_ratios) >= H6_1_MIN_MAE_OVER_SERVICE

    # H6.2 屏蔽档位后耗时感知策略的收益是否消失。
    masked_paired = [row for row in paired_rows if row["info_level"] == "masked"]
    h62_rows = [
        row for row in masked_paired
        if row["policy"] in ("hrrn_calibrated", "shortest_calibrated")
    ]
    h62_in_band = all(
        row["mean_ratio"] is not None
        and H6_2_RATIO_BAND[0] <= row["mean_ratio"] <= H6_2_RATIO_BAND[1]
        for row in h62_rows
    )
    h62_no_strict = all(row["verdict"] != "strict_win_over_fifo" for row in h62_rows)
    h62 = bool(h62_rows) and h62_in_band and h62_no_strict

    # H6.3 屏蔽档位不改变不依赖档位的策略。
    h63_mismatches: List[str] = []
    h63_scheduling_mismatches: List[str] = []
    for name in args.runs:
        for label in TIER_INDEPENDENT:
            full = results.get(("full", name, label))
            masked = results.get(("masked", name, label))
            if not full or not masked:
                continue
            for key in METRIC_COLUMNS:
                if full.get(key) != masked.get(key):
                    h63_mismatches.append(f"{name}/{label}/{key}")
                    if key not in ESTIMATOR_DIAGNOSTICS:
                        h63_scheduling_mismatches.append(f"{name}/{label}/{key}")
    h63 = not h63_mismatches
    h63_scheduling_identical = not h63_scheduling_mismatches

    # H6.4 full 口径与 E5 逐位一致。
    h64_mismatches: List[str] = []
    h64_checked = 0
    for row in run_rows:
        if row["info_level"] != "full":
            continue
        reference = e5_runs.get((row["realization"], row["policy"]))
        if reference is None:
            continue
        h64_checked += 1
        for key in ("response_mean", "response_p95", "queue_mean", "overtake_pairs", "pred_mae"):
            expected = reference.get(key)
            actual = row.get(key)
            if expected in (None, "") and actual is None:
                continue
            try:
                same = abs(float(expected) - float(actual)) < 1e-9
            except (TypeError, ValueError):
                same = str(expected) == str(actual)
            if not same:
                h64_mismatches.append(f"{row['realization']}/{row['policy']}/{key}")
    h64 = bool(e5_runs) and h64_checked > 0 and not h64_mismatches

    # 各信息水平下的配对效应离散度。
    spread_rows: List[Dict[str, Any]] = []
    for level in ("full", "masked"):
        for label, _policy, _mode, _params in POLICIES:
            if label == "fifo":
                continue
            items = [
                row for row in paired_rows
                if row["info_level"] == level and row["policy"] == label
            ]
            if not items:
                continue
            ratios = [item["mean_ratio"] for item in items if item["mean_ratio"] is not None]
            spread_rows.append({
                "info_level": level,
                "policy": label,
                "n_realizations": len(items),
                "mean_ratio": _spread(ratios) if ratios else None,
                "n_strict_win": sum(
                    1 for item in items if item["verdict"] == "strict_win_over_fifo"
                ),
                "n_mean_gain": sum(1 for item in items if item["mean_gain"]),
                "n_p95_ok": sum(1 for item in items if item["p95_ok"]),
                "n_long_ok": sum(1 for item in items if item["long_ok"]),
                "n_jain_ok": sum(1 for item in items if item["jain_ok"]),
            })

    summary = {
        "root": str(args.root),
        "runs": args.runs,
        "capacity": args.capacity,
        "calibration_mode": args.calibration_mode,
        "calibration_root": str(calibration_root),
        "masked_max_tokens_by_run": masked_tier_by_run,
        "policies": [label for label, _policy, _mode, _params in POLICIES],
        "thresholds": {
            "H6.1_min_mae_over_service": H6_1_MIN_MAE_OVER_SERVICE,
            "H6.2_ratio_band": list(H6_2_RATIO_BAND),
        },
        "hypotheses": {
            "H6.1_masked_mae_ge_0.35x_service_mean": h61,
            "H6.2_masked_ratio_in_band_and_no_strict_win": h62,
            "H6.3_tier_independent_policies_unchanged": h63,
            "H6.4_full_matches_e5": h64,
        },
        "h6_1_detail": mae_over_service,
        "h6_1_min_masked_mae_over_service": min(masked_ratios) if masked_ratios else None,
        "h6_2_detail": h62_rows,
        "h6_2_ratio_in_band": h62_in_band,
        "h6_2_no_strict_win": h62_no_strict,
        "h6_3_mismatches": h63_mismatches,
        "h6_3_scheduling_metrics_identical": h63_scheduling_identical,
        "h6_3_scheduling_mismatches": h63_scheduling_mismatches,
        "h6_4_checked": h64_checked,
        "h6_4_mismatches": h64_mismatches,
        "spread": spread_rows,
    }
    (args.out / "mask_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# E6 档位信息消融（离线）")
    lines.append("")
    lines.append(f"- 真实运行目录：`{args.root}`；重放容量 C={args.capacity}；标定方式 `{args.calibration_mode}`")
    lines.append(f"- 服务实现：{args.runs}")
    lines.append(
        "- `masked` 把交给估计器的 `max_new_tokens` 替换成众数档位 "
        f"{masked_tier_by_run}；到达时刻、实测服务时间、选择规则、标定系数均不变"
    )
    lines.append("")
    lines.append("## 预测误差（hrrn_calibrated）")
    lines.append("")
    lines.append("| 实现 | 信息水平 | 预测 MAE | 服务均值 | MAE/服务均值 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for row in mae_over_service:
        lines.append(
            f"| {row['realization']} | {row['info_level']} | {row['pred_mae']} | "
            f"{row['service_mean']} | {row['mae_over_service_mean']} |"
        )
    lines.append("")
    lines.append("## 配对效应的跨实现离散度（按信息水平）")
    lines.append("")
    lines.append("| 信息水平 | 策略 | 实现数 | 均值比均值 | 均值比范围 | 严格胜出 | 均值达标 | P95 达标 | 长 P99 达标 | Jain 达标 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in spread_rows:
        ratio = row["mean_ratio"]
        ratio_mean = ratio["mean"] if ratio else "—"
        ratio_range = f"{ratio['min']} ~ {ratio['max']}" if ratio else "—"
        lines.append(
            f"| {row['info_level']} | {row['policy']} | {row['n_realizations']} | "
            f"{ratio_mean} | {ratio_range} | {row['n_strict_win']} | {row['n_mean_gain']} | "
            f"{row['n_p95_ok']} | {row['n_long_ok']} | {row['n_jain_ok']} |"
        )
    lines.append("")
    lines.append("## 屏蔽档位后相对 fifo 的配对结果")
    lines.append("")
    lines.append("| 实现 | 策略 | 响应均值差 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in masked_paired:
        lines.append(
            f"| {row['realization']} | {row['policy']} | {row['response_mean_diff']} | "
            f"{row['mean_ratio']} | {row['p95_ratio']} | {row['long_p99_ratio']} | "
            f"{row['jain_slowdown']} / {row['jain_slowdown_ref']} | {row['verdict']} |"
        )
    lines.append("")
    lines.append("## H6 判定")
    lines.append("")
    for key, value in summary["hypotheses"].items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("### 判定明细（不改阈值，只拆开报告）")
    lines.append("")
    lines.append(
        f"- H6.1：屏蔽档位后 `hrrn_calibrated` 的 MAE/服务均值 最小值 = "
        f"{summary['h6_1_min_masked_mae_over_service']}，"
        f"预注册阈值 {H6_1_MIN_MAE_OVER_SERVICE}。"
    )
    lines.append(
        f"- H6.2：均值比全部落在 {list(H6_2_RATIO_BAND)} 内 = {h62_in_band}；"
        f"无严格胜出 = {h62_no_strict}。"
    )
    lines.append(
        f"- H6.3：按预注册口径比较全部指标时不一致项共 {len(h63_mismatches)} 个，"
        f"其中调度结果量不一致 {len(h63_scheduling_mismatches)} 个"
        f"（补充检查：调度结果量逐位相同 = {h63_scheduling_identical}）。"
    )
    lines.append(f"- H6.4：逐位比对的（实现 × 策略）条目数 {h64_checked}，不一致 {len(h64_mismatches)} 个。")
    if h63_mismatches:
        lines.append(f"- H6.3 不一致项：{h63_mismatches}")
    if h64_mismatches:
        lines.append(f"- H6.4 不一致项：{h64_mismatches}")
    lines.append("")
    (args.out / "mask_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[replay-mask] 写入 {args.out}")
    for key, value in summary["hypotheses"].items():
        print(f"[replay-mask] {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
