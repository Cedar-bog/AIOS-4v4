"""L7 预注册检查：真实运行的服务时间是否与条件/执行顺序相关。

配对重放（benchmark/real_replay.py）依赖"服务时间向量与策略无关（可交换）"这一假设。
本模块按 AUDIT_v2.md §L7 写定的判定标准检验：

- H-L1：按 prompt_class 对各运行的 service_ms 做单因素方差分析（alpha=0.01），
  并报告组间最大/最小均值比；p<0.01 且比值>1.15 记为"服务时间与条件相关"。
- H-L2：按实际执行顺序（events.jsonl 首条 arrive 的 ts 排序）计算整体 service_ms
  中位数与序号的 Spearman 相关；rho<=-0.6 且 p<0.05 记为"存在系统性时间漂移"。

输出（默认 docs-4v4/results-v2/real-v3/）：
  service_check.md / service_check.json
"""

import argparse
import csv
import json
import statistics
from pathlib import Path
from typing import Any, Dict, List

from scipy import stats

DEFAULT_RUNS = [
    "seed0/fifo",
    "seed0/hrrn_sliding",
    "seed0/hrrn_calibrated",
    "seed0/shortest_calibrated",
    "seed1/fifo",
    "seed1/hrrn_sliding",
    "seed1/hrrn_calibrated",
    "seed1/shortest_calibrated",
]


def _first_arrive_ts(run_dir: Path) -> float:
    events = run_dir / "events.jsonl"
    if not events.exists():
        return float("inf")
    with events.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            payload = json.loads(line)
            if payload.get("event") == "arrive":
                return float(payload.get("ts", float("inf")))
    return float("inf")


def _read_requests(run_dir: Path) -> List[Dict[str, Any]]:
    path = run_dir / "requests.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _arrivals_ms(run_dir: Path) -> Dict[str, float]:
    events = run_dir / "events.jsonl"
    out: Dict[str, float] = {}
    if not events.exists():
        return out
    with events.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            payload = json.loads(line)
            if payload.get("event") != "arrive":
                continue
            rid = payload.get("bench_request_id")
            if rid and rid not in out:
                out[rid] = float(payload["ts"]) * 1000.0
    return out


def _fifo_mean_response(arrivals: Dict[str, float], service: Dict[str, float]) -> float:
    items = sorted(
        (arrivals[rid], service[rid]) for rid in service if rid in arrivals
    )
    clock = None
    total = 0.0
    for arrive, duration in items:
        start = arrive if clock is None else max(arrive, clock)
        clock = start + duration
        total += clock - arrive
    return total / len(items) if items else float("nan")


def main() -> int:
    parser = argparse.ArgumentParser(description="L7 服务时间可交换性 / 时间漂移检查")
    parser.add_argument("--root", type=Path, default=Path("docs-4v4/results-v2/real-v3"))
    parser.add_argument("--runs", nargs="*", default=DEFAULT_RUNS)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--replay-runs",
        type=Path,
        default=Path("docs-4v4/results-v2/real-replay-v3/replay_runs.csv"),
    )
    args = parser.parse_args()

    out_dir = args.out or args.root
    out_dir.mkdir(parents=True, exist_ok=True)

    runs = []
    for name in args.runs:
        run_dir = args.root / name
        rows = _read_requests(run_dir)
        served = [row for row in rows if row.get("service_ms") not in (None, "")]
        runs.append({
            "run": name,
            "dir": run_dir,
            "order_ts": _first_arrive_ts(run_dir),
            "n": len(served),
            "rows": served,
        })
    runs.sort(key=lambda item: item["order_ts"])
    for index, item in enumerate(runs, start=1):
        item["order"] = index

    classes = sorted({row["prompt_class"] for item in runs for row in item["rows"]})

    per_run: List[Dict[str, Any]] = []
    for item in runs:
        service = [float(row["service_ms"]) for row in item["rows"]]
        entry: Dict[str, Any] = {
            "run": item["run"],
            "order": item["order"],
            "order_ts": item["order_ts"],
            "n": item["n"],
            "service_median": statistics.median(service) if service else None,
            "service_mean": statistics.fmean(service) if service else None,
            "classes": {},
        }
        for cls in classes:
            values = [float(row["service_ms"]) for row in item["rows"] if row["prompt_class"] == cls]
            entry["classes"][cls] = {
                "n": len(values),
                "mean": statistics.fmean(values) if values else None,
                "median": statistics.median(values) if values else None,
            }
        arrivals = _arrivals_ms(item["dir"])
        service_by_id = {
            row["request_id"]: float(row["service_ms"]) for row in item["rows"]
        }
        arrival_values = [arrivals[rid] for rid in service_by_id if rid in arrivals]
        entry["service_total_ms"] = sum(service)
        entry["arrival_span_ms"] = (
            max(arrival_values) - min(arrival_values) if arrival_values else None
        )
        entry["fifo_response_mean_recomputed"] = _fifo_mean_response(arrivals, service_by_id)
        entry["linear_approx_ms"] = (
            entry["service_total_ms"] / 2.0
            - entry["arrival_span_ms"] / 2.0
            + entry["service_mean"]
            if entry["arrival_span_ms"] is not None
            else None
        )
        per_run.append(entry)

    h_l1: Dict[str, Any] = {}
    for cls in classes:
        groups = [
            [float(row["service_ms"]) for row in item["rows"] if row["prompt_class"] == cls]
            for item in runs
        ]
        groups = [group for group in groups if group]
        means = [statistics.fmean(group) for group in groups]
        f_stat, p_value = stats.f_oneway(*groups)
        kw_stat, kw_p = stats.kruskal(*groups)
        ratio = max(means) / min(means) if means and min(means) > 0 else None
        h_l1[cls] = {
            "f": float(f_stat),
            "p": float(p_value),
            "kruskal_h": float(kw_stat),
            "kruskal_p": float(kw_p),
            "mean_min": min(means),
            "mean_max": max(means),
            "max_min_ratio": ratio,
            "related": bool(p_value < 0.01 and ratio is not None and ratio > 1.15),
        }

    medians = [entry["service_median"] for entry in per_run]
    orders = [entry["order"] for entry in per_run]
    rho, rho_p = stats.spearmanr(orders, medians)
    h_l2 = {
        "spearman_rho": float(rho),
        "p": float(rho_p),
        "drift": bool(rho <= -0.6 and rho_p < 0.05),
    }

    per_class_drift = {}
    for cls in classes:
        values = [entry["classes"][cls]["median"] for entry in per_run]
        if any(value is None for value in values):
            continue
        cls_rho, cls_p = stats.spearmanr(orders, values)
        per_class_drift[cls] = {"spearman_rho": float(cls_rho), "p": float(cls_p)}

    replay_fifo: Dict[str, float] = {}
    if args.replay_runs.exists():
        with args.replay_runs.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if row["policy"] == "fifo":
                    replay_fifo[row["realization"]] = float(row["response_mean"])
    for entry in per_run:
        reference = replay_fifo.get(entry["run"])
        entry["replay_fifo_response_mean"] = reference
        entry["recompute_vs_replay_rel_err_pct"] = (
            (entry["fifo_response_mean_recomputed"] - reference) / reference * 100.0
            if reference
            else None
        )

    amplification: Dict[str, Any] = {}
    for seed in sorted({entry["run"].split("/")[0] for entry in per_run}):
        items = [entry for entry in per_run if entry["run"].startswith(seed + "/")]
        totals = [entry["service_total_ms"] for entry in items]
        responses = [entry["fifo_response_mean_recomputed"] for entry in items]
        if len(items) < 2 or max(totals) <= min(totals):
            continue
        total_range = max(totals) - min(totals)
        response_range = max(responses) - min(responses)
        slope, _ = statistics.linear_regression(totals, responses)
        amplification[seed] = {
            "n": len(items),
            "service_total_range_ms": total_range,
            "service_total_range_pct": total_range / statistics.fmean(totals) * 100.0,
            "fifo_response_range_ms": response_range,
            "fifo_response_range_pct": response_range / statistics.fmean(responses) * 100.0,
            "ols_slope": slope,
            "two_point_slope": response_range / total_range,
            "relative_amplification": (
                response_range / statistics.fmean(responses)
            ) / (total_range / statistics.fmean(totals)),
        }

    summary = {
        "root": str(args.root),
        "runs": [entry["run"] for entry in per_run],
        "per_run": per_run,
        "H_L1": h_l1,
        "H_L2": h_l2,
        "H_L2_per_class": per_class_drift,
        "amplification": amplification,
    }
    (out_dir / "service_check.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# L7 服务时间可交换性 / 时间漂移检查")
    lines.append("")
    lines.append(f"- 根目录：`{args.root}`；运行按 `events.jsonl` 首条 `arrive` 的 ts 排序")
    lines.append("- 判定标准在读取数据前写定（AUDIT_v2.md §L7）")
    lines.append("")
    lines.append("## 逐运行服务时间（ms）")
    lines.append("")
    header = "| 序号 | 运行 | n | 整体中位 | 整体均值 | " + " | ".join(
        f"{cls} n / 均值 / 中位" for cls in classes
    ) + " |"
    lines.append(header)
    lines.append("| --- | --- | --- | --- | --- | " + " | ".join("---" for _ in classes) + " |")
    for entry in per_run:
        cells = []
        for cls in classes:
            info = entry["classes"][cls]
            cells.append(
                f"{info['n']} / {info['mean']:.1f} / {info['median']:.1f}"
                if info["mean"] is not None else "-"
            )
        lines.append(
            f"| {entry['order']} | {entry['run']} | {entry['n']} | "
            f"{entry['service_median']:.1f} | {entry['service_mean']:.1f} | "
            + " | ".join(cells) + " |"
        )
    lines.append("")
    lines.append("## H-L1 服务时间可交换性（按类别，单因素方差分析）")
    lines.append("")
    lines.append("| 类别 | F | p | Kruskal H | Kruskal p | 组均值 min | 组均值 max | max/min | 判定 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for cls, info in h_l1.items():
        verdict = "与条件相关" if info["related"] else "未见条件相关"
        lines.append(
            f"| {cls} | {info['f']:.3f} | {info['p']:.4g} | {info['kruskal_h']:.3f} | "
            f"{info['kruskal_p']:.4g} | {info['mean_min']:.1f} | {info['mean_max']:.1f} | "
            f"{info['max_min_ratio']:.3f} | {verdict} |"
        )
    lines.append("")
    lines.append("## H-L2 时间漂移（整体 service_ms 中位数 vs 执行序号）")
    lines.append("")
    lines.append(f"- Spearman rho = {h_l2['spearman_rho']:.3f}，p = {h_l2['p']:.4g}"
                 f" → {'存在系统性漂移' if h_l2['drift'] else '未见系统性漂移'}")
    for cls, info in per_class_drift.items():
        lines.append(f"- {cls}：rho = {info['spearman_rho']:.3f}，p = {info['p']:.4g}")
    lines.append("")
    lines.append("## 饱和放大（机制）：服务时间总量 → FIFO 响应均值")
    lines.append("")
    lines.append(
        "用每份实现自己的到达时刻与 service_ms 重新按 FIFO 推演（C=1），"
        "并与 `replay_runs.csv` 的 fifo 响应均值交叉核对；"
        "线性近似为 `S_total/2 − 到达跨度/2 + 服务均值`。"
    )
    lines.append("")
    lines.append(
        "| 序号 | 运行 | S_total ms | 到达跨度 ms | 利用率 | 精确 FIFO 响应均值 | "
        "重放 fifo 响应均值 | 相对差 % | 线性近似 ms |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for entry in per_run:
        span = entry["arrival_span_ms"]
        util = entry["service_total_ms"] / span if span else None
        replay_value = entry["replay_fifo_response_mean"]
        rel = entry["recompute_vs_replay_rel_err_pct"]
        lines.append(
            f"| {entry['order']} | {entry['run']} | {entry['service_total_ms']:.1f} | "
            f"{span:.1f} | {util:.3f} | {entry['fifo_response_mean_recomputed']:.1f} | "
            f"{replay_value if replay_value is not None else '-'} | "
            f"{rel:.3f} | {entry['linear_approx_ms']:.1f} |"
            if span and rel is not None
            else f"| {entry['order']} | {entry['run']} | {entry['service_total_ms']:.1f} | - | - | "
                 f"{entry['fifo_response_mean_recomputed']:.1f} | - | - | - |"
        )
    lines.append("")
    lines.append("| 种子 | 实现数 | S_total 极差 ms | S_total 极差 % | FIFO 响应极差 ms | "
                 "FIFO 响应极差 % | OLS 斜率 | 两点斜率 | 相对放大倍数 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for seed, info in amplification.items():
        lines.append(
            f"| {seed} | {info['n']} | {info['service_total_range_ms']:.1f} | "
            f"{info['service_total_range_pct']:.2f} | {info['fifo_response_range_ms']:.1f} | "
            f"{info['fifo_response_range_pct']:.2f} | {info['ols_slope']:.3f} | "
            f"{info['two_point_slope']:.3f} | {info['relative_amplification']:.2f} |"
        )
    lines.append("")
    (out_dir / "service_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[service-check] 写入 {out_dir}")
    for cls, info in h_l1.items():
        print(
            f"[service-check] H-L1 {cls}: F={info['f']:.3f} p={info['p']:.4g} "
            f"ratio={info['max_min_ratio']:.3f} related={info['related']}"
        )
    print(
        f"[service-check] H-L2: rho={h_l2['spearman_rho']:.3f} p={h_l2['p']:.4g} "
        f"drift={h_l2['drift']}"
    )
    for seed, info in amplification.items():
        print(
            f"[service-check] 放大 {seed}: S_total 极差 {info['service_total_range_pct']:.2f}% "
            f"→ 响应极差 {info['fifo_response_range_pct']:.2f}%，"
            f"斜率 {info['ols_slope']:.3f}，放大 {info['relative_amplification']:.2f}×"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
