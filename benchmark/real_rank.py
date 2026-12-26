"""真实 API 上的估计器秩相关（E2 机制的外推检验）。

E2 在合成负载上发现：决定策略收益的是预测值与实测服务时间的秩相关（Spearman），
而不是 MAE。本模块在真实 API 的逐请求记录上直接计算同一组量，用来检验这条机制
能否外推到真实端点。纯离线、只读已有输出，不发起任何网络调用。

输出：
  docs-4v4/results-v2/real-rank/rank_runs.csv   每个运行一行
  docs-4v4/results-v2/real-rank/rank_report.md  按条件汇总
"""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

DEFAULT_ROOTS = [
    Path("docs-4v4/results-v2/real"),
    Path("docs-4v4/results-v2/real-v3"),
    Path("docs-4v4/results-v2/real-v7"),
]
DEFAULT_OUT = Path("docs-4v4/results-v2/real-rank")


def _ranks(values: Sequence[float]) -> List[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    position = 0
    while position < len(order):
        end = position
        while end + 1 < len(order) and values[order[end + 1]] == values[order[position]]:
            end += 1
        average = (position + end) / 2.0 + 1.0
        for index in range(position, end + 1):
            ranks[order[index]] = average
        position = end + 1
    return ranks


def _spearman(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    if len(xs) < 3:
        return None
    rx, ry = _ranks(xs), _ranks(ys)
    mean_x, mean_y = fmean(rx), fmean(ry)
    numerator = sum((a - mean_x) * (b - mean_y) for a, b in zip(rx, ry))
    denominator = math.sqrt(
        sum((a - mean_x) ** 2 for a in rx) * sum((b - mean_y) ** 2 for b in ry)
    )
    return round(numerator / denominator, 4) if denominator > 0 else None


def _find_key(payload: Any, name: str) -> Optional[Any]:
    if isinstance(payload, dict):
        if name in payload:
            return payload[name]
        for value in payload.values():
            found = _find_key(value, name)
            if found is not None:
                return found
    elif isinstance(payload, list):
        for value in payload:
            found = _find_key(value, name)
            if found is not None:
                return found
    return None


def _run_meta(run_dir: Path) -> Dict[str, str]:
    """从 experiment.json（v2）或 compact.json（v3/v7）里取估计器与策略。"""
    for name in ("experiment.json", "compact.json"):
        path = run_dir / name
        if not path.exists():
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        predictor = _find_key(payload, "predictor_mode")
        policy = _find_key(payload, "selection_policy") or _find_key(payload, "policy")
        if predictor is not None or policy is not None:
            return {
                "predictor_mode": str(predictor) if predictor is not None else "",
                "selection_policy": str(policy) if policy is not None else "",
            }
    return {"predictor_mode": "", "selection_policy": ""}


def _run_stats(requests_csv: Path) -> Optional[Dict[str, Any]]:
    predicted: List[float] = []
    service: List[float] = []
    total = 0
    with requests_csv.open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            total += 1
            if record.get("predicted_ms") in (None, "") or record.get("service_ms") in (None, ""):
                continue
            predicted.append(float(record["predicted_ms"]))
            service.append(float(record["service_ms"]))
    if len(predicted) < 3:
        return None
    errors = [p - s for p, s in zip(predicted, service)]
    absolute = [abs(value) for value in errors]
    service_mean = fmean(service)
    return {
        "n_requests": total,
        "n_predicted": len(predicted),
        "service_mean": round(service_mean, 3),
        "pred_mean": round(fmean(predicted), 3),
        "pred_mae": round(fmean(absolute), 3),
        "pred_mae_over_service": round(fmean(absolute) / service_mean, 4) if service_mean else None,
        "pred_bias": round(fmean(errors), 3),
        "pred_spearman": _spearman(predicted, service),
        "n_distinct_predictions": len(set(predicted)),
        **_run_meta(requests_csv.parent),
    }


def collect(roots: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for root in roots:
        if not root.exists():
            continue
        for requests_csv in sorted(root.rglob("requests.csv")):
            stats = _run_stats(requests_csv)
            if stats is None:
                continue
            label = requests_csv.relative_to(root).as_posix()
            label = label[: -len("/requests.csv")] if label.endswith("/requests.csv") else label
            rows.append({"root": root.as_posix(), "run": label, **stats})
    return rows


def render(rows: List[Dict[str, Any]]) -> str:
    grouped: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for row in rows:
        key = (row["root"], row["predictor_mode"] or "未记录", row["selection_policy"] or "未记录")
        grouped.setdefault(key, []).append(row)

    lines = [
        "# 真实 API 上的估计器秩相关",
        "",
        "纯离线分析，只读已有逐请求记录。每个运行按 `predicted_ms` 与实测 `service_ms`",
        "计算 Spearman 秩相关、MAE 与 MAE/服务均值；估计器与策略取自该运行的",
        "`experiment.json`（v2）或 `compact.json`（v3）。",
        "",
        "| 结果根 | 估计器 | 策略 | 运行数 | 平均请求数 | MAE/服务 | 秩相关 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for (root, predictor, policy), items in sorted(grouped.items()):
        spearman = [item["pred_spearman"] for item in items if item["pred_spearman"] is not None]
        mae_ratio = [
            item["pred_mae_over_service"]
            for item in items
            if item["pred_mae_over_service"] is not None
        ]
        lines.append(
            f"| {root} | {predictor} | {policy} | {len(items)} | "
            f"{round(fmean(item['n_requests'] for item in items), 1)} | "
            f"{round(fmean(mae_ratio), 4) if mae_ratio else '—'} | "
            f"{round(fmean(spearman), 4) if spearman else '—'} |"
        )
    lines += ["", "## 逐运行明细", "",
              "| 结果根 | 运行 | 估计器 | 策略 | n | 预测数 | 服务均值 ms | MAE ms | MAE/服务 | 秩相关 |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        lines.append(
            f"| {row['root']} | {row['run']} | {row['predictor_mode'] or '未记录'} | "
            f"{row['selection_policy'] or '未记录'} | {row['n_requests']} | {row['n_predicted']} | "
            f"{row['service_mean']} | {row['pred_mae']} | {row['pred_mae_over_service']} | "
            f"{row['pred_spearman']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roots", nargs="*", type=Path, default=DEFAULT_ROOTS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    rows = collect(args.roots)
    args.out.mkdir(parents=True, exist_ok=True)
    if rows:
        fieldnames = list(rows[0].keys())
        with (args.out / "rank_runs.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    (args.out / "rank_report.md").write_text(render(rows), encoding="utf-8")
    (args.out / "rank_report.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[real-rank] {len(rows)} runs -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
