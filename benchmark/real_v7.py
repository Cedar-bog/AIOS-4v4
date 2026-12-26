"""E7：档位信息消融的真实 API 端到端复现。

E6 在离线重放里把 `max_tokens` 从估计器可见的信息中拿掉，结论是策略收益完全消失。
E7 用一次真实运行补上 E6 的两条缺口：重放器不等于线上调度器，以及重放里的标定系数
仍然来自"档位可见"的那批观测。

场景**不重新生成**：直接读入 v3 已冻结的 `scenario.jsonl`，逐行只把 `max_tokens`
改成常数（配置里的 `tier_override`），其余字段逐位不变。原因是 v3 用
`output.cap_mode: resample`，档位会改变每个任务消耗的随机数个数，进而改变后续任务的
`prompt_tokens`；重新生成得到的就不是"同一批请求"了。写盘前逐字段核对，并记录
源场景与改后场景的 SHA-256。

条件：fifo / hrrn+sliding / hrrn+calibrated；标定系数沿用 v3 的来源
（`docs-4v4/results-v2/real` 五个条件的 200 条冻结观测），不用 v7 自己的观测重标定。

密钥仍只从环境变量/.env 读取；未填写时直接退出，不发起任何网络调用。
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .metrics import analyze
from .predictors import fit_calibration
from .real_backend import load_env_file
from .real_estimator_check import CONDITION_DIRS, _load_condition
from .real_v3 import _class_metrics, _measured_error, _verify
from .runner import build_llm, resolve_llm_options, run_once
from .scenario import load_config

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/real-v7")
V3_ROOT = Path("docs-4v4/results-v2/real-v3")
CALIBRATION_ROOT = Path("docs-4v4/results-v2/real")
DEFAULT_CONFIG = "v7_real_flat_tier"

CONDITIONS = [
    {"label": "fifo", "policy": "fifo", "predictor_mode": "global_mean", "use_calibration": False},
    {"label": "hrrn_sliding", "policy": "hrrn", "predictor_mode": "sliding", "use_calibration": False},
    {"label": "hrrn_calibrated", "policy": "hrrn", "predictor_mode": "calibrated", "use_calibration": True},
]

PATCHED_FIELDS = ("max_tokens",)


def load_source_scenario(seed: int) -> List[Dict[str, Any]]:
    path = V3_ROOT / f"seed{seed}" / "fifo" / "scenario.jsonl"
    if not path.exists():
        raise FileNotFoundError(
            f"缺少 v3 场景 {path}；E7 必须在 real_v3 跑完之后运行。"
        )
    rows: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        raise ValueError(f"{path} 为空")
    return rows


def flatten_tier(rows: List[Dict[str, Any]], tier: int) -> List[Dict[str, Any]]:
    """只改 max_tokens，其余字段逐位不变；改动后逐字段核对。"""
    patched: List[Dict[str, Any]] = []
    for row in rows:
        new_row = dict(row)
        new_row["max_tokens"] = int(tier)
        patched.append(new_row)

    for original, updated in zip(rows, patched):
        if original["request_id"] != updated["request_id"]:
            raise AssertionError("行顺序在改写后发生了变化")
        for key in sorted(set(original) | set(updated)):
            if key in PATCHED_FIELDS:
                continue
            if original.get(key) != updated.get(key):
                raise AssertionError(
                    f"{original['request_id']}/{key} 在改写后被改动："
                    f"{original.get(key)!r} -> {updated.get(key)!r}"
                )
    return patched


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
    tier = int(base_config.get("tier_override", 1600))
    key_env = (base_config.get("llm") or {}).get("api_key_env", "DEEPSEEK_API_KEY")
    load_env_file()
    if not os.environ.get(key_env):
        print(
            f"[real-v7] 未检测到 {key_env}：请在项目根目录 .env 中填写后再运行；本次未发起网络调用。",
            flush=True,
        )
        return 2

    calibration_rows = [
        row for name in CONDITION_DIRS for row in _load_condition(CALIBRATION_ROOT, name)
    ]
    calibration = fit_calibration(calibration_rows, service_field="service_ms")
    print(
        f"[real-v7] 标定样本 {calibration['samples']} 条，"
        f"斜率 {calibration['slope']:.4f} ms/token，"
        f"截距 { {key: round(value, 1) for key, value in sorted(calibration['intercepts'].items())} }",
        flush=True,
    )

    llm_options = resolve_llm_options(base_config)
    temperature = llm_options.get("temperature")
    selected = [item for item in CONDITIONS if item["label"] in args.conditions]
    if not selected:
        print("[real-v7] 没有匹配的条件。", flush=True)
        return 2

    provenance: Dict[str, Any] = {}
    completed: List[Dict[str, Any]] = []
    jobs = [(seed, item) for seed in args.seeds for item in selected]
    for index, (seed, item) in enumerate(jobs):
        target = args.out / f"seed{seed}" / item["label"]
        source_path = V3_ROOT / f"seed{seed}" / "fifo" / "scenario.jsonl"
        if target.exists() and not args.force:
            print(f"[real-v7] skip existing {target}", flush=True)
            completed.append({"seed": seed, "label": item["label"], "status": "skipped"})
            continue
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

        source_rows = load_source_scenario(seed)
        rows = flatten_tier(source_rows, tier)
        scenario_path = target / "scenario.jsonl"
        with scenario_path.open("w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")

        provenance[f"seed{seed}"] = {
            "source_scenario": str(source_path),
            "source_sha256": _sha256(source_path),
            "patched_scenario": str(scenario_path),
            "patched_sha256": _sha256(scenario_path),
            "patched_fields": list(PATCHED_FIELDS),
            "tier_override": tier,
            "rows": len(rows),
            "max_tokens_before": sorted({int(row["max_tokens"]) for row in source_rows}),
            "max_tokens_after": sorted({int(row["max_tokens"]) for row in rows}),
        }

        predictor_params = {"calibration": calibration} if item["use_calibration"] else {}
        print(f"[real-v7] run seed{seed}/{item['label']}", flush=True)
        run_once(
            rows=rows,
            out_dir=target,
            batch_interval=float(base_config.get("batch_interval", 0.1)),
            max_concurrency=int(base_config.get("max_concurrency", 1)),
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
            "tier_override": tier,
            "overview": overview,
            "response_ms": metrics["response_ms"],
            "queue_wait_ms": metrics["queue_wait_ms"],
            "pred_abs_error_measured_ms": _measured_error(target / "requests.csv"),
            "class_metrics": _class_metrics(summary),
            "verification": _verify(target, summary),
            "llm": resolve_llm_options(base_config),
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
            f"[real-v7] done seed{seed}/{item['label']} "
            f"response_mean={metrics['response_ms']['mean']} "
            f"p95={metrics['response_ms']['p95']} "
            f"pred_mae={compact['pred_abs_error_measured_ms']['mae']} "
            f"clean={compact['verification']['clean']}",
            flush=True,
        )
        if index + 1 < len(jobs) and args.cooldown > 0:
            print(f"[real-v7] cooldown {args.cooldown:.0f}s", flush=True)
            time.sleep(args.cooldown)

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "real_v7_summary.json").write_text(
        json.dumps(
            {
                "config": args.config,
                "tier_override": tier,
                "scenario_provenance": provenance,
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
