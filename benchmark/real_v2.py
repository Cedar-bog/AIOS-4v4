"""v2 真实 API（DeepSeek Flash 1214）核心确认实验驱动。

密钥从项目根目录 .env 的 DEEPSEEK_API_KEY 读取；未填写时直接退出并说明原因，
不会发起任何网络调用。配置按端点实测约 15 次/分钟的限流设计（均匀到达
0.15 req/s 即 9 RPM，长请求占比 0.75、约 1200 completion tokens），默认跑：
  1) 稳态机制：batched vs bounded_fifo（C=3，rho≈0.39）
  2) 过载策略：bounded_fifo / bounded_hrrn / bounded_aging_shortest（C=1，rho≈1.16）
条件之间默认冷却 65s，避免上个条件末尾的突发占用下个条件的限流窗口。
所有输出位于 docs-4v4/results-v2/real/<矩阵>/<标签>/。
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
from typing import Dict, List, Optional

from benchmark.real_backend import RealLLMAdapter, load_env_file
from benchmark.runner import run_experiment
from benchmark.scenario import load_config

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/real")


def _default_cases() -> List[dict]:
    return [
        {
            "matrix": "steady_mechanism",
            "label": "batched",
            "config": "v2_real_continuous",
            "scheduler_kind": "batched",
            "selection_policy": "fifo",
            "predictor_mode": "sliding",
        },
        {
            "matrix": "steady_mechanism",
            "label": "bounded_fifo",
            "config": "v2_real_continuous",
            "scheduler_kind": "bounded",
            "selection_policy": "fifo",
            "predictor_mode": "sliding",
        },
        {
            "matrix": "overload_policies",
            "label": "bounded_fifo",
            "config": "v2_real_overload",
            "scheduler_kind": "bounded",
            "selection_policy": "fifo",
            "predictor_mode": "sliding",
        },
        {
            "matrix": "overload_policies",
            "label": "bounded_hrrn",
            "config": "v2_real_overload",
            "scheduler_kind": "bounded",
            "selection_policy": "hrrn",
            "predictor_mode": "sliding",
        },
        {
            "matrix": "overload_policies",
            "label": "bounded_aging_shortest",
            "config": "v2_real_overload",
            "scheduler_kind": "bounded",
            "selection_policy": "aging_shortest",
            "predictor_mode": "sliding",
        },
    ]


def _measured_prediction_error(requests_csv: Path) -> Dict[str, Optional[float]]:
    """预测值与实测服务时间的误差；真实后端没有可用的计划服务时间。"""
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
        "mae": round(sum(absolute) / len(absolute), 3),
        "bias": round(sum(signed) / len(signed), 3),
        "abs_p95": round(absolute[index], 3),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--only-matrix", default=None, help="steady_mechanism 或 overload_policies")
    parser.add_argument("--cooldown", type=float, default=65.0, help="条件之间冷却秒数，清空限流窗口")
    parser.add_argument("--force", action="store_true", help="覆盖已有结果")
    args = parser.parse_args(argv)

    load_env_file()
    cases = [case for case in _default_cases()
             if args.only_matrix is None or case["matrix"] == args.only_matrix]
    if not cases:
        print("[real-v2] 没有匹配的实验矩阵。", flush=True)
        return 2
    first_config = load_config(str(CONFIG_DIR / f"{cases[0]['config']}.yaml"))
    key_env = (first_config.get("llm") or {}).get("api_key_env", "DEEPSEEK_API_KEY")
    if not os.environ.get(key_env):
        print(
            f"[real-v2] 未检测到 {key_env}：请在项目根目录 .env 中填写后再运行；本次未发起网络调用。",
            flush=True,
        )
        return 2

    completed = []
    for index, case in enumerate(cases):
        target = args.out / case["matrix"] / case["label"]
        if target.exists() and not args.force:
            print(f"[real-v2] skip existing {target}", flush=True)
            completed.append({"label": case["label"], "status": "skipped"})
            continue
        if target.exists():
            shutil.rmtree(target)
        print(f"[real-v2] run {case['matrix']}/{case['label']}", flush=True)
        overview = run_experiment(
            config_path=str(CONFIG_DIR / f"{case['config']}.yaml"),
            out_root=str(target),
            scheduler_kind=case["scheduler_kind"],
            selection_policy=case["selection_policy"],
            predictor_mode=case["predictor_mode"],
            repeats=1,
            seed=args.seed,
            do_analyze=True,
        )
        summary = json.loads((target / "summary.json").read_text(encoding="utf-8"))
        metrics = summary["combined"]["groups"]["all"]["metrics"]
        measured = _measured_prediction_error(target / "requests.csv")
        compact = {
            "label": case["label"],
            "matrix": case["matrix"],
            "overview": summary["combined"]["overview"],
            "response_ms": metrics["response_ms"],
            "queue_wait_ms": metrics["queue_wait_ms"],
            # 实测口径：预测值与真实测到的服务时间比较。真实后端没有可用的计划服务时间，
            # 计划口径只作为审计留档，不用于任何结论。
            "pred_abs_error_measured_ms": measured["mae"],
            "pred_bias_measured_ms": measured["bias"],
            "pred_abs_error_measured_p95_ms": measured["abs_p95"],
            "pred_abs_error_planned_ms": metrics["pred_abs_error_ms"],
            "llm": overview.get("llm"),
        }
        (target / "compact.json").write_text(
            json.dumps(compact, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        completed.append({
            "label": case["label"],
            "matrix": case["matrix"],
            "response_mean_ms": compact["response_ms"]["mean"],
            "response_p95_ms": compact["response_ms"]["p95"],
            "goodput_rps": compact["overview"]["goodput_rps"],
            "success_rate": compact["overview"]["success_rate"],
            "rate_429": compact["overview"]["rate_429"],
        })
        print(
            f"[real-v2] done {case['label']} response_mean={compact['response_ms']['mean']} "
            f"p95={compact['response_ms']['p95']} goodput={compact['overview']['goodput_rps']} "
            f"success={compact['overview']['success_rate']}",
            flush=True,
        )
        if index + 1 < len(cases) and args.cooldown > 0:
            print(f"[real-v2] cooldown {args.cooldown:.0f}s", flush=True)
            time.sleep(args.cooldown)
    (args.out / "real_v2_summary.json").write_text(
        json.dumps(completed, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
