"""真实 API v3 结果汇总：按条件聚合、配对差、胜出判定与敏感性口径。

读取 `docs-4v4/results-v2/real-v3/seed*/<label>/compact.json` 与同目录 `requests.csv`，
输出 `real_v3_table.json` 与 `real_v3_report.md`。

胜出判定沿用 v2（`benchmark/aggregate_v2.py` 的四个阈值），在多种子均值上计算比值；
种子数只有 2 时 t 分布 95% 区间几乎没有信息量，因此同时给出逐种子差值并如实标注。
"仅成功请求"口径只用于存在失败请求时的敏感性分析，全成功时与原始口径相同。
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean, stdev
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .aggregate_v2 import (
    T_CRITICAL,
    WIN_JAIN_DROP_TOLERANCE,
    WIN_LONG_P99_TOLERANCE,
    WIN_MEAN_IMPROVEMENT,
    WIN_P95_TOLERANCE,
)

DEFAULT_ROOT = Path("docs-4v4/results-v2/real-v3")
REFERENCE = "fifo"
CLASSES = ("short", "medium", "long")


def _mean(values: Sequence[Optional[float]]) -> Optional[float]:
    clean = [float(value) for value in values if value is not None]
    return fmean(clean) if clean else None


def _round(value: Optional[float], digits: int = 2) -> Optional[float]:
    return None if value is None else round(float(value), digits)


def _load_runs(root: Path) -> Dict[Tuple[int, str], Dict[str, Any]]:
    runs: Dict[Tuple[int, str], Dict[str, Any]] = {}
    for compact_path in sorted(root.glob("seed*/**/compact.json")):
        compact = json.loads(compact_path.read_text(encoding="utf-8"))
        seed = int(compact["seed"])
        runs[(seed, compact["label"])] = {
            "compact": compact,
            "dir": compact_path.parent,
        }
    return runs


def _success_only(requests_csv: Path) -> Dict[str, Any]:
    """只统计成功请求的响应/排队均值，以及各类别的平均输出 token 数。"""
    rows: List[Dict[str, str]] = []
    with requests_csv.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    ok = [row for row in rows if str(row.get("success", "")).lower() == "true"]
    payload: Dict[str, Any] = {
        "rows": len(rows),
        "success_rows": len(ok),
        "failed_rows": len(rows) - len(ok),
        "status_codes": {},
        "backend_errors": {},
    }
    for row in rows:
        code = row.get("status_code") or "none"
        payload["status_codes"][code] = payload["status_codes"].get(code, 0) + 1
        error = (row.get("backend_error") or "").strip()
        if error:
            key = error[:60]
            payload["backend_errors"][key] = payload["backend_errors"].get(key, 0) + 1
    if ok:
        payload["response_mean_ms"] = _round(fmean(float(row["response_ms"]) for row in ok))
        payload["queue_mean_ms"] = _round(fmean(float(row["queue_wait_ms"]) for row in ok))
        payload["service_mean_ms"] = _round(fmean(float(row["service_ms"]) for row in ok))
    by_class: Dict[str, Any] = {}
    for name in CLASSES:
        items = [row for row in ok if row.get("prompt_class") == name]
        if not items:
            continue
        by_class[name] = {
            "count": len(items),
            "response_mean_ms": _round(fmean(float(row["response_ms"]) for row in items)),
            "queue_mean_ms": _round(fmean(float(row["queue_wait_ms"]) for row in items)),
            "completion_tokens_mean": _round(
                fmean(float(row["completion_tokens"]) for row in items
                      if row.get("completion_tokens") not in (None, ""))
            ),
        }
    payload["by_class"] = by_class
    return payload


def _condition_metrics(entry: Dict[str, Any]) -> Dict[str, Any]:
    compact = entry["compact"]
    overview = compact["overview"]
    response = compact["response_ms"]
    queue = compact["queue_wait_ms"]
    measured = compact.get("pred_abs_error_measured_ms") or {}
    verification = compact.get("verification") or {}
    payload = {
        "response_mean_ms": response["mean"],
        "response_p50_ms": response.get("p50"),
        "response_p95_ms": response["p95"],
        "response_p99_ms": response.get("p99"),
        "queue_mean_ms": queue["mean"],
        "queue_p95_ms": queue["p95"],
        "goodput_rps": overview["goodput_rps"],
        "total_completion_ms": overview["total_completion_ms"],
        "peak_concurrency": overview["peak_concurrency"],
        "jain_slowdown": overview["jain_slowdown"],
        "jain_response": overview["jain_response"],
        "long_p99_queue_wait_ms": overview["long_p99_queue_wait_ms"],
        "long_max_queue_wait_ms": overview.get("long_max_queue_wait_ms"),
        "success_rate": overview["success_rate"],
        "rate_429": overview["rate_429"],
        "requests": overview["requests"],
        "delivered": overview["delivered"],
        "pred_mae_ms": measured.get("mae"),
        "pred_bias_ms": measured.get("bias"),
        "pred_abs_p95_ms": measured.get("abs_p95"),
        "clean": verification.get("clean"),
        "backend_calls": verification.get("backend_calls"),
        "backend_errors": verification.get("backend_errors"),
        "status_codes": verification.get("status_codes"),
    }
    for name in CLASSES:
        group = (compact.get("class_metrics") or {}).get(name)
        if not group:
            continue
        payload[f"{name}_count"] = group["count"]
        payload[f"{name}_response_mean_ms"] = group["response_mean"]
        payload[f"{name}_response_p95_ms"] = group["response_p95"]
        payload[f"{name}_queue_mean_ms"] = group["queue_mean"]
        payload[f"{name}_queue_p95_ms"] = group["queue_p95"]
        payload[f"{name}_service_mean_ms"] = group["service_mean"]
    return payload


def _verdict(row: Dict[str, Any], ref: Dict[str, Any]) -> Dict[str, Any]:
    def ratio(key: str) -> Optional[float]:
        value = row.get(key)
        base = ref.get(key)
        if value is None or base in (None, 0):
            return None
        return value / base

    mean_ratio = ratio("response_mean_ms")
    p95_ratio = ratio("response_p95_ms")
    long_ratio = ratio("long_p99_queue_wait_ms")
    tput_ratio = ratio("goodput_rps")
    mean_gain = mean_ratio is not None and mean_ratio <= 1.0 - WIN_MEAN_IMPROVEMENT
    p95_ok = p95_ratio is not None and p95_ratio <= WIN_P95_TOLERANCE
    long_ok = long_ratio is not None and long_ratio <= WIN_LONG_P99_TOLERANCE
    jain_row = row.get("jain_slowdown")
    jain_ref = ref.get("jain_slowdown")
    jain_ok = (
        jain_row is not None and jain_ref is not None
        and jain_row >= jain_ref - WIN_JAIN_DROP_TOLERANCE
    )
    if mean_gain and p95_ok and long_ok and jain_ok:
        verdict = "strict_win_over_fifo"
    elif mean_gain:
        verdict = "mean_oriented_conditional_win"
    elif (
        mean_ratio is not None and mean_ratio <= 1.02
        and p95_ok and long_ok and jain_ok
        and (
            (p95_ratio is not None and p95_ratio < 0.98)
            or (jain_row is not None and jain_ref is not None and jain_row > jain_ref + 0.02)
        )
    ):
        verdict = "tail_or_fairness_conditional_win"
    else:
        verdict = "no_clean_win"
    return {
        "mean_response_ratio": _round(mean_ratio, 4),
        "p95_response_ratio": _round(p95_ratio, 4),
        "long_p99_wait_ratio": _round(long_ratio, 4),
        "throughput_ratio": _round(tput_ratio, 4),
        "jain_slowdown": _round(jain_row, 4),
        "jain_slowdown_ref": _round(jain_ref, 4),
        "verdict": verdict,
    }


PAIRED_METRICS = [
    "response_mean_ms", "response_p95_ms", "queue_mean_ms", "long_p99_queue_wait_ms",
    "jain_slowdown", "goodput_rps",
    "short_response_mean_ms", "medium_response_mean_ms", "long_response_mean_ms",
    "short_queue_mean_ms", "medium_queue_mean_ms", "long_queue_mean_ms",
]


def _paired(
    by_condition: Dict[str, Dict[int, Dict[str, Any]]],
) -> List[Dict[str, Any]]:
    reference = by_condition.get(REFERENCE, {})
    rows: List[Dict[str, Any]] = []
    for label, per_seed in sorted(by_condition.items()):
        if label == REFERENCE:
            continue
        for metric in PAIRED_METRICS:
            diffs: List[float] = []
            bases: List[float] = []
            detail: List[str] = []
            for seed in sorted(set(per_seed) & set(reference)):
                value = per_seed[seed].get(metric)
                base = reference[seed].get(metric)
                if value is None or base is None:
                    continue
                diffs.append(value - base)
                bases.append(base)
                detail.append(f"seed{seed}:{value - base:+.1f}")
            if not diffs:
                continue
            mean = fmean(diffs)
            n = len(diffs)
            if n > 1:
                half = T_CRITICAL.get(n - 1, 1.96) * stdev(diffs) / (n ** 0.5)
                low, high = mean - half, mean + half
            else:
                low = high = mean
            base_mean = fmean(bases)
            rows.append({
                "condition": label,
                "metric": metric,
                "n_pairs": n,
                "mean_delta": _round(mean, 2),
                "ci95_low": _round(low, 2),
                "ci95_high": _round(high, 2),
                "reference_mean": _round(base_mean, 2),
                "rel_delta_pct": _round(mean / base_mean * 100.0, 2) if base_mean else None,
                "per_seed": "; ".join(detail),
            })
    return rows


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args(argv)

    runs = _load_runs(args.root)
    if not runs:
        print(f"[real-v3-report] {args.root} 下没有 compact.json")
        return 2

    by_condition: Dict[str, Dict[int, Dict[str, Any]]] = {}
    for (seed, label), entry in runs.items():
        metrics = _condition_metrics(entry)
        metrics["success_only"] = _success_only(entry["dir"] / "requests.csv")
        by_condition.setdefault(label, {})[seed] = metrics

    aggregated: Dict[str, Dict[str, Any]] = {}
    for label, per_seed in sorted(by_condition.items()):
        first = per_seed[sorted(per_seed)[0]]
        keys = [
            key for key, value in first.items()
            if not isinstance(value, (dict, list, bool))
        ]
        out: Dict[str, Any] = {
            "seeds": sorted(per_seed),
            "all_clean": all(bool(per_seed[seed].get("clean")) for seed in per_seed),
        }
        for key in keys:
            out[key] = _mean([per_seed[seed].get(key) for seed in sorted(per_seed)])
        aggregated[label] = out

    reference = aggregated.get(REFERENCE)
    verdicts: Dict[str, Dict[str, Any]] = {}
    if reference:
        for label, row in aggregated.items():
            if label == REFERENCE:
                continue
            verdicts[label] = _verdict(row, reference)

    paired = _paired(by_condition)

    table = {
        "root": str(args.root),
        "reference": REFERENCE,
        "criteria": {
            "mean_ratio_max": round(1.0 - WIN_MEAN_IMPROVEMENT, 2),
            "p95_ratio_max": WIN_P95_TOLERANCE,
            "long_p99_ratio_max": WIN_LONG_P99_TOLERANCE,
            "jain_drop_max": WIN_JAIN_DROP_TOLERANCE,
        },
        "aggregated": aggregated,
        "verdicts": verdicts,
        "paired": paired,
        "per_seed": {
            f"{label}/seed{seed}": metrics
            for label, per_seed in by_condition.items()
            for seed, metrics in sorted(per_seed.items())
        },
    }
    (args.root / "real_v3_table.json").write_text(
        json.dumps(table, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# 真实 API v3 策略对比（估计器修复后）")
    lines.append("")
    lines.append(f"- 结果目录：`{args.root}`")
    lines.append(f"- 参考条件：`{REFERENCE}`；种子：{sorted({seed for seed, _ in runs})}")
    lines.append(
        f"- 判定阈值：均值 ≤ {1.0 - WIN_MEAN_IMPROVEMENT:.2f}×、"
        f"P95 ≤ {WIN_P95_TOLERANCE:.2f}×、长请求 P99 排队 ≤ {WIN_LONG_P99_TOLERANCE:.2f}×、"
        f"Jain ≥ 参考 − {WIN_JAIN_DROP_TOLERANCE:.2f}"
    )
    lines.append("")
    lines.append("## 总体指标（多种子均值）")
    lines.append("")
    lines.append(
        "| 条件 | 响应均值 ms | 响应 P95 ms | 排队均值 ms | 长请求 P99 排队 ms | "
        "Jain(slowdown) | goodput rps | 预测 MAE ms | 成功率 | 429 |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for label, row in aggregated.items():
        lines.append(
            f"| {label} | {row.get('response_mean_ms')} | {row.get('response_p95_ms')} | "
            f"{row.get('queue_mean_ms')} | {row.get('long_p99_queue_wait_ms')} | "
            f"{row.get('jain_slowdown')} | {row.get('goodput_rps')} | "
            f"{row.get('pred_mae_ms')} | {row.get('success_rate')} | {row.get('rate_429')} |"
        )
    lines.append("")
    lines.append("## 分类别响应均值 / 排队均值（多种子均值）")
    lines.append("")
    lines.append("| 条件 | short 响应 | short 排队 | medium 响应 | medium 排队 | long 响应 | long 排队 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for label, row in aggregated.items():
        lines.append(
            f"| {label} | {row.get('short_response_mean_ms')} | {row.get('short_queue_mean_ms')} | "
            f"{row.get('medium_response_mean_ms')} | {row.get('medium_queue_mean_ms')} | "
            f"{row.get('long_response_mean_ms')} | {row.get('long_queue_mean_ms')} |"
        )
    lines.append("")
    lines.append("## 胜出判定（相对 fifo，按多种子均值比值）")
    lines.append("")
    lines.append("| 条件 | 均值比 | P95 比 | 长 P99 比 | 吞吐比 | Jain | 结论 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for label, verdict in verdicts.items():
        lines.append(
            f"| {label} | {verdict['mean_response_ratio']} | {verdict['p95_response_ratio']} | "
            f"{verdict['long_p99_wait_ratio']} | {verdict['throughput_ratio']} | "
            f"{verdict['jain_slowdown']} | {verdict['verdict']} |"
        )
    lines.append("")
    lines.append("## 逐种子配对差（相对同种子 fifo）")
    lines.append("")
    lines.append("| 条件 | 指标 | n | 平均差 | 95% CI | 参考均值 | 相对 % | 逐种子 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in paired:
        lines.append(
            f"| {row['condition']} | {row['metric']} | {row['n_pairs']} | {row['mean_delta']} | "
            f"[{row['ci95_low']}, {row['ci95_high']}] | {row['reference_mean']} | "
            f"{row['rel_delta_pct']} | {row['per_seed']} |"
        )
    lines.append("")
    lines.append("## 运行核验")
    lines.append("")
    lines.append("| 运行 | 请求/送达 | 状态码 | 后端调用 | 后端错误 | clean | 仅成功口径响应均值 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for (seed, label), entry in sorted(runs.items(), key=lambda item: (item[0][1], item[0][0])):
        verification = entry["compact"].get("verification") or {}
        success_only = by_condition[label][seed]["success_only"]
        lines.append(
            f"| {label}/seed{seed} | {verification.get('requests')}/{verification.get('delivered')} | "
            f"{json.dumps(verification.get('status_codes'), ensure_ascii=False)} | "
            f"{verification.get('backend_calls')} | {len(verification.get('backend_errors') or [])} | "
            f"{verification.get('clean')} | {success_only.get('response_mean_ms')} |"
        )
    lines.append("")
    (args.root / "real_v3_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[real-v3-report] 写入 {args.root / 'real_v3_report.md'}")
    for label, verdict in verdicts.items():
        print(f"[real-v3-report] {label}: {verdict}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
