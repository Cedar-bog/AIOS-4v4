"""真实 API v3：估计器修复后的过载策略对比。

背景：v2 的真实 API 策略对比不可解释，主要原因是滑动均值估计器在分组无样本时回退到
全局均值，把短/中请求预测成 8 s 左右（实测约 1 s）。离线留一条件交叉验证表明，离线
标定的线性估计器把 MAE 降到滑动均值的 0.43 倍（见 real/estimator_check.json），
因此这里用同一端点、同一到达率重做策略对比：

  fifo / hrrn+sliding / hrrn+calibrated / shortest+calibrated

标定系数来自冻结基线的 200 条真实观测（不包含本次运行的任何观测）。
类别比例改为 short/medium/long = 0.15/0.15/0.70、每条件 80 个请求，
使短/中样本从 3/5 提高到约 12/12，同时保持 C=1 下的持续队列。
条件之间冷却 65 s，避免上个条件末尾的突发占用下个条件的限流窗口。

密钥仍只从环境变量/.env 读取；未填写时直接退出，不发起任何网络调用。
"""

import argparse
import csv
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional

from .metrics import analyze
from .predictors import fit_calibration
from .real_backend import load_env_file
from .real_estimator_check import CONDITION_DIRS, _load_condition
from .runner import build_llm, resolve_llm_options, run_once
from .scenario import generate, load_config

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/real-v3")
CALIBRATION_ROOT = Path("docs-4v4/results-v2/real")
DEFAULT_CONFIG = "v3_real_policy"

CONDITIONS = [
    {"label": "fifo", "policy": "fifo", "predictor_mode": "global_mean", "use_calibration": False},
    {"label": "hrrn_sliding", "policy": "hrrn", "predictor_mode": "sliding", "use_calibration": False},
    {"label": "hrrn_calibrated", "policy": "hrrn", "predictor_mode": "calibrated", "use_calibration": True},
    {"label": "shortest_calibrated", "policy": "shortest", "predictor_mode": "calibrated", "use_calibration": True},
]


def _measured_error(requests_csv: Path) -> Dict[str, Optional[float]]:
    signed: List[float] = []
    with requests_csv.open(encoding="utf-8", newline="") as fh:
        for record in csv.DictReader(fh):
            predicted = record.get("predicted_ms")
            service = record.get("service_ms")
            if predicted in (None, "") or service in (None, ""):
                continue
            signed.append(float(predicted) - float(service))
    if not signed:
        return {"mae": None, "bias": None, "abs_p95": None}
    absolute = sorted(abs(value) for value in signed)
    index = max(0, min(len(absolute) - 1, math.ceil(0.95 * len(absolute)) - 1))
    return {
        "mae": round(fmean(absolute), 3),
        "bias": round(fmean(signed), 3),
        "abs_p95": round(absolute[index], 3),
    }


def _class_metrics(summary: Dict[str, Any]) -> Dict[str, Any]:
    groups = summary["combined"]["groups"]
    payload: Dict[str, Any] = {}
    for name, group in groups.items():
        if not name.startswith("class:"):
            continue
        payload[name.split(":", 1)[1]] = {
            "count": group["count"],
            "response_mean": group["metrics"]["response_ms"]["mean"],
            "response_p95": group["metrics"]["response_ms"]["p95"],
            "queue_mean": group["metrics"]["queue_wait_ms"]["mean"],
            "queue_p95": group["metrics"]["queue_wait_ms"]["p95"],
            "service_mean": group["metrics"]["service_ms"]["mean"],
        }
    return payload


def _verify(target: Path, summary: Dict[str, Any]) -> Dict[str, Any]:
    overview = summary["combined"]["overview"]
    attempts = 0
    backend_errors: List[str] = []
    with (target / "events.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if record.get("event") == "backend_done":
                attempts += int(record.get("attempts") or 1)
                if record.get("error"):
                    backend_errors.append(str(record.get("error")))
    return {
        "requests": overview["requests"],
        "delivered": overview["delivered"],
        "success_rate": overview["success_rate"],
        "status_codes": overview["status_codes"],
        "rate_429": overview["rate_429"],
        "notify_missing": overview["notify_missing"],
        "notify_duplicate": overview["notify_duplicate"],
        "backend_calls": attempts,
        "backend_errors": backend_errors,
        "clean": (
            overview["delivered"] == overview["requests"]
            and overview["success_rate"] == 1.0
            and overview["notify_missing"] == 0
            and overview["notify_duplicate"] == 0
            and not backend_errors
        ),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--seeds", type=int, nargs="*", default=[0, 1])
    parser.add_argument("--cooldown", type=float, default=65.0)
    parser.add_argument("--conditions", nargs="*", default=[item["label"] for item in CONDITIONS])
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)

    base_config = load_config(str(CONFIG_DIR / f"{args.config}.yaml"))
    key_env = (base_config.get("llm") or {}).get("api_key_env", "DEEPSEEK_API_KEY")
    load_env_file()
    if not os.environ.get(key_env):
        print(
            f"[real-v3] 未检测到 {key_env}：请在项目根目录 .env 中填写后再运行；本次未发起网络调用。",
            flush=True,
        )
        return 2

    calibration_rows = [
        row for name in CONDITION_DIRS for row in _load_condition(CALIBRATION_ROOT, name)
    ]
    calibration = fit_calibration(calibration_rows, service_field="service_ms")
    print(
        f"[real-v3] 标定样本 {calibration['samples']} 条，"
        f"斜率 {calibration['slope']:.4f} ms/token，"
        f"截距 { {key: round(value, 1) for key, value in sorted(calibration['intercepts'].items())} }",
        flush=True,
    )

    llm_options = resolve_llm_options(base_config)
    temperature = llm_options.get("temperature")
    selected = [item for item in CONDITIONS if item["label"] in args.conditions]
    if not selected:
        print("[real-v3] 没有匹配的条件。", flush=True)
        return 2

    completed: List[Dict[str, Any]] = []
    jobs = [(seed, item) for seed in args.seeds for item in selected]
    for index, (seed, item) in enumerate(jobs):
        target = args.out / f"seed{seed}" / item["label"]
        if target.exists() and not args.force:
            print(f"[real-v3] skip existing {target}", flush=True)
            completed.append({"seed": seed, "label": item["label"], "status": "skipped"})
            continue
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

        config = dict(base_config)
        config["seed"] = seed
        rows = generate(config)
        with (target / "scenario.jsonl").open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")

        predictor_params = {"calibration": calibration} if item["use_calibration"] else {}
        print(f"[real-v3] run seed{seed}/{item['label']}", flush=True)
        run_once(
            rows=rows,
            out_dir=target,
            batch_interval=float(config.get("batch_interval", 0.1)),
            max_concurrency=int(config.get("max_concurrency", 1)),
            selection_policy=item["policy"],
            predictor_mode=item["predictor_mode"],
            predictor_params=predictor_params,
            scheduler_kind="bounded",
            llm=build_llm(llm_options),
            temperature=temperature,
        )
        summary = analyze(str(target))
        overview = summary["combined"]["overview"]
        metrics = summary["combined"]["groups"]["all"]["metrics"]
        compact = {
            "seed": seed,
            "label": item["label"],
            "policy": item["policy"],
            "predictor_mode": item["predictor_mode"],
            "overview": overview,
            "response_ms": metrics["response_ms"],
            "queue_wait_ms": metrics["queue_wait_ms"],
            "pred_abs_error_measured_ms": _measured_error(target / "requests.csv"),
            "class_metrics": _class_metrics(summary),
            "verification": _verify(target, summary),
            "llm": resolve_llm_options(config),
        }
        (target / "compact.json").write_text(
            json.dumps(compact, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        completed.append(
            {
                "seed": seed,
                "label": item["label"],
                "response_mean_ms": metrics["response_ms"]["mean"],
                "response_p95_ms": metrics["response_ms"]["p95"],
                "queue_mean_ms": metrics["queue_wait_ms"]["mean"],
                "goodput_rps": overview["goodput_rps"],
                "success_rate": overview["success_rate"],
                "rate_429": overview["rate_429"],
                "pred_mae_ms": compact["pred_abs_error_measured_ms"]["mae"],
                "clean": compact["verification"]["clean"],
            }
        )
        print(
            f"[real-v3] done seed{seed}/{item['label']} "
            f"response_mean={metrics['response_ms']['mean']} "
            f"p95={metrics['response_ms']['p95']} "
            f"pred_mae={compact['pred_abs_error_measured_ms']['mae']} "
            f"clean={compact['verification']['clean']}",
            flush=True,
        )
        if index + 1 < len(jobs) and args.cooldown > 0:
            print(f"[real-v3] cooldown {args.cooldown:.0f}s", flush=True)
            time.sleep(args.cooldown)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "real_v3_summary.json").write_text(
        json.dumps(
            {
                "calibration": {
                    "samples": calibration["samples"],
                    "slope": calibration["slope"],
                    "intercepts": calibration["intercepts"],
                    "default_intercept": calibration["default_intercept"],
                    "source": "docs-4v4/results-v2/real (冻结基线五个条件)",
                },
                "runs": completed,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
