"""E7 运行后机制分析（**运行后追加，非预注册**；只读 v3/v7 结果，不发起任何网络调用）。

E7 的主判定 H7.1b 给出"档位抹平后配对收益消失"，但判定本身不解释机制。
`PREREG_v2.md` 的 H7.6 在 E7 的 hrrn 条件开始之前写下了可证伪的定量预测（先验区分度、
分类别先验均值），本模块把它当作**被核验对象**，并补上 H7.2/H7.4 没有覆盖的三处：

1. 逐位复现 H7.6 的先验数字（纯标定系数，不含在线收缩）；
2. 量化先验与实测 `predicted_ms` 的差——`CalibratedPredictor` 是"先验 + 在线收缩"，
   两者不是同一个量，混用会把机制说错；
3. 补两处混淆项：预测值与服务时间的**秩相关**（E2 认定策略收益由秩相关而非 MAE 驱动），
   以及 v3/v7 的实际负载水平 ρ（档位抹平会改变生成长度，负载可能随之变轻）。

输出（默认 `docs-4v4/results-v2/real-v7/`）：
  v7_mechanism.json  逐运行逐项数值
  v7_mechanism.md    可读摘要
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Tuple

from aios.scheduler.duration import DurationPredictor

from .experiments_info import _spearman
from .predictors import fit_calibration, visible_prompt_tokens
from .real_estimator_check import CONDITION_DIRS, _load_condition

DEFAULT_V7_ROOT = Path("docs-4v4/results-v2/real-v7")
DEFAULT_V3_ROOT = Path("docs-4v4/results-v2/real-v3")
CALIBRATION_ROOT = Path("docs-4v4/results-v2/real")
SEEDS = (0, 1)
CALIBRATED_LABEL = "hrrn_calibrated"
# H7.6 运行前写下的先验数字（PREREG_v2.md §E7 机制预测），只覆盖 seed0。
H7_6_PREREG = {
    "v3": {
        "min": 515.6, "max": 10308.8, "range": 9793.2,
        "class_mean": {"long": 9872.8, "medium": 1212.4, "short": 932.9},
    },
    "v7": {
        "min": 8529.1, "max": 10318.5, "range": 1789.4,
        "class_mean": {"long": 9872.8, "medium": 9826.2, "short": 10043.0},
    },
}
PREREG_TOLERANCE_MS = 0.05
CLASSES = ("long", "medium", "short")


def _load_calibration(root: Path) -> Dict[str, Any]:
    rows = [row for name in CONDITION_DIRS for row in _load_condition(root, name)]
    return fit_calibration(rows, service_field="service_ms")


def _prior(row: Dict[str, Any], calibration: Dict[str, Any]) -> float:
    tier = DurationPredictor._max_tokens_bucket(int(row["max_tokens"]))
    intercept = calibration["intercepts"].get(tier, calibration["default_intercept"])
    return max(1.0, intercept + calibration["slope"] * visible_prompt_tokens(row))


def _load_scenario(path: Path) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _load_requests(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _class_mean(values: List[Tuple[str, float]]) -> Dict[str, Optional[float]]:
    buckets: Dict[str, List[float]] = {}
    for name, value in values:
        buckets.setdefault(name, []).append(value)
    return {name: round(fmean(buckets[name]), 1) for name in CLASSES if name in buckets}


def _utilization(run_dir: Path) -> Dict[str, Any]:
    by_request: Dict[str, Dict[str, float]] = {}
    for line in (run_dir / "events.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        request_id = event.get("bench_request_id")
        if request_id:
            by_request.setdefault(request_id, {})[event["event"]] = event["ts"]
    arrives = [stamps["arrive"] for stamps in by_request.values() if "arrive" in stamps]
    returns = [stamps["return"] for stamps in by_request.values() if "return" in stamps]
    services = [
        stamps["backend_done"] - stamps["exec_start"]
        for stamps in by_request.values()
        if "backend_done" in stamps and "exec_start" in stamps
    ]
    span = max(returns) - min(arrives)
    busy = sum(services)
    return {
        "requests": len(by_request),
        "span_s": round(span, 3),
        "busy_s": round(busy, 3),
        "rho": round(busy / span, 4),
        "mean_service_ms": round(fmean(services) * 1000.0, 1),
        "arrival_rate_per_s": round(len(by_request) / span, 4),
    }


def analyze_run(run_dir: Path, calibration: Dict[str, Any]) -> Dict[str, Any]:
    scenario = _load_scenario(run_dir / "scenario.jsonl")
    rows = _load_requests(run_dir / "requests.csv")
    by_id = {row["request_id"]: row for row in rows}

    observed = [float(row["predicted_ms"]) for row in rows]
    service = [float(row["service_ms"]) for row in rows]
    payload: Dict[str, Any] = {
        "label": run_dir.name,
        "n_requests": len(rows),
        "observed_predicted": {
            "min": round(min(observed), 1),
            "max": round(max(observed), 1),
            "range": round(max(observed) - min(observed), 1),
            "class_mean": _class_mean([(row["prompt_class"], float(row["predicted_ms"])) for row in rows]),
        },
        "service": {
            "mean": round(fmean(service), 1),
            "class_mean": _class_mean([(row["prompt_class"], float(row["service_ms"])) for row in rows]),
        },
        "spearman_pred_vs_service": _spearman(observed, service),
        "mae_over_service": round(
            fmean(abs(float(row["pred_abs_error_measured_ms"])) for row in rows) / fmean(service), 4
        ),
        "utilization": _utilization(run_dir),
    }

    if run_dir.name == CALIBRATED_LABEL:
        priors = {row["request_id"]: _prior(row, calibration) for row in scenario}
        prior_values = list(priors.values())
        payload["prior"] = {
            "min": round(min(prior_values), 1),
            "max": round(max(prior_values), 1),
            "range": round(max(prior_values) - min(prior_values), 1),
            "class_mean": _class_mean(
                [(row["prompt_class"], priors[row["request_id"]]) for row in scenario if row["request_id"] in priors]
            ),
            "visible_tokens_min": min(visible_prompt_tokens(row) for row in scenario),
            "visible_tokens_max": max(visible_prompt_tokens(row) for row in scenario),
        }
        deltas = [
            float(by_id[request_id]["predicted_ms"]) - prior
            for request_id, prior in priors.items()
            if request_id in by_id
        ]
        payload["shrinkage"] = {
            "n_aligned": len(deltas),
            "n_prior_equals_observed": sum(1 for delta in deltas if abs(delta) < 1e-6),
            "mean_abs_delta_ms": round(fmean(abs(delta) for delta in deltas), 1),
            "max_abs_delta_ms": round(max(abs(delta) for delta in deltas), 1),
        }
    return payload


def _compare_prereg(root_key: str, run: Dict[str, Any]) -> List[Dict[str, Any]]:
    expected = H7_6_PREREG[root_key]
    prior = run.get("prior")
    if prior is None:
        return []
    checks: List[Dict[str, Any]] = []
    for field in ("min", "max", "range"):
        checks.append({
            "field": field,
            "prereg": expected[field],
            "recomputed": prior[field],
            "delta": round(prior[field] - expected[field], 3),
            "passed": abs(prior[field] - expected[field]) <= PREREG_TOLERANCE_MS,
        })
    for name, value in expected["class_mean"].items():
        recomputed = prior["class_mean"].get(name)
        checks.append({
            "field": f"class_mean.{name}",
            "prereg": value,
            "recomputed": recomputed,
            "delta": None if recomputed is None else round(recomputed - value, 3),
            "passed": recomputed is not None and abs(recomputed - value) <= PREREG_TOLERANCE_MS,
        })
    return checks


def collect(v7_root: Path, v3_root: Path, calibration: Dict[str, Any]) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "calibration": {
            "samples": sum(len(_load_condition(CALIBRATION_ROOT, name)) for name in CONDITION_DIRS),
            "slope": round(calibration["slope"], 4),
            "intercepts": {str(key): round(value, 1) for key, value in sorted(calibration["intercepts"].items())},
            "bucket_of_flat_1600": DurationPredictor._max_tokens_bucket(1600),
        },
        "roots": {},
    }
    for root_key, root in (("v3", v3_root), ("v7", v7_root)):
        runs: Dict[str, Any] = {}
        scenario_hashes: Dict[int, str] = {}
        for seed in SEEDS:
            for run_dir in sorted((root / f"seed{seed}").iterdir()):
                if not (run_dir / "requests.csv").exists():
                    continue
                runs[f"seed{seed}/{run_dir.name}"] = analyze_run(run_dir, calibration)
                scenario_hashes.setdefault(
                    seed, (run_dir / "scenario.jsonl").read_text(encoding="utf-8")
                )
        # 同一 seed 下三个条件必须共用逐位相同的场景，否则条件间不可比。
        identical = {}
        for seed in SEEDS:
            texts = {
                run_dir.name: (run_dir / "scenario.jsonl").read_text(encoding="utf-8")
                for run_dir in sorted((root / f"seed{seed}").iterdir())
                if (run_dir / "scenario.jsonl").exists()
            }
            identical[f"seed{seed}"] = len(set(texts.values())) == 1
        payload["roots"][root_key] = {"runs": runs, "scenario_identical_across_labels": identical}
    return payload


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v7-root", type=Path, default=DEFAULT_V7_ROOT)
    parser.add_argument("--v3-root", type=Path, default=DEFAULT_V3_ROOT)
    parser.add_argument("--out", type=Path, default=DEFAULT_V7_ROOT)
    args = parser.parse_args(argv)

    calibration = _load_calibration(CALIBRATION_ROOT)
    payload = collect(args.v7_root, args.v3_root, calibration)

    prereg = {
        "v3": _compare_prereg("v3", payload["roots"]["v3"]["runs"].get(f"seed0/{CALIBRATED_LABEL}", {})),
        "v7": _compare_prereg("v7", payload["roots"]["v7"]["runs"].get(f"seed0/{CALIBRATED_LABEL}", {})),
    }
    payload["h7_6_prereg_check"] = prereg
    payload["h7_6_reproduced"] = all(item["passed"] for items in prereg.values() for item in items)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "v7_mechanism.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (args.out / "v7_mechanism.md").write_text(render(payload), encoding="utf-8")
    print(f"[real-v7-mechanism] H7.6 先验复现 = {payload['h7_6_reproduced']} -> {args.out}")
    return 0


def render(payload: Dict[str, Any]) -> str:
    cal = payload["calibration"]
    lines = [
        "# E7 运行后机制分析（运行后追加，非预注册）",
        "",
        "由 `python -m benchmark.real_v7_mechanism` 生成。只读 v3/v7 结果，不发起任何网络调用。",
        "",
        f"冻结标定：{cal['samples']} 条样本，斜率 {cal['slope']} ms/token，"
        f"截距 {cal['intercepts']}；flat `max_tokens=1600` 落在档位 {cal['bucket_of_flat_1600']}。",
        "",
        "## S1 H7.6 运行前预测的逐位复现（seed0，纯先验）",
        "",
        "| 场景 | 字段 | 预注册值 | 复算值 | 差 | 结果 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for root_key in ("v3", "v7"):
        for item in payload["h7_6_prereg_check"][root_key]:
            lines.append(
                f"| {root_key} | {item['field']} | {item['prereg']} | {item['recomputed']} | "
                f"{item['delta']} | {'一致' if item['passed'] else '**不一致**'} |"
            )
    lines += [
        "",
        f"- H7.6 的先验数字全部复现：**{payload['h7_6_reproduced']}**。",
        "- 口径提醒：这些是**纯先验**（`prior()`，不含在线收缩），不是实测 `predicted_ms`。",
        "",
        "## S2 先验与实测预测的差（在线收缩）",
        "",
        "| 运行 | 对齐条数 | 先验==实测 | 平均 |差| | 最大 |差| |",
        "| --- | --- | --- | --- | --- |",
    ]
    for root_key in ("v3", "v7"):
        for run_key, run in payload["roots"][root_key]["runs"].items():
            shrinkage = run.get("shrinkage")
            if shrinkage is None:
                continue
            lines.append(
                f"| {root_key} {run_key} | {shrinkage['n_aligned']} | "
                f"{shrinkage['n_prior_equals_observed']} | {shrinkage['mean_abs_delta_ms']} | "
                f"{shrinkage['max_abs_delta_ms']} |"
            )
    lines += [
        "",
        "`CalibratedPredictor.predict = (Σ样本 + prior_strength·先验)/(n + prior_strength)`，",
        "因此实测预测会随已完成请求在线偏离先验；两者不可混用。",
        "",
        "## S3 预测值与服务时间的秩相关",
        "",
        "| 运行 | Spearman(预测, 服务) | MAE/服务均值 |",
        "| --- | --- | --- |",
    ]
    for root_key in ("v3", "v7"):
        for run_key, run in payload["roots"][root_key]["runs"].items():
            lines.append(
                f"| {root_key} {run_key} | {run['spearman_pred_vs_service']} | {run['mae_over_service']} |"
            )
    lines += [
        "",
        "## S4 分类别均值（hrrn_calibrated）",
        "",
        "| 运行 | 类别 | 先验均值 | 实测预测均值 | 服务均值 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for root_key in ("v3", "v7"):
        for run_key, run in payload["roots"][root_key]["runs"].items():
            if run["label"] != CALIBRATED_LABEL:
                continue
            prior = run.get("prior", {}).get("class_mean", {})
            for name in CLASSES:
                lines.append(
                    f"| {root_key} {run_key} | {name} | {prior.get(name)} | "
                    f"{run['observed_predicted']['class_mean'].get(name)} | "
                    f"{run['service']['class_mean'].get(name)} |"
                )
    lines += [
        "",
        "## S5 负载水平（档位抹平是否顺带把负载变轻）",
        "",
        "| 运行 | ρ | 平均服务 ms | 到达率 /s | 跨度 s |",
        "| --- | --- | --- | --- | --- |",
    ]
    for root_key in ("v3", "v7"):
        for run_key, run in payload["roots"][root_key]["runs"].items():
            util = run["utilization"]
            lines.append(
                f"| {root_key} {run_key} | {util['rho']} | {util['mean_service_ms']} | "
                f"{util['arrival_rate_per_s']} | {util['span_s']} |"
            )
    identical = {
        root_key: payload["roots"][root_key]["scenario_identical_across_labels"]
        for root_key in ("v3", "v7")
    }
    lines += [
        "",
        "## 场景一致性",
        "",
        f"- 同一 seed 下各条件共用逐位相同的场景：{json.dumps(identical, ensure_ascii=False)}。",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
