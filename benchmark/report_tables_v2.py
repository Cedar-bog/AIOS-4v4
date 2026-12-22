"""从 v2 汇总 CSV 生成 Markdown 表格，供最终报告引用。"""

import argparse
import csv
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def f(value: Any, digits: int = 1) -> str:
    if value in (None, ""):
        return "—"
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def pct(value: Optional[str], digits: int = 1) -> str:
    if value in (None, ""):
        return "—"
    return f"{float(value):+.{digits}f}%"


def avg_ci(row: Optional[Dict[str, str]], key: str, digits: int = 1, scale: float = 1.0) -> str:
    if not row:
        return "—"
    avg = row.get(f"{key}_avg")
    ci = row.get(f"{key}_ci")
    if avg in (None, ""):
        return "—"
    value = float(avg) / scale
    half = float(ci) / scale if ci not in (None, "") else 0.0
    return f"{value:,.{digits}f} ± {half:,.{digits}f}"


def markdown_table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def find(rows: List[Dict[str, str]], **conditions: str) -> Optional[Dict[str, str]]:
    for row in rows:
        if all(row.get(key) == value for key, value in conditions.items()):
            return row
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("docs-4v4/results-v2"))
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/tables_v2.md"))
    args = parser.parse_args()

    mock = read_csv(args.results / "mock_aggregate.csv")
    paired = read_csv(args.results / "mock_paired.csv")
    winners = read_csv(args.results / "mock_winners.csv")
    trace = read_csv(args.results / "trace_aggregate.csv")
    trace_paired = read_csv(args.results / "trace_paired.csv")
    trace_winners = read_csv(args.results / "trace_winners.csv")

    parts: List[str] = ["# v2 结果表格", ""]

    # 1. mechanism
    parts.append("## 1. 机制消融（合成负载，10 种子，均值 ± 95% CI）")
    parts.append("")
    for config in ("v2_continuous_steady", "v2_continuous_overload"):
        parts.append(f"### {config}")
        rows = []
        for variant in ("original", "notify", "batched", "bounded_fifo"):
            row = find(mock, experiment="mechanism", config=config, variant=variant)
            if not row:
                continue
            rows.append([
                variant,
                avg_ci(row, "response_ms_mean"),
                f(row.get("response_ms_p50_avg")),
                avg_ci(row, "response_ms_p95"),
                f(row.get("response_ms_p99_avg")),
                avg_ci(row, "queue_wait_ms_mean"),
                avg_ci(row, "goodput_rps", 2),
                f(row.get("total_completion_ms_avg")),
                f(row.get("peak_concurrency_avg"), 1),
                f(row.get("jain_slowdown_avg"), 3),
                f(row.get("long_p99_queue_wait_ms_avg")),
                f(row.get("notify_lag_ms_mean_avg")),
                f(row.get("batch_wait_ms_mean_avg")),
            ])
        parts.append(markdown_table(
            ["方法", "响应均值 ms", "P50 ms", "P95 ms", "P99 ms", "排队均值 ms",
             "有效吞吐 req/s", "完成时间 ms", "峰值并发", "Jain(slowdown)",
             "长请求 P99 排队 ms", "notify_lag 均值 ms", "batch_wait 均值 ms"],
            rows,
        ))
        parts.append("")

    # 2. policies
    parts.append("## 2. 选择策略对比（合成负载，C=8，10 种子）")
    parts.append("")
    for config in ("v2_continuous_steady", "v2_continuous_overload"):
        parts.append(f"### {config}")
        rows = []
        for variant in ("fifo", "shortest", "hrrn", "aging_shortest", "mlfq", "oracle_shortest"):
            row = find(mock, experiment="policies", config=config, variant=variant)
            if not row:
                continue
            rows.append([
                variant,
                avg_ci(row, "response_ms_mean"),
                f(row.get("response_ms_p50_avg")),
                avg_ci(row, "response_ms_p95"),
                f(row.get("response_ms_p99_avg")),
                avg_ci(row, "queue_wait_ms_mean"),
                f(row.get("queue_wait_ms_p95_avg")),
                avg_ci(row, "goodput_rps", 2),
                f(row.get("jain_slowdown_avg"), 3),
                avg_ci(row, "long_p99_queue_wait_ms"),
                f(row.get("long_max_queue_wait_ms_avg")),
                f(row.get("pred_abs_error_ms_mean_avg")),
                f(row.get("pred_abs_error_ms_p95_avg")),
                f(row.get("pred_measured_mae_mean_avg")),
            ])
        parts.append(markdown_table(
            ["策略", "响应均值 ms", "P50 ms", "P95 ms", "P99 ms", "排队均值 ms",
             "排队 P95 ms", "有效吞吐 req/s", "Jain(slowdown)", "长请求 P99 排队 ms",
             "长请求最大排队 ms", "预测绝对误差均值 ms", "预测绝对误差 P95 ms",
             "对计划服务 MAE ms"],
            rows,
        ))
        parts.append("")

    # paired vs fifo
    parts.append("### 策略相对 FIFO 的配对差值（仅列关键指标）")
    parts.append("")
    key_metrics = [
        ("response_ms_mean", "响应均值 ms"),
        ("response_ms_p95", "响应 P95 ms"),
        ("long_p99_queue_wait_ms", "长请求 P99 排队 ms"),
        ("jain_slowdown", "Jain slowdown"),
        ("goodput_rps", "有效吞吐"),
    ]
    for config in ("v2_continuous_steady", "v2_continuous_overload"):
        parts.append(f"#### {config}")
        rows = []
        for variant in ("shortest", "hrrn", "aging_shortest", "mlfq", "oracle_shortest"):
            for metric, label in key_metrics:
                row = find(paired, experiment="policies", config=config, variant=variant, metric=metric)
                if not row:
                    continue
                ci = "—"
                if row.get("ci95_low") not in (None, "") and row.get("ci95_high") not in (None, ""):
                    ci = f"[{f(row['ci95_low'])} , {f(row['ci95_high'])}]"
                rows.append([
                    variant, label, f(row.get("mean_delta")), ci, pct(row.get("rel_delta_pct")),
                ])
        parts.append(markdown_table(["策略", "指标", "差值均值", "95% CI", "相对变化"], rows))
        parts.append("")

    # winners
    parts.append("## 3. 预设胜出标准判定（选择策略与敏感性相对 FIFO）")
    parts.append("")
    if winners:
        rows = []
        for row in winners:
            rows.append([
                row.get("experiment"), row.get("config"), row.get("variant"),
                f(row.get("mean_response_ratio"), 3),
                f(row.get("p95_response_ratio"), 3),
                f(row.get("long_p99_wait_ratio"), 3),
                f(row.get("jain_slowdown_avg"), 3),
                f(row.get("jain_slowdown_ref"), 3),
                row.get("verdict"),
            ])
        parts.append(markdown_table(
            ["实验", "配置", "策略", "均值响应/FIFO", "P95/FIFO", "长P99/FIFO",
             "Jain", "FIFO Jain", "判定"],
            rows,
        ))
        parts.append("")

    # sensitivity
    parts.append("## 4. 组成敏感性（rho=1.2，C=8，5 种子）")
    parts.append("")
    rows = []
    for config in ("v2_continuous_short_heavy", "v2_continuous_long_heavy"):
        for variant in ("fifo", "shortest", "hrrn", "aging_shortest", "mlfq"):
            row = find(mock, experiment="sensitivity", config=config, variant=variant)
            if not row:
                continue
            rows.append([
                config.replace("v2_continuous_", ""), variant,
                avg_ci(row, "response_ms_mean"),
                avg_ci(row, "response_ms_p95"),
                f(row.get("long_p99_queue_wait_ms_avg")),
                f(row.get("long_max_queue_wait_ms_avg")),
                f(row.get("jain_slowdown_avg"), 3),
                avg_ci(row, "goodput_rps", 2),
                f(row.get("pred_measured_mae_mean_avg")),
            ])
    parts.append(markdown_table(
        ["配置", "策略", "响应均值 ms", "P95 ms", "长请求 P99 排队 ms",
         "长请求最大排队 ms", "Jain(slowdown)", "有效吞吐 req/s", "预测 MAE ms"],
        rows,
    ))
    parts.append("")

    # multi step
    parts.append("## 5. 多步任务机制消融（5 种子）")
    parts.append("")
    rows = []
    for variant in ("original", "notify", "batched", "bounded_fifo"):
        row = find(mock, experiment="multi_step", config="v2_continuous_multi_step", variant=variant)
        if not row:
            continue
        rows.append([
            variant,
            avg_ci(row, "response_ms_mean"),
            avg_ci(row, "response_ms_p95"),
            f(row.get("task_response_mean_avg")),
            f(row.get("task_response_p95_avg")),
            avg_ci(row, "goodput_rps", 2),
            f(row.get("total_completion_ms_avg")),
            f(row.get("peak_concurrency_avg"), 1),
            f(row.get("jain_slowdown_avg"), 3),
        ])
    parts.append(markdown_table(
        ["方法", "请求响应均值 ms", "响应 P95 ms", "任务完成均值 ms", "任务完成 P95 ms",
         "有效吞吐 req/s", "完成时间 ms", "峰值并发", "Jain(slowdown)"],
        rows,
    ))
    parts.append("")

    # trace
    parts.append("## 6. 公开 Azure trace 重放（10 种子，C=4，均值 ± 95% CI）")
    parts.append("")
    for trace_name in ("azure_code.csv", "azure_conv.csv"):
        parts.append(f"### {trace_name}")
        for util in (0.65, 0.85, 1.0, 1.5):
            rows = []
            for policy in ("batched_fifo", "fifo", "shortest", "hrrn", "aging_shortest", "mlfq", "oracle_shortest"):
                row = None
                for candidate in trace:
                    if (candidate.get("trace") == trace_name
                            and abs(float(candidate.get("utilization", -1)) - util) < 1e-9
                            and candidate.get("policy") == policy):
                        row = candidate
                        break
                if not row:
                    continue
                rows.append([
                    policy,
                    avg_ci(row, "mean_response_s", 3),
                    f(row.get("p95_response_s_avg"), 3),
                    f(row.get("p99_response_s_avg"), 3),
                    f(row.get("mean_wait_s_avg"), 3),
                    f(row.get("long_p99_wait_s_avg"), 3),
                    f(row.get("mean_slowdown_avg"), 2),
                    f(row.get("jain_slowdown_avg"), 3),
                    f(row.get("throughput_rps_avg"), 2),
                    f(row.get("makespan_s_avg"), 1),
                ])
            if not rows:
                continue
            parts.append(f"#### rho={util}")
            parts.append(markdown_table(
                ["策略", "平均响应 s", "P95 s", "P99 s", "平均等待 s", "长请求 P99 等待 s",
                 "平均 slowdown", "Jain(slowdown)", "吞吐 req/s", "makespan s"],
                rows,
            ))
            parts.append("")

    parts.append("## 7. Trace 预设胜出判定")
    parts.append("")
    if trace_winners:
        rows = []
        for row in trace_winners:
            if row.get("variant") == "batched_fifo":
                continue
            rows.append([
                row.get("config"), row.get("variant"),
                f(row.get("mean_response_ratio"), 3),
                f(row.get("p95_response_ratio"), 3),
                f(row.get("long_p99_wait_ratio"), 3),
                f(row.get("jain_slowdown_avg"), 3),
                f(row.get("jain_slowdown_ref"), 3),
                row.get("verdict"),
            ])
        parts.append(markdown_table(
            ["场景", "策略", "均值响应/FIFO", "P95/FIFO", "长P99/FIFO",
             "Jain", "FIFO Jain", "判定"],
            rows,
        ))
        parts.append("")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"written {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
