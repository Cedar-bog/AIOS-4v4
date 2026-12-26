"""E7 汇总：v3（档位可见）与 v7（档位抹平）的同条件对照，以及 H7.1~H7.5 判定。

读取 `docs-4v4/results-v2/real-v7/seed*/<label>/compact.json`、`requests.csv`，
以及 v3 的同名文件；H7.1b / H7.4 另需 `docs-4v4/results-v2/real-replay-v7/replay_paired.csv`，
H7.5 另需 `docs-4v4/results-v2/real-replay-v3/replay_paired.csv`
（均为 E5 口径离线重放，用 `benchmark.real_replay` 生成）。

H7.1 按运行前修订拆成两条：H7.1a 是原口径（跨条件未配对比值），H7.1b 是同服务实现上的
配对重放，**主判定用 H7.1b**；H7.5 是 v3 侧的阳性对照。阈值在运行前写死在
`docs-4v4/results-v2/PREREG_v2.md`，本模块只做计算，不提供调整入口。
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any, Dict, List, Optional, Tuple

from .real_v3_report import (
    CLASSES,
    REFERENCE,
    _condition_metrics,
    _load_runs,
    _round,
    _success_only,
    _verdict,
)

DEFAULT_ROOT = Path("docs-4v4/results-v2/real-v7")
V3_ROOT = Path("docs-4v4/results-v2/real-v3")
REPLAY_PAIRED = Path("docs-4v4/results-v2/real-replay-v7/replay_paired.csv")
V3_REPLAY_PAIRED = Path("docs-4v4/results-v2/real-replay-v3/replay_paired.csv")

H7_1_RATIO_BAND = (0.97, 1.03)
H7_2_MIN_SERVICE_CV = 0.40
H7_2_MIN_LONG_OVER_SHORT = 5.0
H7_3_MIN_MAE_OVER_SERVICE = 0.25
H7_3_MIN_MAE_RATIO_VS_V3 = 2.0
H7_4_MAX_ORACLE_MEAN_RATIO = 0.90
H7_5_MAX_V3_PAIRED_MEAN_RATIO = 0.97

MAIN_CONDITION = "hrrn_calibrated"
ORACLE_POLICY = "oracle_shortest"


def _service_stats(requests_csv: Path) -> Dict[str, Any]:
    values: List[float] = []
    with requests_csv.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            raw = row.get("service_ms")
            if raw in (None, ""):
                continue
            values.append(float(raw))
    if not values:
        return {"n": 0, "mean": None, "std": None, "cv": None}
    mean = fmean(values)
    std = pstdev(values)
    return {
        "n": len(values),
        "mean": _round(mean, 3),
        "std": _round(std, 3),
        "cv": _round(std / mean, 4) if mean else None,
    }


def _collect(root: Path) -> Dict[Tuple[int, str], Dict[str, Any]]:
    runs = _load_runs(root)
    out: Dict[Tuple[int, str], Dict[str, Any]] = {}
    for key, entry in runs.items():
        metrics = _condition_metrics(entry)
        metrics["success_only"] = _success_only(entry["dir"] / "requests.csv")
        metrics["service_stats"] = _service_stats(entry["dir"] / "requests.csv")
        out[key] = metrics
    return out


def _per_seed_verdicts(
    metrics: Dict[Tuple[int, str], Dict[str, Any]],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    seeds = sorted({seed for seed, _ in metrics})
    for seed in seeds:
        reference = metrics.get((seed, REFERENCE))
        if reference is None:
            continue
        for (run_seed, label), row in sorted(metrics.items()):
            if run_seed != seed or label == REFERENCE:
                continue
            rows.append({
                "seed": seed,
                "condition": label,
                **_verdict(row, reference),
            })
    return rows


def _read_replay_paired(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _paired_rows(rows: List[Dict[str, Any]], policy: str) -> List[Dict[str, Any]]:
    return [
        row for row in rows
        if row.get("policy") == policy and row.get("mean_ratio") not in (None, "")
    ]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--v3-root", type=Path, default=V3_ROOT)
    parser.add_argument("--replay-paired", type=Path, default=REPLAY_PAIRED)
    parser.add_argument("--v3-replay-paired", type=Path, default=V3_REPLAY_PAIRED)
    args = parser.parse_args(argv)

    v7 = _collect(args.root)
    if not v7:
        print(f"[real-v7-report] {args.root} 下没有 compact.json")
        return 2
    v3 = _collect(args.v3_root)

    seeds = sorted({seed for seed, _ in v7})
    shared_labels = sorted({label for _, label in v7} & {label for _, label in v3})

    # --- H7.1a：原口径，跨条件未配对比值 ---
    per_seed = _per_seed_verdicts(v7)
    main_rows = [row for row in per_seed if row["condition"] == MAIN_CONDITION]
    h71a_in_band = bool(main_rows) and all(
        row["mean_response_ratio"] is not None
        and H7_1_RATIO_BAND[0] <= row["mean_response_ratio"] <= H7_1_RATIO_BAND[1]
        for row in main_rows
    )
    h71a_no_strict = bool(main_rows) and all(
        row["verdict"] != "strict_win_over_fifo" for row in main_rows
    )
    h71a = h71a_in_band and h71a_no_strict

    # --- H7.2：操纵检验，负载仍然异质 ---
    manipulation: List[Dict[str, Any]] = []
    for seed in seeds:
        for label in sorted({label for run_seed, label in v7 if run_seed == seed}):
            row = v7[(seed, label)]
            stats = row.get("service_stats") or {}
            classes = {
                name: (row.get(f"{name}_service_mean_ms"))
                for name in CLASSES
            }
            long_over_short = None
            if classes.get("long") and classes.get("short"):
                long_over_short = _round(classes["long"] / classes["short"], 3)
            manipulation.append({
                "seed": seed,
                "condition": label,
                "service_cv": stats.get("cv"),
                "service_mean_ms": stats.get("mean"),
                "short_service_mean_ms": classes.get("short"),
                "medium_service_mean_ms": classes.get("medium"),
                "long_service_mean_ms": classes.get("long"),
                "long_over_short": long_over_short,
                "cv_ok": stats.get("cv") is not None and stats["cv"] >= H7_2_MIN_SERVICE_CV,
                "ratio_ok": long_over_short is not None
                and long_over_short >= H7_2_MIN_LONG_OVER_SHORT,
            })
    fifo_rows = [row for row in manipulation if row["condition"] == REFERENCE]
    h72 = bool(fifo_rows) and all(row["cv_ok"] and row["ratio_ok"] for row in fifo_rows)

    # --- H7.3：估计器精度塌陷 ---
    accuracy: List[Dict[str, Any]] = []
    for seed in seeds:
        row = v7.get((seed, MAIN_CONDITION))
        base = v3.get((seed, MAIN_CONDITION))
        if row is None:
            continue
        stats = row.get("service_stats") or {}
        mae = row.get("pred_mae_ms")
        service_mean = stats.get("mean")
        over = _round(mae / service_mean, 4) if mae and service_mean else None
        base_over = None
        if base is not None:
            base_stats = base.get("service_stats") or {}
            base_mae = base.get("pred_mae_ms")
            base_service = base_stats.get("mean")
            if base_mae and base_service:
                base_over = _round(base_mae / base_service, 4)
        accuracy.append({
            "seed": seed,
            "v7_pred_mae_ms": mae,
            "v7_service_mean_ms": service_mean,
            "v7_mae_over_service": over,
            "v3_pred_mae_ms": base.get("pred_mae_ms") if base else None,
            "v3_service_mean_ms": (base.get("service_stats") or {}).get("mean") if base else None,
            "v3_mae_over_service": base_over,
            "over_v3": _round(over / base_over, 3) if over and base_over else None,
            "level_ok": over is not None and over >= H7_3_MIN_MAE_OVER_SERVICE,
            "ratio_ok": (
                over is not None and base_over is not None
                and over / base_over >= H7_3_MIN_MAE_RATIO_VS_V3
            ),
        })
    h73 = bool(accuracy) and all(row["level_ok"] and row["ratio_ok"] for row in accuracy)

    # --- H7.4：机会仍在（oracle 仍然大幅领先） ---
    replay_rows = _read_replay_paired(args.replay_paired)
    oracle_rows = _paired_rows(replay_rows, ORACLE_POLICY)
    h74 = bool(oracle_rows) and all(
        float(row["mean_ratio"]) <= H7_4_MAX_ORACLE_MEAN_RATIO for row in oracle_rows
    )

    # --- H7.1b：主判定，同服务实现上的配对重放 ---
    main_paired = _paired_rows(replay_rows, MAIN_CONDITION)
    h71b_in_band = bool(main_paired) and all(
        H7_1_RATIO_BAND[0] <= float(row["mean_ratio"]) <= H7_1_RATIO_BAND[1]
        for row in main_paired
    )
    h71b_no_strict = bool(main_paired) and all(
        row.get("verdict") != "strict_win_over_fifo" for row in main_paired
    )
    h71b = h71b_in_band and h71b_no_strict

    # --- H7.5：阳性对照，v3（档位可见）的配对均值比必须显著小于 1 ---
    v3_replay_rows = _read_replay_paired(args.v3_replay_paired)
    v3_main_paired = _paired_rows(v3_replay_rows, MAIN_CONDITION)
    h75 = bool(v3_main_paired) and all(
        float(row["mean_ratio"]) <= H7_5_MAX_V3_PAIRED_MEAN_RATIO
        for row in v3_main_paired
    )

    # --- v3 vs v7 同条件对照 ---
    comparison: List[Dict[str, Any]] = []
    for seed in seeds:
        for label in shared_labels:
            a = v3.get((seed, label))
            b = v7.get((seed, label))
            if a is None or b is None:
                continue
            comparison.append({
                "seed": seed,
                "condition": label,
                "v3_response_mean_ms": a.get("response_mean_ms"),
                "v7_response_mean_ms": b.get("response_mean_ms"),
                "response_mean_ratio_v7_over_v3": _round(
                    b["response_mean_ms"] / a["response_mean_ms"], 4
                ) if a.get("response_mean_ms") and b.get("response_mean_ms") else None,
                "v3_pred_mae_ms": a.get("pred_mae_ms"),
                "v7_pred_mae_ms": b.get("pred_mae_ms"),
                "v3_short_service_mean_ms": a.get("short_service_mean_ms"),
                "v7_short_service_mean_ms": b.get("short_service_mean_ms"),
                "v3_medium_service_mean_ms": a.get("medium_service_mean_ms"),
                "v7_medium_service_mean_ms": b.get("medium_service_mean_ms"),
                "v3_long_service_mean_ms": a.get("long_service_mean_ms"),
                "v7_long_service_mean_ms": b.get("long_service_mean_ms"),
            })

    table = {
        "root": str(args.root),
        "v3_root": str(args.v3_root),
        "seeds": seeds,
        "shared_conditions": shared_labels,
        "thresholds": {
            "H7.1_ratio_band": list(H7_1_RATIO_BAND),
            "H7.2_min_service_cv": H7_2_MIN_SERVICE_CV,
            "H7.2_min_long_over_short": H7_2_MIN_LONG_OVER_SHORT,
            "H7.3_min_mae_over_service": H7_3_MIN_MAE_OVER_SERVICE,
            "H7.3_min_mae_ratio_vs_v3": H7_3_MIN_MAE_RATIO_VS_V3,
            "H7.4_max_oracle_mean_ratio": H7_4_MAX_ORACLE_MEAN_RATIO,
            "H7.5_max_v3_paired_mean_ratio": H7_5_MAX_V3_PAIRED_MEAN_RATIO,
        },
        "hypotheses": {
            "H7.1a_unpaired_ratio_in_band_and_no_strict_win": h71a,
            "H7.1b_paired_ratio_in_band_and_no_strict_win": h71b,
            "H7.2_workload_still_heterogeneous": h72,
            "H7.3_estimator_accuracy_collapses": h73,
            "H7.4_oracle_still_wins": h74,
            "H7.5_v3_positive_control": h75,
        },
        "main_criterion": "H7.1b",
        "interpretable": h72 and h75,
        "h7_1a_ratio_in_band": h71a_in_band,
        "h7_1a_no_strict_win": h71a_no_strict,
        "h7_1a_detail": main_rows,
        "h7_1b_ratio_in_band": h71b_in_band,
        "h7_1b_no_strict_win": h71b_no_strict,
        "h7_1b_detail": main_paired,
        "h7_1b_source": str(args.replay_paired),
        "h7_2_detail": manipulation,
        "h7_3_detail": accuracy,
        "h7_4_detail": oracle_rows,
        "h7_4_source": str(args.replay_paired),
        "h7_5_detail": v3_main_paired,
        "h7_5_source": str(args.v3_replay_paired),
        "per_seed_verdicts": per_seed,
        "v3_vs_v7": comparison,
        "per_run": {
            f"{label}/seed{seed}": metrics
            for (seed, label), metrics in sorted(v7.items(), key=lambda item: (item[0][1], item[0][0]))
        },
    }
    (args.root / "real_v7_table.json").write_text(
        json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# E7 档位信息消融的真实 API 端到端复现")
    lines.append("")
    lines.append(
        f"- v7（档位抹平）：`{args.root}`；v3（档位可见）：`{args.v3_root}`"
    )
    lines.append(f"- 种子：{seeds}；共有条件：{shared_labels}")
    lines.append(
        "- 场景来自 v3 已冻结的 scenario.jsonl，只把 `max_tokens` 改成常数 "
        "（见 `real_v7_summary.json` 的 `scenario_provenance`）；到达时刻、prompt、"
        "类别分配逐位相同。"
    )
    lines.append("")
    lines.append("## H7.1a 原口径：跨条件未配对比值（仅作对照）")
    lines.append("")
    lines.append("| 种子 | 条件 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in per_seed:
        lines.append(
            f"| {row['seed']} | {row['condition']} | {row['mean_response_ratio']} | "
            f"{row['p95_response_ratio']} | {row['long_p99_wait_ratio']} | "
            f"{row['jain_slowdown']} / {row['jain_slowdown_ref']} | {row['verdict']} |"
        )
    lines.append("")
    lines.append(
        f"- 均值比全部落在 {list(H7_1_RATIO_BAND)} 内 = {h71a_in_band}；"
        f"无严格胜出 = {h71a_no_strict}；H7.1a = {h71a}"
    )
    lines.append(
        "- 未配对比值含完整的服务时间实现噪声（v3 实测 fifo 响应均值极差 42.1%），"
        "本节不作为主判定。"
    )
    lines.append("")
    lines.append("## H7.1b 主判定：v7 服务实现上的配对重放")
    lines.append("")
    if main_paired:
        lines.append("| 服务实现 | 策略 | 均值比 | P95 比 | 长 P99 比 | 判定 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for row in main_paired:
            lines.append(
                f"| {row.get('realization')} | {row.get('policy')} | {row.get('mean_ratio')} | "
                f"{row.get('p95_ratio')} | {row.get('long_p99_ratio')} | {row.get('verdict')} |"
            )
        lines.append("")
        lines.append(
            f"- 均值比全部落在 {list(H7_1_RATIO_BAND)} 内 = {h71b_in_band}；"
            f"无严格胜出 = {h71b_no_strict}；**H7.1b = {h71b}**"
        )
    else:
        lines.append(
            f"- 缺少 `{args.replay_paired}`，H7.1b 无法判定（先跑 "
            "`python -m benchmark.real_replay --root docs-4v4/results-v2/real-v7 ...`）。"
        )
    lines.append("")
    lines.append("## H7.5 阳性对照：v3（档位可见）的配对均值比")
    lines.append("")
    if v3_main_paired:
        lines.append("| 服务实现 | 策略 | 均值比 | 判定 |")
        lines.append("| --- | --- | --- | --- |")
        for row in v3_main_paired:
            lines.append(
                f"| {row.get('realization')} | {row.get('policy')} | {row.get('mean_ratio')} | "
                f"{row.get('verdict')} |"
            )
        lines.append("")
        lines.append(
            f"- 阈值：全部 ≤ {H7_5_MAX_V3_PAIRED_MEAN_RATIO}；H7.5 = {h75}。"
            "若不成立，H7.1b 的成立不能归因于档位信息缺失，E7 判为不可解释。"
        )
    else:
        lines.append(
            f"- 缺少 `{args.v3_replay_paired}`，H7.5 无法判定（先跑 "
            "`python -m benchmark.real_replay --root docs-4v4/results-v2/real-v3 ...`）。"
        )
    lines.append("")
    lines.append("## H7.2 操纵检验：负载仍然异质")
    lines.append("")
    lines.append("| 种子 | 条件 | 服务 CV | short 服务均值 | medium 服务均值 | long 服务均值 | long/short |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in manipulation:
        lines.append(
            f"| {row['seed']} | {row['condition']} | {row['service_cv']} | "
            f"{row['short_service_mean_ms']} | {row['medium_service_mean_ms']} | "
            f"{row['long_service_mean_ms']} | {row['long_over_short']} |"
        )
    lines.append("")
    lines.append(
        f"- 阈值：服务 CV ≥ {H7_2_MIN_SERVICE_CV}、long/short ≥ {H7_2_MIN_LONG_OVER_SHORT}；"
        f"按 {REFERENCE} 条件判定 = {h72}"
    )
    lines.append("")
    lines.append("## H7.3 估计器精度（hrrn_calibrated）")
    lines.append("")
    lines.append("| 种子 | v7 MAE | v7 服务均值 | v7 MAE/服务 | v3 MAE/服务 | v7/v3 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for row in accuracy:
        lines.append(
            f"| {row['seed']} | {row['v7_pred_mae_ms']} | {row['v7_service_mean_ms']} | "
            f"{row['v7_mae_over_service']} | {row['v3_mae_over_service']} | {row['over_v3']} |"
        )
    lines.append("")
    lines.append(
        f"- 阈值：v7 MAE/服务均值 ≥ {H7_3_MIN_MAE_OVER_SERVICE} 且 ≥ v3 同种子值的 "
        f"{H7_3_MIN_MAE_RATIO_VS_V3} 倍；判定 = {h73}"
    )
    lines.append("")
    lines.append("## H7.4 机会检验：v7 服务实现上的离线重放")
    lines.append("")
    if oracle_rows:
        lines.append("| 服务实现 | 策略 | 均值比 | P95 比 | 长 P99 比 | 判定 |")
        lines.append("| --- | --- | --- | --- | --- | --- |")
        for row in oracle_rows:
            lines.append(
                f"| {row.get('realization')} | {row.get('policy')} | {row.get('mean_ratio')} | "
                f"{row.get('p95_ratio')} | {row.get('long_p99_ratio')} | {row.get('verdict')} |"
            )
        lines.append("")
        lines.append(
            f"- 阈值：`{ORACLE_POLICY}` 的均值比全部 ≤ {H7_4_MAX_ORACLE_MEAN_RATIO}；"
            f"判定 = {h74}"
        )
    else:
        lines.append(
            f"- 缺少 `{args.replay_paired}`，H7.4 无法判定（先跑 "
            "`python -m benchmark.real_replay --root docs-4v4/results-v2/real-v7 ...`）。"
        )
    lines.append("")
    lines.append("## v3 与 v7 的同条件对照")
    lines.append("")
    lines.append("| 种子 | 条件 | v3 响应均值 | v7 响应均值 | v7/v3 | v3 预测 MAE | v7 预测 MAE |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in comparison:
        lines.append(
            f"| {row['seed']} | {row['condition']} | {row['v3_response_mean_ms']} | "
            f"{row['v7_response_mean_ms']} | {row['response_mean_ratio_v7_over_v3']} | "
            f"{row['v3_pred_mae_ms']} | {row['v7_pred_mae_ms']} |"
        )
    lines.append("")
    lines.append("## H7 判定")
    lines.append("")
    lines.append(f"- 主判定口径：`{table['main_criterion']}`")
    lines.append(f"- 可解释性（H7.2 与 H7.5 同时成立）：{table['interpretable']}")
    lines.append("")
    for key, value in table["hypotheses"].items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    lines.append("## 运行核验")
    lines.append("")
    lines.append("| 运行 | 请求/送达 | 状态码 | 后端错误 | clean | 仅成功口径响应均值 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for (seed, label), row in sorted(v7.items(), key=lambda item: (item[0][1], item[0][0])):
        success_only = row.get("success_only") or {}
        lines.append(
            f"| {label}/seed{seed} | {row.get('requests')}/{row.get('delivered')} | "
            f"{json.dumps(row.get('status_codes'), ensure_ascii=False)} | "
            f"{len(row.get('backend_errors') or [])} | {row.get('clean')} | "
            f"{success_only.get('response_mean_ms')} |"
        )
    lines.append("")
    (args.root / "real_v7_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[real-v7-report] 写入 {args.root / 'real_v7_report.md'}")
    for key, value in table["hypotheses"].items():
        print(f"[real-v7-report] {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
