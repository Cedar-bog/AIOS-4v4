"""clock_audit 全量复核的两项敏感性：污染运行与硬编码结论。

`benchmark/clock_audit.py` 在 E2 只完成 44 次运行时跑过一次（`clock_audit.md`），
E2 全部 300 次运行完成后又跑了一次（`clock_audit_full.md`）。两处需要单独处理：

1. 审计项 A3（"对计划服务时间的 MAE 与对实测服务时间的 MAE 几乎相同"）在全量数据上
   不再成立：`noisy_0.3` 的两种口径差 8.78%、`sliding` 差 1.39%。需要判断差异来自
   3 次被进程级停顿污染的运行（保真度 > 1.05）还是来自口径本身。
2. `_jain_markdown` 里"分布很宽的运行伪影标准差可达 0.015~0.025"是写死在代码里的
   文字，不随数据变化；全量数据上配置级伪影标准差最大只有 0.0047。
3. 44 次运行版本的相位锯齿上界是 +16.2 ms 递减到 +5.7 ms；全量数据里同一张表的上界
   被 3 次污染运行拉到 +4.4 s，需要判断剔除后锯齿是否复原。

本脚本只读已写出的 CSV，不重跑任何实验，也不修改 `clock_audit.py`。

输出：
  docs-4v4/results-v2/clock_audit_full_sensitivity.json
  docs-4v4/results-v2/clock_audit_full_sensitivity.md
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import median
from typing import Any, Dict, List

from benchmark.clock_audit import _load_rows, _num, lattice_check, mae_table

DEFAULT_REQUESTS = Path("docs-4v4/results-v2/info/requests.csv")
DEFAULT_AUDIT_CSV = Path("docs-4v4/results-v2/clock_audit_full.csv")
DEFAULT_OUT = Path("docs-4v4/results-v2/clock_audit_full_sensitivity")
TICK_MS = 15.625


def _fidelity_by_run(rows: List[Dict[str, Any]]) -> Dict[str, float]:
    service: Dict[str, float] = {}
    planned: Dict[str, float] = {}
    for row in rows:
        key = row.get("key") or ""
        service[key] = service.get(key, 0.0) + float(row["service_ms"])
        planned[key] = planned.get(key, 0.0) + float(row["planned_service_ms"])
    return {key: service[key] / max(1e-9, planned[key]) for key in service}


def _equality_share(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = 0
    equal = 0
    for row in rows:
        response = float(row["response_ms"])
        service = float(row["service_ms"])
        queue = float(row["queue_wait_ms"])
        total += 1
        if abs((response - service) - queue) < 1e-6:
            equal += 1
    return {
        "n": total,
        "equal": equal,
        "share_pct": round(100.0 * equal / total, 2) if total else None,
    }


def _phase_bounds(rows: List[Dict[str, Any]], tick_ms: float, bins: int = 8) -> List[Dict[str, Any]]:
    """相位分箱的稳健边界：最小值是确定性锯齿，最大值会被偶发停顿污染，所以同时给分位数。"""
    buckets: Dict[int, List[float]] = {}
    for row in rows:
        planned = _num(row.get("planned_service_ms"))
        service = _num(row.get("service_ms"))
        if planned is None or service is None:
            continue
        index = int(round((planned % tick_ms) / (tick_ms / bins)))
        buckets.setdefault(index, []).append(service - planned)
    result = []
    for index in sorted(buckets):
        values = sorted(buckets[index])
        count = len(values)
        result.append({
            "phase_bin": index,
            "phase_ms": round(index * tick_ms / bins, 3),
            "n": count,
            "min_ms": round(values[0], 3),
            "p01_ms": round(values[int(0.01 * count)], 3),
            "p50_ms": round(values[count // 2], 3),
            "p99_ms": round(values[int(0.99 * count)], 3),
            "p999_ms": round(values[int(0.999 * count)], 3),
            "max_ms": round(values[-1], 3),
        })
    return result


def _tail_share(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    gaps = [
        float(row["service_ms"]) - float(row["planned_service_ms"])
        for row in rows
        if row.get("service_ms") and row.get("planned_service_ms")
    ]
    total = len(gaps)
    result: Dict[str, Any] = {"n": total}
    for threshold in (20.0, 100.0, 1000.0):
        count = sum(1 for value in gaps if value > threshold)
        result[f"over_{int(threshold)}ms"] = count
        result[f"over_{int(threshold)}ms_pct"] = round(100.0 * count / total, 3) if total else None
    return result


def _pooled_gap(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    gaps = sorted(
        float(row["service_ms"]) - float(row["planned_service_ms"])
        for row in rows
        if row.get("service_ms") and row.get("planned_service_ms")
    )
    if not gaps:
        return {"n": 0}
    count = len(gaps)
    return {
        "n": count,
        "min_ms": round(gaps[0], 3),
        "p10_ms": round(gaps[int(0.1 * count)], 3),
        "median_ms": round(gaps[count // 2], 3),
        "p90_ms": round(gaps[int(0.9 * count)], 3),
        "p99_ms": round(gaps[int(0.99 * count)], 3),
        "max_ms": round(gaps[-1], 3),
    }


def _jain_shifts(path: Path, threshold: float) -> Dict[str, Any]:
    with path.open(encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("phase") == "independent"]
    shifts = [(row["group"], float(row["jain_slowdown_max_shift"])) for row in rows]
    over = [item for item in shifts if item[1] > threshold]
    values = sorted(value for _, value in shifts)
    return {
        "runs": len(shifts),
        "threshold": threshold,
        "n_over": len(over),
        "share_pct": round(100.0 * len(over) / len(shifts), 2) if shifts else None,
        "median": round(median(values), 4) if values else None,
        "p90": round(values[int(0.9 * (len(values) - 1))], 4) if values else None,
        "max": round(values[-1], 4) if values else None,
        "over_examples": sorted(over, key=lambda item: -item[1])[:8],
    }


def analyze(requests: Path, audit_csv: Path, threshold: float) -> Dict[str, Any]:
    rows = _load_rows([requests])
    fidelity = _fidelity_by_run(rows)
    flagged = sorted(
        ((key, round(value, 4)) for key, value in fidelity.items() if value > threshold),
        key=lambda item: -item[1],
    )
    flagged_keys = {key for key, _ in flagged}
    clean = [row for row in rows if (row.get("key") or "") not in flagged_keys]

    return {
        "requests": str(requests),
        "audit_csv": str(audit_csv),
        "fidelity_threshold": threshold,
        "runs": len(fidelity),
        "flagged_runs": [{"key": key, "fidelity": value} for key, value in flagged],
        "mae_all": mae_table(rows),
        "mae_clean": mae_table(clean),
        "lattice_all": lattice_check(rows, TICK_MS),
        "lattice_clean": lattice_check(clean, TICK_MS),
        "equality_all": _equality_share(rows),
        "equality_clean": _equality_share(clean),
        "gap_all": _pooled_gap(rows),
        "gap_clean": _pooled_gap(clean),
        "tail_all": _tail_share(rows),
        "tail_clean": _tail_share(clean),
        "phase_all": _phase_bounds(rows, TICK_MS),
        "phase_clean": _phase_bounds(clean, TICK_MS),
        "jain_shift": _jain_shifts(audit_csv, 0.05),
    }


def _mae_markdown(title: str, table: List[Dict[str, Any]]) -> List[str]:
    lines = [f"### {title}", "", "| 估计器 | n | MAE(计划) | MAE(实测) | 相对均值(计划) | 相对均值(实测) | 差异 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for row in table:
        lines.append(
            f"| {row['predictor']} | {row['n']} | {row['mae_plan_ms']} | {row['mae_measured_ms']} | "
            f"{row['rel_plan']} | {row['rel_measured']} | {row['abs_diff_pct']}% |"
        )
    lines.append("")
    return lines


def render(result: Dict[str, Any]) -> str:
    lines = ["# clock_audit 全量复核的敏感性", ""]
    lines.append(f"- 逐请求记录：`{result['requests']}`（{result['runs']} 次运行）")
    lines.append(f"- 蒙特卡洛结果：`{result['audit_csv']}`")
    lines.append(f"- 污染判据：单次运行的 实测平均服务 / 计划平均服务 > {result['fidelity_threshold']}")
    lines.append("")
    lines.append("## 一、被标记的运行")
    lines.append("")
    if result["flagged_runs"]:
        for item in result["flagged_runs"]:
            lines.append(f"- `{item['key']}`：保真度 {item['fidelity']}")
    else:
        lines.append("- 无")
    lines.append("")
    lines.append("## 二、审计项 A3：两种口径的 MAE 差异")
    lines.append("")
    lines.extend(_mae_markdown("全部运行", result["mae_all"]))
    lines.extend(_mae_markdown("剔除被标记运行后", result["mae_clean"]))
    lines.append("## 三、开销截断与 `response − service == queue_wait`")
    lines.append("")
    for label, lattice, equality in (
        ("全部运行", result["lattice_all"], result["equality_all"]),
        ("剔除被标记运行后", result["lattice_clean"], result["equality_clean"]),
    ):
        overhead = lattice.get("overhead", {})
        lines.append(
            f"- {label}：开销记为恰好 0 的 {overhead.get('zero_count')} / {overhead.get('n')}"
            f"（{overhead.get('zero_share_pct')}%），小于一个节拍的 {overhead.get('subtick_count')}"
            f"（{overhead.get('subtick_share_pct')}%），负值 {overhead.get('negative_count')}；"
            f"`response − service == queue_wait` 恰好相等 {equality['equal']} / {equality['n']}"
            f"（{equality['share_pct']}%）。"
        )
    lines.append("")
    lines.append("## 四、`实测 − 计划` 的合并分布与相位锯齿")
    lines.append("")
    for label, gap, tail, phase in (
        ("全部运行", result["gap_all"], result["tail_all"], result["phase_all"]),
        ("剔除被标记运行后", result["gap_clean"], result["tail_clean"], result["phase_clean"]),
    ):
        lines.append(
            f"### {label}：{gap['n']} 条，min {gap['min_ms']} / P10 {gap['p10_ms']} / "
            f"中位 {gap['median_ms']} / P90 {gap['p90_ms']} / P99 {gap['p99_ms']} / max {gap['max_ms']} ms"
        )
        lines.append("")
        lines.append(
            f"- 缺口超过 20 ms 的 {tail['over_20ms']} 条（{tail['over_20ms_pct']}%）、"
            f"超过 100 ms 的 {tail['over_100ms']} 条（{tail['over_100ms_pct']}%）、"
            f"超过 1000 ms 的 {tail['over_1000ms']} 条（{tail['over_1000ms_pct']}%）。"
        )
        lines.append("")
        lines.append("| 相位箱 | 相位(ms) | n | min | P1 | P50 | P99 | P99.9 | max |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in phase:
            lines.append(
                f"| {row['phase_bin']} | {row['phase_ms']} | {row['n']} | {row['min_ms']} | "
                f"{row['p01_ms']} | {row['p50_ms']} | {row['p99_ms']} | {row['p999_ms']} | {row['max_ms']} |"
            )
        lines.append("")
    lines.append("## 五、单次运行 Jain 偏移超过 0.05 的运行数")
    lines.append("")
    shift = result["jain_shift"]
    lines.append(
        f"- {shift['runs']} 次运行（逐请求独立相位）里 {shift['n_over']} 次（{shift['share_pct']}%）"
        f"的最大偏移超过 {shift['threshold']}；偏移中位 {shift['median']}、P90 {shift['p90']}、"
        f"最大 {shift['max']}。"
    )
    for group, value in shift["over_examples"]:
        lines.append(f"- `{group}`：{value}")
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=Path, default=DEFAULT_REQUESTS)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--fidelity-threshold", type=float, default=1.05)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    result = analyze(args.requests, args.audit_csv, args.fidelity_threshold)
    args.out.with_suffix(".json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    args.out.with_suffix(".md").write_text(render(result), encoding="utf-8")
    print(f"[clock-audit-sensitivity] -> {args.out}.md")


if __name__ == "__main__":
    main()
