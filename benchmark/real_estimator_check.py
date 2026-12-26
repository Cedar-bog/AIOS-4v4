"""E4 第一步：用冻结的真实 API 观测离线评估估计器，不发起任何网络调用。

做法：把 `docs-4v4/results-v2/real/` 下五个条件各 40 条真实观测做留一条件交叉验证，
在其余四个条件上标定"档位截距 + 共享 prompt 斜率"，再在留出条件上比较：

- `sliding_recorded`：当时实际运行的滑动均值估计器给出的预测（来自 requests.csv）；
- `calibrated_prior`：只用离线标定先验，不做在线更新；
- `calibrated_online`：按到达顺序 predict→observe 在线收缩更新。

输出 `docs-4v4/results-v2/real/estimator_check.json`。
"""

import argparse
import csv
import json
import math
from pathlib import Path
from statistics import fmean, pstdev
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Sequence

from aios.scheduler.duration import CalibratedPredictor

from .predictors import fit_calibration
from .workload import _build_messages

DEFAULT_ROOT = Path("docs-4v4/results-v2/real")
CONDITION_DIRS = [
    "steady_mechanism/batched",
    "steady_mechanism/bounded_fifo",
    "overload_policies/bounded_fifo",
    "overload_policies/bounded_hrrn",
    "overload_policies/bounded_aging_shortest",
]


def _load_condition(root: Path, relative: str) -> List[Dict[str, Any]]:
    condition = root / relative
    scenario = {}
    with (condition / "scenario.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                row = json.loads(line)
                scenario[row["request_id"]] = row

    records: List[Dict[str, Any]] = []
    with (condition / "requests.csv").open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            row = scenario.get(record["request_id"])
            if row is None:
                continue
            records.append(
                {
                    "condition": relative,
                    "request_id": record["request_id"],
                    "prompt_tokens": int(row["prompt_tokens"]),
                    "prompt_class": row.get("prompt_class"),
                    "max_tokens": int(row["max_tokens"]),
                    "service_ms": float(record["service_ms"]),
                    "sliding_pred": (
                        float(record["predicted_ms"]) if record.get("predicted_ms") else None
                    ),
                }
            )
    return records


def _syscall(row: Dict[str, Any]) -> Any:
    return SimpleNamespace(
        query=SimpleNamespace(
            messages=_build_messages(int(row["prompt_tokens"]), row.get("prompt_class")),
            max_new_tokens=int(row["max_tokens"]),
        )
    )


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


def _score(predicted: Sequence[float], service: Sequence[float]) -> Dict[str, Any]:
    errors = [p - s for p, s in zip(predicted, service)]
    absolute = sorted(abs(value) for value in errors)
    index = max(0, min(len(absolute) - 1, math.ceil(0.95 * len(absolute)) - 1))
    mean = fmean(service)
    return {
        "n": len(predicted),
        "mae": round(fmean(absolute), 3),
        "bias": round(fmean(errors), 3),
        "abs_p95": round(absolute[index], 3),
        "spearman": _spearman(predicted, service),
        "service_mean": round(mean, 3),
        "mae_over_service_mean": round(fmean(absolute) / mean, 4) if mean else None,
    }


def _service_stats(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    service = [row["service_ms"] for row in rows]
    mean = fmean(service)
    std = pstdev(service)
    tiers: Dict[int, List[float]] = {}
    for row in rows:
        tiers.setdefault(int(row["max_tokens"]), []).append(row["service_ms"])
    return {
        "n": len(service),
        "mean": round(mean, 3),
        "std": round(std, 3),
        "cv": round(std / mean, 4) if mean else None,
        "by_tier": {
            str(tier): {
                "n": len(values),
                "mean": round(fmean(values), 3),
                "std": round(pstdev(values), 3) if len(values) > 1 else 0.0,
                "cv": round(pstdev(values) / fmean(values), 4) if len(values) > 1 else 0.0,
            }
            for tier, values in sorted(tiers.items())
        },
    }


def _by_class(rows: Sequence[Dict[str, Any]], predicted: Sequence[float]) -> Dict[str, Any]:
    grouped: Dict[str, List[Any]] = {}
    for row, value in zip(rows, predicted):
        grouped.setdefault(str(row.get("prompt_class") or "unknown"), []).append(
            (value, row["service_ms"])
        )
    return {
        name: _score([item[0] for item in items], [item[1] for item in items])
        for name, items in sorted(grouped.items())
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--prior-strength", type=float, default=4.0)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    conditions = {name: _load_condition(args.root, name) for name in CONDITION_DIRS}
    payload: Dict[str, Any] = {"prior_strength": args.prior_strength, "conditions": {}}

    tier_by_class: Dict[str, set] = {}
    class_by_tier: Dict[int, set] = {}
    for rows in conditions.values():
        for row in rows:
            tier_by_class.setdefault(str(row.get("prompt_class")), set()).add(int(row["max_tokens"]))
            class_by_tier.setdefault(int(row["max_tokens"]), set()).add(str(row.get("prompt_class")))
    payload["tier_class_mapping"] = {
        "tiers_per_class": {name: sorted(values) for name, values in sorted(tier_by_class.items())},
        "classes_per_tier": {str(tier): sorted(values) for tier, values in sorted(class_by_tier.items())},
        "tier_determines_class": all(len(values) == 1 for values in class_by_tier.values()),
    }

    for held_out in CONDITION_DIRS:
        train = [row for name, rows in conditions.items() if name != held_out for row in rows]
        test = conditions[held_out]
        calibration = fit_calibration(train, service_field="service_ms")

        prior_predictor = CalibratedPredictor(
            intercepts=calibration["intercepts"],
            slope=calibration["slope"],
            default_intercept=calibration["default_intercept"],
            prior_strength=args.prior_strength,
        )
        online_predictor = CalibratedPredictor(
            intercepts=calibration["intercepts"],
            slope=calibration["slope"],
            default_intercept=calibration["default_intercept"],
            prior_strength=args.prior_strength,
        )

        service = [row["service_ms"] for row in test]
        prior_pred = [prior_predictor.predict(_syscall(row)) for row in test]
        online_pred = []
        for row in test:
            syscall = _syscall(row)
            online_pred.append(online_predictor.predict(syscall))
            online_predictor.observe(syscall, row["service_ms"])

        sliding_pairs = [
            (row["sliding_pred"], row["service_ms"])
            for row in test
            if row["sliding_pred"] is not None
        ]
        entry: Dict[str, Any] = {
            "service_stats": _service_stats(test),
            "calibration": {
                "slope": round(calibration["slope"], 6),
                "default_intercept": round(calibration["default_intercept"], 3),
                "intercepts": {str(key): round(value, 3)
                               for key, value in sorted(calibration["intercepts"].items())},
                "train_samples": calibration["samples"],
            },
            "calibrated_prior": _score(prior_pred, service),
            "calibrated_online": _score(online_pred, service),
            "calibrated_online_by_class": _by_class(test, online_pred),
        }
        if sliding_pairs:
            entry["sliding_recorded"] = _score(
                [item[0] for item in sliding_pairs], [item[1] for item in sliding_pairs]
            )
            entry["sliding_recorded_by_class"] = _by_class(
                [row for row in test if row["sliding_pred"] is not None],
                [row["sliding_pred"] for row in test if row["sliding_pred"] is not None],
            )
        payload["conditions"][held_out] = entry

    ratios = []
    for name, entry in payload["conditions"].items():
        sliding = entry.get("sliding_recorded")
        online = entry["calibrated_online"]
        if sliding:
            ratios.append(online["mae"] / sliding["mae"])
            print(
                f"[estimator-check] {name}: sliding MAE={sliding['mae']} "
                f"calibrated(online) MAE={online['mae']} ratio={online['mae'] / sliding['mae']:.3f} "
                f"spearman {sliding['spearman']} -> {online['spearman']}"
            )
        else:
            print(f"[estimator-check] {name}: 无滑动均值预测，calibrated MAE={online['mae']}")
    if ratios:
        payload["mae_ratio_online_over_sliding"] = round(fmean(ratios), 4)
        print(f"[estimator-check] 平均 MAE 比值 = {payload['mae_ratio_online_over_sliding']}")

    mapping = payload["tier_class_mapping"]
    print(f"[estimator-check] max_tokens 档位是否唯一决定类别: {mapping['tier_determines_class']}")
    for name, entry in payload["conditions"].items():
        stats = entry["service_stats"]
        online = entry["calibrated_online"]
        sliding = entry.get("sliding_recorded")
        print(
            f"[estimator-check] {name}: 服务 CV={stats['cv']} "
            f"标定 MAE/服务均值={online['mae_over_service_mean']} "
            f"滑动 MAE/服务均值={sliding['mae_over_service_mean'] if sliding else None}"
        )

    out_path = args.out or (args.root / "estimator_check.json")
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[estimator-check] wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
