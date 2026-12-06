"""多轮 A/B 实验驱动。

在两个 worktree 上交替运行同一份场景，避免机器状态随时间漂移影响结论。
必须串行执行，不能并行，否则两边会抢 CPU。

示例：

    python -m benchmark.ab \
        --baseline-dir ../aios-baseline \
        --opt-dir ../aios-optimized \
        --config benchmark/configs/mixed.yaml \
        --rounds 3 \
        --out results/ab-mixed
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from .compare import compare, format_table
from .metrics import analyze

_LLM_FLAGS = {
    "backend": "--backend",
    "model": "--llm-model",
    "llm_backend": "--llm-backend",
    "api_base": "--api-base",
    "api_key_env": "--api-key-env",
    "timeout": "--llm-timeout",
    "temperature": "--temperature",
    "thinking": "--thinking",
}


def _extra_args(
    llm_options: Optional[Dict[str, Any]] = None,
    selection_policy: Optional[str] = None,
    max_concurrency: Optional[int] = None,
    request_timeout: Optional[float] = None,
) -> List[str]:
    """把可选参数转成 benchmark.runner 的命令行片段。"""
    args: List[str] = []
    for key, flag in _LLM_FLAGS.items():
        value = (llm_options or {}).get(key)
        if value is not None:
            args += [flag, str(value)]
    if selection_policy:
        args += ["--selection-policy", selection_policy]
    if max_concurrency is not None:
        args += ["--max-concurrency", str(max_concurrency)]
    if request_timeout is not None:
        args += ["--request-timeout", str(request_timeout)]
    return args


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _git_rev(workdir: Path) -> Optional[str]:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(workdir),
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()
    except Exception:
        return None


def _run_side(
    workdir: Path,
    config: str,
    out_dir: Path,
    batch_interval: float,
    model_name: str,
    extra_args: Optional[List[str]] = None,
) -> None:
    cmd = [
        sys.executable,
        "-m",
        "benchmark.runner",
        "--config",
        config,
        "--out",
        str(out_dir),
        "--batch-interval",
        str(batch_interval),
        "--model-name",
        model_name,
        "--repeats",
        "1",
        "--no-analyze",
    ] + list(extra_args or [])
    subprocess.run(cmd, cwd=str(workdir), check=True)


def _collect(round_dirs: List[Path], dest: Path) -> None:
    """把多轮的 run_00/events.jsonl 合成一个可分析的目录。"""
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    scenarios = [round_dir / "scenario.jsonl" for round_dir in round_dirs]
    hashes = {_sha256(path) for path in scenarios}
    if len(hashes) != 1:
        raise RuntimeError("各轮场景文件不一致，检查配置和种子")

    shutil.copy(scenarios[0], dest / "scenario.jsonl")
    for index, round_dir in enumerate(round_dirs):
        run_dir = dest / f"run_{index:02d}"
        run_dir.mkdir()
        shutil.copy(round_dir / "run_00" / "events.jsonl", run_dir / "events.jsonl")

    analyze(str(dest))


def run_ab(
    baseline_dir: str,
    opt_dir: str,
    config: str,
    rounds: int,
    out_dir: str,
    batch_interval: float,
    model_name: str = "mock-model",
    llm_options: Optional[Dict[str, Any]] = None,
    base_selection_policy: Optional[str] = None,
    opt_selection_policy: Optional[str] = None,
    max_concurrency: Optional[int] = None,
    request_timeout: Optional[float] = None,
    sleep_between_rounds: float = 0.0,
) -> Dict[str, Any]:
    baseline = Path(baseline_dir).resolve()
    optimized = Path(opt_dir).resolve()
    out = Path(out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)

    common = _extra_args(llm_options, None, max_concurrency, request_timeout)
    base_args = common + _extra_args(None, base_selection_policy, None, None)
    opt_args = common + _extra_args(None, opt_selection_policy, None, None)
    # 两个 worktree 可能是同一分支的不同策略，此时交替运行仍有意义。
    baseline_rounds: List[Path] = []
    opt_rounds: List[Path] = []

    for index in range(rounds):
        baseline_out = out / f"baseline_round_{index:02d}"
        opt_out = out / f"opt_round_{index:02d}"
        baseline_rounds.append(baseline_out)
        opt_rounds.append(opt_out)

        if index > 0 and sleep_between_rounds > 0:
            time.sleep(sleep_between_rounds)

        # 交替顺序，抵消运行先后带来的系统状态差异。
        if index % 2 == 0:
            print(f"[ab] 第 {index + 1} 轮：基线 -> 优化")
            _run_side(baseline, config, baseline_out, batch_interval, model_name, base_args)
            _run_side(optimized, config, opt_out, batch_interval, model_name, opt_args)
        else:
            print(f"[ab] 第 {index + 1} 轮：优化 -> 基线")
            _run_side(optimized, config, opt_out, batch_interval, model_name, opt_args)
            _run_side(baseline, config, baseline_out, batch_interval, model_name, base_args)

    baseline_result = out / "baseline"
    opt_result = out / "optimized"
    _collect(baseline_rounds, baseline_result)
    _collect(opt_rounds, opt_result)

    summary = compare(str(baseline_result), str(opt_result), str(out))

    meta = {
        "baseline_dir": str(baseline),
        "opt_dir": str(optimized),
        "baseline_rev": _git_rev(baseline),
        "opt_rev": _git_rev(optimized),
        "config": config,
        "rounds": rounds,
        "batch_interval": batch_interval,
        "model_name": model_name,
        "llm": llm_options,
        "base_selection_policy": base_selection_policy,
        "opt_selection_policy": opt_selection_policy,
        "max_concurrency": max_concurrency,
        "request_timeout": request_timeout,
        "paired_requests": summary["paired_requests"],
    }
    with open(out / "ab_meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)

    print()
    print(format_table(summary, "all"))
    return summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="交替运行基线分支和优化分支")
    parser.add_argument("--baseline-dir", required=True, help="基线 worktree 目录")
    parser.add_argument("--opt-dir", required=True, help="优化 worktree 目录")
    parser.add_argument("--config", required=True, help="场景配置，相对路径会按各自 worktree 解析")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--out", required=True, help="输出目录")
    parser.add_argument("--batch-interval", type=float, default=0.1)
    parser.add_argument("--model-name", default="mock-model")
    parser.add_argument("--backend", choices=["mock", "real"], default=None)
    parser.add_argument("--llm-model", default=None)
    parser.add_argument("--llm-backend", default=None)
    parser.add_argument("--api-base", default=None)
    parser.add_argument("--api-key-env", default=None)
    parser.add_argument("--llm-timeout", type=float, default=None)
    parser.add_argument("--temperature", type=float, default=None)
    parser.add_argument("--thinking", choices=["disabled", "enabled"], default=None)
    parser.add_argument("--base-selection-policy", default=None, help="基线侧选择策略，不传则用配置")
    parser.add_argument("--opt-selection-policy", default=None, help="优化侧选择策略，不传则用配置")
    parser.add_argument("--max-concurrency", type=int, default=None)
    parser.add_argument("--request-timeout", type=float, default=None)
    parser.add_argument("--sleep-between-rounds", type=float, default=0.0, help="轮间休眠秒数，真实 API 建议给")
    args = parser.parse_args(argv)

    run_ab(
        baseline_dir=args.baseline_dir,
        opt_dir=args.opt_dir,
        config=args.config,
        rounds=args.rounds,
        out_dir=args.out,
        batch_interval=args.batch_interval,
        model_name=args.model_name,
        llm_options={
            "backend": args.backend,
            "model": args.llm_model,
            "llm_backend": args.llm_backend,
            "api_base": args.api_base,
            "api_key_env": args.api_key_env,
            "timeout": args.llm_timeout,
            "temperature": args.temperature,
            "thinking": args.thinking,
        },
        base_selection_policy=args.base_selection_policy,
        opt_selection_policy=args.opt_selection_policy,
        max_concurrency=args.max_concurrency,
        request_timeout=args.request_timeout,
        sleep_between_rounds=args.sleep_between_rounds,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
