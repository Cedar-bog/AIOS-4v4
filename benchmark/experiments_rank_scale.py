"""E11：预测值变换下的不变性——选择规则到底消费预测值的什么（离线、确定性）。

E2 报告"策略收益由预测值与实测服务时间的秩相关决定，而不是 MAE"，但那是经验相关。
本模块在 E5/E6 的确定性重放器上直接检验选择规则对预测值标度的结构依赖：把估计器的
输出包一层严格递增变换 f，在同一批冻结的真实服务时间上重新重放，逐请求比较派发轨迹。

不发起网络调用、不使用墙钟，可与计时敏感实验并行运行。

假设与判定标准在运行前写定于 `docs-4v4/results-v2/PREREG_v2.md` 的 E11 节。

输出（默认 `docs-4v4/results-v2/rank-scale/`）：
  scale_runs.csv         每个（实现 × 基线估计器 × 策略 × 变换）一行
  scale_invariance.csv   相对恒等变换的逐请求轨迹差
  scale_equivariance.csv ratio_threshold 的 k → k·c 等变检验
  scale_summary.json     全部结果 + H11.1~H11.5 判定
  scale_report.md        可读摘要
"""

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from aios.scheduler.policies import make_selection

from .predictors import fit_calibration, make_predictor
from .real_replay import (
    COLD_START_MS,
    MODEL_NAME,
    PREDICTOR_WINDOW,
    build_requests,
    calibration_for,
    load_run,
    simulate,
    summarize,
)

DEFAULT_ROOTS = [
    Path("docs-4v4/results-v2/real"),
    Path("docs-4v4/results-v2/real-v3"),
    Path("docs-4v4/results-v2/real-v7"),
]
DEFAULT_OUT = Path("docs-4v4/results-v2/rank-scale")
DEFAULT_CALIBRATION_ROOT = Path("docs-4v4/results-v2/real")

BASE_PREDICTORS = ["oracle", "calibrated", "sliding"]

POLICY_SPECS: List[Tuple[str, str, Dict[str, Any]]] = [
    ("shortest", "shortest", {}),
    ("hrrn", "hrrn", {}),
    ("aging_1", "aging_shortest", {"max_wait_seconds": 1.0}),
    ("mlfq", "mlfq", {"max_wait_seconds": 5.0, "aging_steps": 4}),
    ("ratio_1", "ratio_threshold", {"k": 1.0}),
    ("ratio_4", "ratio_threshold", {"k": 4.0}),
]
ORDERING_ONLY = {"shortest", "aging_1", "mlfq"}
RATIO_POLICIES = {"ratio_1", "ratio_4"}

TRANSFORMS: List[Tuple[str, str, Callable[[float], float]]] = [
    ("identity", "identity", lambda value: value),
    ("scale_1e-6", "scale", lambda value: value * 1e-6),
    ("scale_1e-4", "scale", lambda value: value * 1e-4),
    ("scale_1_64", "scale", lambda value: value / 64.0),
    ("scale_1_16", "scale", lambda value: value / 16.0),
    ("scale_1_4", "scale", lambda value: value / 4.0),
    ("scale_4", "scale", lambda value: value * 4.0),
    ("scale_16", "scale", lambda value: value * 16.0),
    ("scale_64", "scale", lambda value: value * 64.0),
    ("pow_0.5", "power", lambda value: value ** 0.5),
    ("pow_2", "power", lambda value: value ** 2.0),
    ("offset_plus", "offset", lambda value: value + 100000.0),
    ("offset_minus", "offset", lambda value: value - 100000.0),
    ("log", "log", lambda value: math.log(max(value, 1e-9))),
]
SCALE_FACTORS = {
    "scale_1e-6": 1e-6,
    "scale_1e-4": 1e-4,
    "scale_1_64": 1.0 / 64.0,
    "scale_1_16": 1.0 / 16.0,
    "scale_1_4": 1.0 / 4.0,
    "scale_4": 4.0,
    "scale_16": 16.0,
    "scale_64": 64.0,
}
TRANSFORM_FN = {name: fn for name, _, fn in TRANSFORMS}
IDENTITY = TRANSFORM_FN["identity"]
TOLERANCE_S = 1e-9
MEAN_TOLERANCE_MS = 1.0
MAE_RATIO_TARGET = 10.0

RUN_FIELDNAMES = [
    "realization", "root", "base_predictor", "policy", "transform", "transform_family",
    "capacity", "requests", "response_mean", "response_p95", "response_p99", "queue_mean",
    "service_mean", "pred_mae", "pred_bias", "pred_mae_over_service",
    "n_pred_below_1ms", "clamp_fraction", "overtake_pairs",
]
INVARIANCE_FIELDNAMES = [
    "realization", "base_predictor", "policy", "transform", "transform_family",
    "clamp_fraction", "max_abs_start_delta_s", "max_abs_end_delta_s", "n_start_changed",
    "response_mean_delta_ms", "pred_mae", "pred_mae_over_service", "identical",
]
EQUIVARIANCE_FIELDNAMES = [
    "realization", "base_predictor", "policy", "k", "scale", "k_scaled",
    "clamp_fraction_scaled", "max_abs_start_delta_s", "max_abs_end_delta_s",
    "n_start_changed", "identical",
]


class TransformedPredictor:
    """把基线估计器的输出包一层变换；observe 原样转发，保持在线更新语义不变。"""

    def __init__(self, base: Any, fn: Callable[[float], float]) -> None:
        self._base = base
        self._fn = fn

    def predict(self, syscall: Any) -> float:
        return self._fn(self._base.predict(syscall))

    def observe(self, syscall: Any, service_ms: float) -> None:
        self._base.observe(syscall, service_ms)


def discover(roots: Sequence[Path], exclude: Sequence[str] = ()) -> List[Tuple[str, str, Path]]:
    """找出同时具备 scenario.jsonl、requests.csv 与 summary.json 的运行目录。

    要求 summary.json 是为了排除仍在写入的运行（例如 E7 未完成的条件）。
    `exclude` 是完整的实现标签（`root/相对路径`），用于复现某个历史实现集合。
    """
    blocked = set(exclude)
    found: List[Tuple[str, str, Path]] = []
    for root in roots:
        if not root.exists():
            continue
        for scenario in sorted(root.rglob("scenario.jsonl")):
            run_dir = scenario.parent
            if not (run_dir / "requests.csv").exists():
                continue
            if not (run_dir / "summary.json").exists():
                continue
            relative = run_dir.relative_to(root).as_posix()
            if f"{root.name}/{relative}" in blocked:
                continue
            found.append((root.name, relative, run_dir))
    return found


def calibration_rows(run_dir: Path) -> List[Dict[str, Any]]:
    scenario: Dict[str, Dict[str, Any]] = {}
    with (run_dir / "scenario.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                row = json.loads(line)
                scenario[row["request_id"]] = row
    rows: List[Dict[str, Any]] = []
    with (run_dir / "requests.csv").open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            row = scenario.get(record["request_id"])
            if row is None or record.get("service_ms") in (None, ""):
                continue
            rows.append(
                {
                    "prompt_tokens": int(row["prompt_tokens"]),
                    "prompt_class": row.get("prompt_class"),
                    "max_tokens": int(row["max_tokens"]),
                    "service_ms": float(record["service_ms"]),
                }
            )
    return rows


def resolve_calibration(
    label: str,
    root_name: str,
    rows_by_realization: Dict[str, List[Dict[str, Any]]],
    mode: str = "pool",
    calibration_root: Path = DEFAULT_CALIBRATION_ROOT,
    loocv_roots: Sequence[str] = (),
) -> Dict[str, Any]:
    """标定口径。

    `pool`（E11/E12 原口径）：同 root 内留一实现，用本模块自己的行加载器。
    `replay`：逐位沿用 E5/E6/E7 重放的标定 —— `loocv_roots` 里的 root 走
    `real_replay.calibration_for(calibration_root, 当前条件, "loocv")`，其余 root 走
    同一函数的 `"frozen"`。两条路径连行顺序都相同，因此与 E5/E7 的重放可以逐位比对。"""
    if mode == "replay":
        if root_name in loocv_roots:
            return calibration_for(calibration_root, label.split("/", 1)[1], "loocv")
        return calibration_for(calibration_root, None, "frozen")
    pool = [
        row
        for other, rows in rows_by_realization.items()
        if other != label and other.split("/", 1)[0] == root_name
        for row in rows
    ]
    return fit_calibration(pool) if pool else fit_calibration(rows_by_realization[label])


def _base_predictor(mode: str, calibration: Optional[Dict[str, Any]]) -> Any:
    params: Dict[str, Any] = {"calibration": calibration} if mode == "calibrated" else {}
    return make_predictor(
        mode,
        model_name=MODEL_NAME,
        cold_start_ms=COLD_START_MS,
        window=PREDICTOR_WINDOW,
        params=params,
    )


def _replay(
    requests: Sequence[Any],
    capacity: int,
    mode: str,
    calibration: Optional[Dict[str, Any]],
    policy: str,
    params: Dict[str, Any],
    fn: Callable[[float], float],
) -> Tuple[Dict[int, float], Dict[int, float], Dict[str, Any], int]:
    predictor = TransformedPredictor(_base_predictor(mode, calibration), fn)
    chooser = make_selection(policy, predictor, params)
    starts, ends, predicted, peak = simulate(requests, capacity, chooser, predictor)
    metrics = summarize(requests, starts, ends, predicted, peak, capacity)
    below = sum(1 for value in predicted.values() if value < 1.0)
    metrics["n_pred_below_1ms"] = below
    metrics["clamp_fraction"] = round(below / len(predicted), 4) if predicted else 0.0
    return starts, ends, metrics, peak


def _trajectory_delta(
    reference: Tuple[Dict[int, float], Dict[int, float]],
    other: Tuple[Dict[int, float], Dict[int, float]],
) -> Dict[str, Any]:
    ref_starts, ref_ends = reference
    starts, ends = other
    start_delta = max(abs(starts[index] - ref_starts[index]) for index in ref_starts)
    end_delta = max(abs(ends[index] - ref_ends[index]) for index in ref_ends)
    changed = sum(1 for index in ref_starts if starts[index] != ref_starts[index])
    return {
        "max_abs_start_delta_s": start_delta,
        "max_abs_end_delta_s": end_delta,
        "n_start_changed": changed,
        "identical": bool(
            start_delta < TOLERANCE_S and end_delta < TOLERANCE_S and changed == 0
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
    invariance: List[Dict[str, Any]] = []
    equivariance: List[Dict[str, Any]] = []
    determinism: List[Dict[str, Any]] = []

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
            for policy_label, policy, params in POLICY_SPECS:
                reference: Optional[Tuple[Dict[int, float], Dict[int, float]]] = None
                reference_metrics: Optional[Dict[str, Any]] = None
                for transform, family, fn in TRANSFORMS:
                    starts, ends, metrics, _ = _replay(
                        requests, capacity, mode, calibration, policy, params, fn
                    )
                    runs.append(
                        {
                            "realization": label,
                            "root": root_name,
                            "base_predictor": mode,
                            "policy": policy_label,
                            "transform": transform,
                            "transform_family": family,
                            "capacity": capacity,
                            "requests": metrics["requests"],
                            "response_mean": metrics["response_mean"],
                            "response_p95": metrics["response_p95"],
                            "response_p99": metrics["response_p99"],
                            "queue_mean": metrics["queue_mean"],
                            "service_mean": metrics["service_mean"],
                            "pred_mae": metrics["pred_mae"],
                            "pred_bias": metrics["pred_bias"],
                            "pred_mae_over_service": _ratio(
                                metrics["pred_mae"], metrics["service_mean"]
                            ),
                            "n_pred_below_1ms": metrics["n_pred_below_1ms"],
                            "clamp_fraction": metrics["clamp_fraction"],
                            "overtake_pairs": metrics["overtake_pairs"],
                        }
                    )
                    if transform == "identity":
                        reference = (starts, ends)
                        reference_metrics = metrics
                        continue
                    assert reference is not None and reference_metrics is not None
                    delta = _trajectory_delta(reference, (starts, ends))
                    invariance.append(
                        {
                            "realization": label,
                            "base_predictor": mode,
                            "policy": policy_label,
                            "transform": transform,
                            "transform_family": family,
                            "clamp_fraction": metrics["clamp_fraction"],
                            "max_abs_start_delta_s": delta["max_abs_start_delta_s"],
                            "max_abs_end_delta_s": delta["max_abs_end_delta_s"],
                            "n_start_changed": delta["n_start_changed"],
                            "response_mean_delta_ms": round(
                                metrics["response_mean"] - reference_metrics["response_mean"], 3
                            ),
                            "pred_mae": metrics["pred_mae"],
                            "pred_mae_over_service": _ratio(
                                metrics["pred_mae"], metrics["service_mean"]
                            ),
                            "identical": delta["identical"],
                        }
                    )

                if policy_label in RATIO_POLICIES:
                    for transform, factor in SCALE_FACTORS.items():
                        scaled_starts, scaled_ends, scaled_metrics, _ = _replay(
                            requests, capacity, mode, calibration, policy, params,
                            TRANSFORM_FN[transform],
                        )
                        k = float(params["k"])
                        shifted = dict(params)
                        shifted["k"] = k * factor
                        shifted_starts, shifted_ends, _, _ = _replay(
                            requests, capacity, mode, calibration, policy, shifted, IDENTITY
                        )
                        delta = _trajectory_delta(
                            (scaled_starts, scaled_ends), (shifted_starts, shifted_ends)
                        )
                        equivariance.append(
                            {
                                "realization": label,
                                "base_predictor": mode,
                                "policy": policy_label,
                                "k": k,
                                "scale": transform,
                                "k_scaled": k * factor,
                                "clamp_fraction_scaled": scaled_metrics["clamp_fraction"],
                                "max_abs_start_delta_s": delta["max_abs_start_delta_s"],
                                "max_abs_end_delta_s": delta["max_abs_end_delta_s"],
                                "n_start_changed": delta["n_start_changed"],
                                "identical": delta["identical"],
                            }
                        )

        # 确定性自检：同一配置重放两次必须逐请求相同。
        first_mode = BASE_PREDICTORS[0]
        first_policy, first_name, first_params = POLICY_SPECS[0]
        once = _replay(
            requests, capacity, first_mode, calibration, first_policy, first_params, IDENTITY
        )
        twice = _replay(
            requests, capacity, first_mode, calibration, first_policy, first_params, IDENTITY
        )
        delta = _trajectory_delta((once[0], once[1]), (twice[0], twice[1]))
        determinism.append(
            {
                "realization": label,
                "base_predictor": first_mode,
                "policy": first_name,
                "identical": delta["identical"],
                "max_abs_start_delta_s": delta["max_abs_start_delta_s"],
            }
        )

    return {
        "realizations": [f"{root_name}/{relative}" for root_name, relative, _ in realizations],
        "runs": runs,
        "invariance": invariance,
        "equivariance": equivariance,
        "determinism": determinism,
        "calibration": {
            "mode": calibration_mode,
            "root": calibration_root.as_posix(),
            "loocv_roots": list(loocv_roots),
        },
        "capacity": capacity_override if capacity_override else "source",
    }


def _ratio(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
    if numerator is None or not denominator:
        return None
    return round(numerator / denominator, 4)


def analyze(payload: Dict[str, Any]) -> Dict[str, Any]:
    invariance = payload["invariance"]
    equivariance = payload["equivariance"]

    ordering = [row for row in invariance if row["policy"] in ORDERING_ONLY]
    hrrn = [row for row in invariance if row["policy"] == "hrrn"]
    hrrn_scale = [row for row in hrrn if row["transform_family"] == "scale"]
    hrrn_scale_clean = [row for row in hrrn_scale if row["clamp_fraction"] == 0.0]
    hrrn_scale_clamped = [row for row in hrrn_scale if row["clamp_fraction"] > 0.0]
    hrrn_other = [row for row in hrrn if row["transform_family"] != "scale"]

    h11_1 = {
        "n_comparisons": len(ordering),
        "n_identical": sum(1 for row in ordering if row["identical"]),
        "max_abs_start_delta_s": max((row["max_abs_start_delta_s"] for row in ordering), default=0.0),
        "max_abs_end_delta_s": max((row["max_abs_end_delta_s"] for row in ordering), default=0.0),
        "max_pred_mae_over_service": max(
            (row["pred_mae_over_service"] or 0.0 for row in ordering), default=0.0
        ),
    }
    h11_1["passed"] = bool(
        ordering
        and h11_1["n_identical"] == len(ordering)
        and h11_1["max_pred_mae_over_service"] >= MAE_RATIO_TARGET
    )

    h11_2 = {
        "n_scale_clean": len(hrrn_scale_clean),
        "n_scale_clean_identical": sum(1 for row in hrrn_scale_clean if row["identical"]),
        "max_abs_start_delta_s_clean": max(
            (row["max_abs_start_delta_s"] for row in hrrn_scale_clean), default=0.0
        ),
        "n_other": len(hrrn_other),
        "n_other_changed": sum(1 for row in hrrn_other if not row["identical"]),
        "max_abs_response_mean_delta_ms_other": max(
            (abs(row["response_mean_delta_ms"]) for row in hrrn_other), default=0.0
        ),
    }
    h11_2["passed"] = bool(
        hrrn_scale_clean
        and h11_2["n_scale_clean_identical"] == len(hrrn_scale_clean)
        and h11_2["n_other_changed"] > 0
        and h11_2["max_abs_response_mean_delta_ms_other"] > MEAN_TOLERANCE_MS
    )

    h11_3 = {
        "n_comparisons": len(equivariance),
        "n_identical": sum(1 for row in equivariance if row["identical"]),
        "n_clamped": sum(1 for row in equivariance if row["clamp_fraction_scaled"] > 0.0),
        "n_clamped_identical": sum(
            1 for row in equivariance
            if row["clamp_fraction_scaled"] > 0.0 and row["identical"]
        ),
        "max_abs_start_delta_s": max(
            (row["max_abs_start_delta_s"] for row in equivariance), default=0.0
        ),
    }
    clean_equivariance = [row for row in equivariance if row["clamp_fraction_scaled"] == 0.0]
    h11_3["n_clean"] = len(clean_equivariance)
    h11_3["n_clean_identical"] = sum(1 for row in clean_equivariance if row["identical"])
    h11_3["passed"] = bool(
        clean_equivariance and h11_3["n_clean_identical"] == len(clean_equivariance)
    )

    clamped_equivariance = [row for row in equivariance if row["clamp_fraction_scaled"] > 0.0]
    h11_5 = {
        "n_hrrn_clamped": len(hrrn_scale_clamped),
        "n_hrrn_clamped_changed": sum(1 for row in hrrn_scale_clamped if not row["identical"]),
        "n_equivariance_clamped": len(clamped_equivariance),
        "n_equivariance_clamped_changed": sum(
            1 for row in clamped_equivariance if not row["identical"]
        ),
        "examples": [
            {
                "realization": row["realization"],
                "base_predictor": row["base_predictor"],
                "transform": row["transform"],
                "clamp_fraction": row["clamp_fraction"],
                "n_start_changed": row["n_start_changed"],
                "response_mean_delta_ms": row["response_mean_delta_ms"],
            }
            for row in hrrn_scale_clamped
            if not row["identical"]
        ][:8],
    }
    h11_5["passed"] = bool(
        h11_5["n_hrrn_clamped_changed"] > 0 or h11_5["n_equivariance_clamped_changed"] > 0
    )

    gamma_rows = [row for row in hrrn if row["transform_family"] == "power"]
    by_cell: Dict[Tuple[str, str, str], Dict[str, float]] = {}
    for row in gamma_rows:
        key = (row["realization"], row["base_predictor"], row["transform"])
        by_cell.setdefault(key, {})["response_mean_delta_ms"] = row["response_mean_delta_ms"]
    improved = [
        {"realization": key[0], "base_predictor": key[1], "transform": key[2], **values}
        for key, values in sorted(by_cell.items())
        if values["response_mean_delta_ms"] < 0
    ]
    h11_4 = {
        "n_cells": len(by_cell),
        "n_improved": len(improved),
        "best": min(
            (
                {"realization": key[0], "base_predictor": key[1], "transform": key[2], **values}
                for key, values in by_cell.items()
            ),
            key=lambda item: item["response_mean_delta_ms"],
            default=None,
        ),
        "improved_cells": improved,
    }
    h11_4["passed"] = None  # 探索性：只报告，不判定通过与否

    return {
        "n_realizations": len(payload["realizations"]),
        "n_runs": len(payload["runs"]),
        "determinism_ok": all(row["identical"] for row in payload["determinism"]),
        "H11.1": h11_1,
        "H11.2": h11_2,
        "H11.3": h11_3,
        "H11.4": h11_4,
        "H11.5": h11_5,
    }


def render(payload: Dict[str, Any], result: Dict[str, Any]) -> str:
    h1, h2, h3, h4, h5 = (
        result["H11.1"], result["H11.2"], result["H11.3"], result["H11.4"], result["H11.5"]
    )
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
        "# E11 预测值变换下的不变性",
        "",
        f"离线、确定性重放。{result['n_realizations']} 个实现 × {len(BASE_PREDICTORS)} 个基线估计器 "
        f"× {len(POLICY_SPECS)} 个策略 × {len(TRANSFORMS)} 个变换，共 {result['n_runs']} 次重放。",
        f"确定性自检（同一配置重放两次逐请求相同）：{'通过' if result['determinism_ok'] else '不通过'}。",
        cal_line,
        cap_line,
        "",
        "## H11.1 只看序的策略对任意严格递增变换不变（验证性）",
        "",
        f"- 比较数 {h1['n_comparisons']}，轨迹逐请求相同 {h1['n_identical']}。",
        f"- 最大起点差 {h1['max_abs_start_delta_s']:.3e} s，最大终点差 {h1['max_abs_end_delta_s']:.3e} s。",
        f"- 同一批比较里 MAE/服务均值的最大值 {h1['max_pred_mae_over_service']}。",
        f"- 判定：**{'通过' if h1['passed'] else '不通过'}**。",
        "",
        "## H11.2 hrrn 对正缩放不变、对非线性单调变换敏感（验证性）",
        "",
        f"- 缩放族且未触发截断：{h2['n_scale_clean_identical']}/{h2['n_scale_clean']} 逐请求相同，"
        f"最大起点差 {h2['max_abs_start_delta_s_clean']:.3e} s。",
        f"- 其余族（幂/平移/对数）：{h2['n_other_changed']}/{h2['n_other']} 轨迹改变，"
        f"响应均值最大改变 {h2['max_abs_response_mean_delta_ms_other']} ms。",
        f"- 判定：**{'通过' if h2['passed'] else '不通过'}**。",
        "",
        "## H11.3 ratio_threshold 对缩放等变（k → k·c）（验证性）",
        "",
        f"- 未触发截断的比较：{h3['n_clean_identical']}/{h3['n_clean']} 逐请求相同。",
        f"- 全部比较 {h3['n_comparisons']}，其中触发截断 {h3['n_clamped']} 次、"
        f"截断下仍相同 {h3['n_clamped_identical']} 次。",
        f"- 判定：**{'通过' if h3['passed'] else '不通过'}**。",
        "",
        "## H11.4 幂变换能否改善 hrrn（探索性）",
        "",
        f"- 单元数 {h4['n_cells']}，其中响应均值改善 {h4['n_improved']} 个。",
    ]
    if h4["best"] is not None:
        best = h4["best"]
        lines.append(
            f"- 最好的一格：{best['realization']} / {best['base_predictor']} / {best['transform']}，"
            f"Δ响应均值 {best['response_mean_delta_ms']} ms。"
        )
    lines += [
        "- 探索性假设，不判定通过与否；无论结果如何都按原样报告。",
        "",
        "## H11.5 max(1.0, ·) 截断破坏缩放不变性（验证性，边界）",
        "",
        f"- hrrn 在缩放族下触发截断 {h5['n_hrrn_clamped']} 次，其中轨迹改变 {h5['n_hrrn_clamped_changed']} 次。",
        f"- ratio_threshold 等变检验中触发截断 {h5['n_equivariance_clamped']} 次，"
        f"其中轨迹改变 {h5['n_equivariance_clamped_changed']} 次。",
        f"- 判定：**{'通过' if h5['passed'] else '不通过'}**。",
        "",
        "| 实现 | 估计器 | 变换 | 截断比例 | 起点改变数 | Δ响应均值 ms |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in h5["examples"]:
        lines.append(
            f"| {item['realization']} | {item['base_predictor']} | {item['transform']} | "
            f"{item['clamp_fraction']} | {item['n_start_changed']} | {item['response_mean_delta_ms']} |"
        )
    lines.append("")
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
    _write_csv(args.out / "scale_runs.csv", RUN_FIELDNAMES, payload["runs"])
    _write_csv(args.out / "scale_invariance.csv", INVARIANCE_FIELDNAMES, payload["invariance"])
    _write_csv(
        args.out / "scale_equivariance.csv", EQUIVARIANCE_FIELDNAMES, payload["equivariance"]
    )
    (args.out / "scale_summary.json").write_text(
        json.dumps(
            {"summary": result, "realizations": payload["realizations"],
             "calibration": payload["calibration"], "capacity": payload["capacity"],
             "determinism": payload["determinism"]},
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    (args.out / "scale_report.md").write_text(render(payload, result), encoding="utf-8")
    print(
        f"[rank-scale] {result['n_runs']} runs / {result['n_realizations']} realizations "
        f"/ calibration={args.calibration_mode} / capacity={payload['capacity']} -> {args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
