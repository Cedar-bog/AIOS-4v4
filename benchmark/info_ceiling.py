"""E1：预测误差的信息上限（离线分析，探索性）。

合成 v2 负载的服务时间由生成器解析给出：

    service_ms = (base + prefill * prompt_tokens + decode * output_tokens)
                 * exp(jitter_sigma * N(0, 1))

其中 `output_tokens` 在准入时不可观测，`max_tokens` 只给出上界。因此可以解析地算出
"只用 prompt 长度与 max_tokens 时能达到的最好预测"——条件均值 `E[service | prompt,
max_tokens]`（MSE 最优）与条件中位数（MAE 最优）。把这个上限的 MAE 与实际估计器
（常数、滑动均值、标定线性模型）的 MAE 放在一起，就能把预测误差拆成两部分：

1. 估计器结构造成的误差（可学习部分）；
2. 准入时不可观测的输出长度随机性 + 服务抖动造成的误差（不可约部分）。

全部计算是确定性的：条件分布用标准正态上的细网格求积得到，不做蒙特卡洛抽样，
因此本模块可以与计时敏感实验并行运行。

输出（默认 `docs-4v4/results-v2/info-ceiling/`）：
  ceiling_runs.csv     每个（配置 × 种子 × 估计器）的 MAE/偏差/Spearman
  ceiling_summary.csv  每个（配置 × 估计器）的种子均值
  ceiling_summary.json 汇总 + H1.1 / H1.2 判定
  ceiling_report.md    可读摘要
"""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import fmean, pstdev
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .predictors import fit_calibration, make_predictor
from .scenario import generate, load_config
from .workload import _build_messages

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/info-ceiling")
DEFAULT_CONFIGS = [
    "v2_continuous_steady",
    "v2_continuous_overload",
    "v2_continuous_short_heavy",
    "v2_continuous_long_heavy",
    "v2_continuous_multi_step",
]
DEFAULT_SEEDS = 5
CALIBRATION_SEED_OFFSET = 1000
COLD_START_MS = 500.0
PREDICTOR_WINDOW = 32
MODEL_NAME = "info-ceiling"

# 求积网格：标准正态 z ∈ [-Z_MAX, Z_MAX]，步长 Z_STEP。
Z_MAX = 8.0
Z_STEP = 0.0005

# 预注册口径的三个估计器 + 附加参考列（不参与 H1.x 判定）。
ESTIMATORS = [
    "constant_full",     # 预注册：全体均值（事后常数）
    "sliding",           # 预注册：生产滑动均值，按到达顺序 predict→observe
    "ceiling_mean",      # 预注册：E[service | prompt_tokens, max_tokens]
    "ceiling_median",    # 附加：条件中位数（MAE 最优）
    "global_mean",       # 附加：在线零信息基线
    "calibrated",        # 附加：held-out 标定的线性模型 + 在线收缩
]

# 标准正态 CDF 查表，避免在求中位数时反复调用 erf。表覆盖 x ∈ [-_CDF_MAX, _CDF_MAX]。
_CDF_STEP = 0.005
_CDF_MAX = 8.0
_CDF_SPAN = int(round(2.0 * _CDF_MAX / _CDF_STEP))
_CDF_TABLE = [
    0.5 * (1.0 + math.erf((-_CDF_MAX + index * _CDF_STEP) / math.sqrt(2.0)))
    for index in range(_CDF_SPAN + 2)
]


def _normal_cdf(x: float) -> float:
    if x <= -_CDF_MAX:
        return 0.0
    if x >= _CDF_MAX:
        return 1.0
    position = (x + _CDF_MAX) / _CDF_STEP
    index = int(position)
    fraction = position - index
    return _CDF_TABLE[index] * (1.0 - fraction) + _CDF_TABLE[index + 1] * fraction


def _output_distribution(config: Dict[str, Any], cap: int) -> List[Tuple[int, float]]:
    """输出长度的离散分布，按生成器的抽样规则做确定性求积。

    `clamp` 模式：截断到 [floor, cap]；`resample` 模式：条件于落在 [floor, cap] 内。
    两种模式都套用与 `_sample_output_tokens` 完全相同的 `int(round(x))` 变换。
    """
    output = config["output"]
    median = max(1.0, float(output.get("median_tokens", 60)))
    sigma = float(output.get("sigma", 0.8))
    floor = int(output.get("min_tokens", 1))
    cap = max(floor, int(cap))
    resample = str(output.get("cap_mode", "clamp")).lower() == "resample"

    weights: Dict[int, float] = {}
    total = 0.0
    steps = int(round(2.0 * Z_MAX / Z_STEP))
    for index in range(steps + 1):
        z = -Z_MAX + index * Z_STEP
        x = median * math.exp(sigma * z)
        weight = math.exp(-0.5 * z * z)
        if resample and not (floor <= x <= cap):
            continue
        value = min(cap, max(floor, int(round(x))))
        weights[value] = weights.get(value, 0.0) + weight
        total += weight
    if total <= 0:
        return [(cap, 1.0)]
    return sorted((value, weight / total) for value, weight in weights.items())


class Ceiling:
    """按配置缓存条件分布，并给出条件均值/条件中位数预测。"""

    def __init__(self, config: Dict[str, Any]) -> None:
        self.config = config
        model = config["model"]
        self.base = float(model.get("base_ms", 20.0))
        self.prefill = float(model.get("prefill_ms_per_token", 0.02))
        self.decode = float(model.get("decode_ms_per_token", 5.0))
        self.jitter = float(model.get("jitter_sigma", 0.0))
        faults = config.get("faults") or {}
        self.slow_rate = float(faults.get("slow_rate", 0.0))
        self.slow_extra = float(faults.get("slow_extra_ms", 3000.0))
        self._distributions: Dict[int, List[Tuple[int, float]]] = {}
        self._medians: Dict[Tuple[int, int], float] = {}

    def distribution(self, cap: int) -> List[Tuple[int, float]]:
        cap = int(cap)
        if cap not in self._distributions:
            self._distributions[cap] = _output_distribution(self.config, cap)
        return self._distributions[cap]

    def _expected_output(self, cap: int) -> float:
        return sum(value * prob for value, prob in self.distribution(cap))

    def mean(self, prompt_tokens: int, cap: int) -> float:
        """E[service | prompt_tokens, max_tokens]。"""
        fixed = self.base + self.prefill * float(prompt_tokens)
        value = (fixed + self.decode * self._expected_output(cap)) * math.exp(
            0.5 * self.jitter * self.jitter
        )
        return max(1.0, value + self.slow_rate * self.slow_extra)

    def _cdf(self, service_ms: float, fixed: float, cap: int, extra: float = 0.0) -> float:
        if service_ms <= 0:
            return 0.0
        jitter = self.jitter
        total = 0.0
        for value, prob in self.distribution(cap):
            scale = fixed + self.decode * value + extra
            if scale <= 0:
                continue
            if jitter > 0:
                total += prob * _normal_cdf(math.log(service_ms / scale) / jitter)
            elif service_ms >= scale:
                total += prob
        return total

    def median(self, prompt_tokens: int, cap: int) -> float:
        """条件中位数：MAE 口径下的信息上限。"""
        key = (int(prompt_tokens), int(cap))
        if key in self._medians:
            return self._medians[key]
        fixed = self.base + self.prefill * float(prompt_tokens)
        slow = self.slow_rate

        def mixture(service_ms: float) -> float:
            value = self._cdf(service_ms, fixed, cap)
            if slow > 0:
                value = (1.0 - slow) * value + slow * self._cdf(
                    service_ms, fixed, cap, self.slow_extra
                )
            return value

        low, high = 1.0, max(2.0, self.mean(prompt_tokens, cap) * 4.0)
        while mixture(high) < 0.5:
            high *= 2.0
        for _ in range(48):
            middle = 0.5 * (low + high)
            if mixture(middle) < 0.5:
                low = middle
            else:
                high = middle
        value = 0.5 * (low + high)
        self._medians[key] = value
        return value


def _effective_arrivals(rows: Sequence[Dict[str, Any]]) -> List[float]:
    """按文件顺序推出每条请求的到达时刻；多步请求的后续步骤用 step_gap_ms 递推。"""
    arrivals: List[float] = []
    last_by_task: Dict[str, float] = {}
    for row in rows:
        offset = row.get("arrival_offset_ms")
        if offset is not None:
            arrival = float(offset)
        else:
            gap = float(row.get("step_gap_ms") or 0.0)
            arrival = last_by_task.get(str(row.get("task_id")), 0.0) + gap
        last_by_task[str(row.get("task_id"))] = arrival
        arrivals.append(arrival)
    return arrivals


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
    denominator = (
        sum((a - mean_x) ** 2 for a in rx) * sum((b - mean_y) ** 2 for b in ry)
    ) ** 0.5
    return round(numerator / denominator, 4) if denominator > 0 else None


def _online_predictions(
    rows: Sequence[Dict[str, Any]],
    order: Sequence[int],
    mode: str,
    calibration: Optional[Dict[str, Any]],
) -> List[float]:
    predictor = make_predictor(
        mode,
        model_name=MODEL_NAME,
        cold_start_ms=COLD_START_MS,
        window=PREDICTOR_WINDOW,
        params={"calibration": calibration} if calibration else None,
    )
    predictions: List[float] = [0.0] * len(rows)
    for index in order:
        syscall = _syscall(rows[index])
        predictions[index] = predictor.predict(syscall)
        predictor.observe(syscall, float(rows[index]["service_ms"]))
    return predictions


def _score(predictions: Sequence[float], service: Sequence[float]) -> Dict[str, Any]:
    errors = [p - s for p, s in zip(predictions, service)]
    return {
        "mae": round(fmean(abs(value) for value in errors), 3),
        "bias": round(fmean(errors), 3),
        "spearman": _spearman(list(predictions), list(service)),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configs", nargs="*", default=DEFAULT_CONFIGS)
    parser.add_argument("--seeds", type=int, default=DEFAULT_SEEDS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    args.out.mkdir(parents=True, exist_ok=True)
    run_rows: List[Dict[str, Any]] = []
    service_digests: Dict[str, List[str]] = {}

    for name in args.configs:
        base_config = load_config(str(CONFIG_DIR / f"{name}.yaml"))
        ceiling = Ceiling(base_config)
        for seed in range(args.seeds):
            config = dict(base_config)
            config["seed"] = seed
            rows = generate(config)
            service = [float(row["service_ms"]) for row in rows]
            service_mean = fmean(service)
            service_std = pstdev(service)
            digest = hashlib.sha256(
                json.dumps(
                    [
                        (int(row["prompt_tokens"]), int(row["max_tokens"]), row["service_ms"])
                        for row in rows
                    ],
                    ensure_ascii=False,
                ).encode("utf-8")
            ).hexdigest()[:16]
            service_digests.setdefault(digest, []).append(f"{name}/seed{seed}")

            calibration_config = dict(base_config)
            calibration_config["seed"] = seed + CALIBRATION_SEED_OFFSET
            calibration = fit_calibration(generate(calibration_config))

            arrivals = _effective_arrivals(rows)
            order = sorted(range(len(rows)), key=lambda index: (arrivals[index], index))

            predictions: Dict[str, List[float]] = {
                "constant_full": [service_mean] * len(rows),
                "ceiling_mean": [
                    ceiling.mean(int(row["prompt_tokens"]), int(row["max_tokens"]))
                    for row in rows
                ],
                "ceiling_median": [
                    ceiling.median(int(row["prompt_tokens"]), int(row["max_tokens"]))
                    for row in rows
                ],
                "sliding": _online_predictions(rows, order, "sliding", None),
                "global_mean": _online_predictions(rows, order, "global_mean", None),
                "calibrated": _online_predictions(rows, order, "calibrated", calibration),
            }

            scores: Dict[str, Dict[str, Any]] = {
                estimator: _score(predictions[estimator], service)
                for estimator in ESTIMATORS
            }
            for estimator in ESTIMATORS:
                score = scores[estimator]
                run_rows.append({
                    "config": name,
                    "seed": seed,
                    "estimator": estimator,
                    "requests": len(rows),
                    "service_mean": round(service_mean, 3),
                    "service_std": round(service_std, 3),
                    "service_cv": round(service_std / service_mean, 4) if service_mean else None,
                    "mae": score["mae"],
                    "bias": score["bias"],
                    "spearman": score["spearman"],
                    "mae_over_service_mean": round(score["mae"] / service_mean, 4)
                    if service_mean
                    else None,
                })
            print(
                f"[info-ceiling] {name} seed{seed} "
                + " ".join(f"{estimator}={scores[estimator]['mae']}" for estimator in ESTIMATORS),
                flush=True,
            )

    with (args.out / "ceiling_runs.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(run_rows[0]))
        writer.writeheader()
        writer.writerows(run_rows)

    grouped: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for row in run_rows:
        grouped.setdefault((row["config"], row["estimator"]), []).append(row)

    summary_rows: List[Dict[str, Any]] = []
    for (config_name, estimator), items in sorted(grouped.items()):
        spearman_values = [item["spearman"] for item in items if item["spearman"] is not None]
        summary_rows.append({
            "config": config_name,
            "estimator": estimator,
            "n_seeds": len(items),
            "mae_mean": round(fmean(item["mae"] for item in items), 3),
            "mae_min": round(min(item["mae"] for item in items), 3),
            "mae_max": round(max(item["mae"] for item in items), 3),
            "bias_mean": round(fmean(item["bias"] for item in items), 3),
            "spearman_mean": round(fmean(spearman_values), 4) if spearman_values else None,
            "service_mean": round(fmean(item["service_mean"] for item in items), 3),
            "service_cv": round(fmean(item["service_cv"] for item in items), 4),
            "mae_over_service_mean": round(
                fmean(item["mae_over_service_mean"] for item in items), 4
            ),
        })

    with (args.out / "ceiling_summary.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(summary_rows[0]))
        writer.writeheader()
        writer.writerows(summary_rows)

    lookup = {(row["config"], row["estimator"]): row for row in summary_rows}
    hypotheses: Dict[str, Any] = {}
    detail: List[Dict[str, Any]] = []
    for config_name in args.configs:
        constant = lookup.get((config_name, "constant_full"))
        sliding = lookup.get((config_name, "sliding"))
        ceiling_mean = lookup.get((config_name, "ceiling_mean"))
        if not (constant and sliding and ceiling_mean):
            continue
        hypotheses[f"H1.1_sliding_vs_constant_le_10pct::{config_name}"] = (
            abs(sliding["mae_mean"] - constant["mae_mean"]) / constant["mae_mean"] <= 0.10
        )
        hypotheses[f"H1.2_ceiling_not_more_than_20pct_better::{config_name}"] = (
            ceiling_mean["mae_mean"] >= 0.80 * sliding["mae_mean"]
        )
        hypotheses[f"H1.2_ceiling_at_least_0.4x_service_mean::{config_name}"] = (
            ceiling_mean["mae_mean"] >= 0.40 * ceiling_mean["service_mean"]
        )
        detail.append({
            "config": config_name,
            "service_mean": ceiling_mean["service_mean"],
            "service_cv": ceiling_mean["service_cv"],
            "mae_constant": constant["mae_mean"],
            "mae_sliding": sliding["mae_mean"],
            "mae_calibrated": lookup[(config_name, "calibrated")]["mae_mean"],
            "mae_ceiling_mean": ceiling_mean["mae_mean"],
            "mae_ceiling_median": lookup[(config_name, "ceiling_median")]["mae_mean"],
            "spearman_sliding": sliding["spearman_mean"],
            "spearman_calibrated": lookup[(config_name, "calibrated")]["spearman_mean"],
            "spearman_ceiling": ceiling_mean["spearman_mean"],
            "sliding_vs_constant_pct": round(
                (sliding["mae_mean"] - constant["mae_mean"]) / constant["mae_mean"] * 100.0, 3
            ),
            "calibrated_vs_sliding_pct": round(
                (lookup[(config_name, "calibrated")]["mae_mean"] - sliding["mae_mean"])
                / sliding["mae_mean"]
                * 100.0,
                3,
            ),
            "calibrated_over_ceiling": round(
                lookup[(config_name, "calibrated")]["mae_mean"] / ceiling_mean["mae_mean"], 4
            ),
            "ceiling_vs_sliding_pct": round(
                (ceiling_mean["mae_mean"] - sliding["mae_mean"]) / sliding["mae_mean"] * 100.0, 3
            ),
            "ceiling_over_service_mean": round(
                ceiling_mean["mae_mean"] / ceiling_mean["service_mean"], 4
            ),
            "irreducible_share_of_sliding": round(
                ceiling_mean["mae_mean"] / sliding["mae_mean"], 4
            ),
            "irreducible_share_of_sliding_median": round(
                lookup[(config_name, "ceiling_median")]["mae_mean"] / sliding["mae_mean"], 4
            ),
        })

    shared_service_vectors = [
        sorted(members) for members in service_digests.values() if len(members) > 1
    ]

    summary = {
        "configs": args.configs,
        "seeds": args.seeds,
        "quadrature": {"z_max": Z_MAX, "z_step": Z_STEP},
        "estimators": ESTIMATORS,
        "hypotheses": hypotheses,
        "detail": detail,
        "shared_service_vectors": shared_service_vectors,
        "summary_rows": summary_rows,
    }
    (args.out / "ceiling_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines: List[str] = []
    lines.append("# E1 预测误差的信息上限（离线、确定性求积）")
    lines.append("")
    lines.append(f"- 配置：{args.configs}；每个配置 {args.seeds} 个种子")
    lines.append(
        f"- 条件分布用标准正态细网格求积（z ∈ [-{Z_MAX}, {Z_MAX}]，步长 {Z_STEP}），无蒙特卡洛抽样"
    )
    lines.append("- `ceiling_mean` = E[service | prompt_tokens, max_tokens]（MSE 最优，预注册口径）")
    lines.append("- `ceiling_median` = 条件中位数（MAE 最优，附加敏感性口径）")
    lines.append("")
    if shared_service_vectors:
        lines.append("## 共享同一份服务向量的（配置, 种子）组")
        lines.append("")
        lines.append(
            "下列组合的 `(prompt_tokens, max_tokens, service_ms)` 序列逐位相同，"
            "说明这些配置之间只有到达率不同，负载组成与服务时间完全一致；"
            "把它们当作\"不同负载\"比较时只能得到负载强度效应。"
        )
        lines.append("")
        for members in shared_service_vectors:
            lines.append(f"- {' == '.join(members)}")
        lines.append("")
    lines.append("## 各估计器 MAE（种子均值，毫秒）")
    lines.append("")
    lines.append("| 配置 | 估计器 | MAE 均值 | MAE 范围 | 偏差 | Spearman | MAE/服务均值 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in summary_rows:
        lines.append(
            f"| {row['config']} | {row['estimator']} | {row['mae_mean']} | "
            f"{row['mae_min']} ~ {row['mae_max']} | {row['bias_mean']} | "
            f"{row['spearman_mean']} | {row['mae_over_service_mean']} |"
        )
    lines.append("")
    lines.append("## 误差分解（MAE，毫秒）")
    lines.append("")
    lines.append(
        "| 配置 | 服务均值 | 常数 | 滑动 | 标定 | 上限(均值) | 上限(中位数) | "
        "滑动 vs 常数 | 上限 vs 滑动 | 不可约占比(均值口径) | 不可约占比(中位数口径) |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in detail:
        lines.append(
            f"| {row['config']} | {row['service_mean']} | {row['mae_constant']} | "
            f"{row['mae_sliding']} | {row['mae_calibrated']} | {row['mae_ceiling_mean']} | "
            f"{row['mae_ceiling_median']} | {row['sliding_vs_constant_pct']}% | "
            f"{row['ceiling_vs_sliding_pct']}% | {row['irreducible_share_of_sliding']} | "
            f"{row['irreducible_share_of_sliding_median']} |"
        )
    lines.append("")
    lines.append("## 排序信息上限（Spearman，种子均值）")
    lines.append("")
    lines.append("| 配置 | 滑动 | 标定 | 上限(均值) |")
    lines.append("| --- | --- | --- | --- |")
    for row in detail:
        lines.append(
            f"| {row['config']} | {row['spearman_sliding']} | {row['spearman_calibrated']} | "
            f"{row['spearman_ceiling']} |"
        )
    lines.append("")
    lines.append("## 负载异质性与标定估计器的可达性")
    lines.append("")
    lines.append(
        "服务时间变异系数 CV 描述\"分错档位的代价\"：CV 越大，用全局均值回退时错得越多。"
        "`标定/上限` 接近 1 表示标定估计器已经用尽了准入时信息。"
    )
    lines.append("")
    lines.append("| 配置 | 服务均值 | 服务 CV | 标定 vs 滑动 | 标定/上限 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for row in detail:
        lines.append(
            f"| {row['config']} | {row['service_mean']} | {row['service_cv']} | "
            f"{row['calibrated_vs_sliding_pct']}% | {row['calibrated_over_ceiling']} |"
        )
    lines.append("")
    lines.append("## H1 判定")
    lines.append("")
    for key, value in hypotheses.items():
        lines.append(f"- {key}: {value}")
    lines.append("")
    (args.out / "ceiling_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[info-ceiling] 写入 {args.out}")
    for key, value in hypotheses.items():
        print(f"[info-ceiling] {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
