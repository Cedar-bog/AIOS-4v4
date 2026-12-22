"""实验入口。

命令行示例：

    python -m benchmark.runner --config benchmark/configs/smoke.yaml --out results/smoke

一次运行包含：生成场景、安装探针、启动 FIFO 调度器、按场景发请求、停止调度器、
汇总指标。重复运行会写到 run_00、run_01 等子目录，共用同一份场景文件。
"""

import argparse
import json
import logging
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# litellm 导入时会联网拉价格表，离线/慢网环境下会卡几秒；实验不需要它。
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

from aios.llm_core.adapter import LLMAdapter
from aios.scheduler.bounded_scheduler import BoundedScheduler
from aios.scheduler.fifo_scheduler import FIFOScheduler
from aios.scheduler.policies import make_selection
from aios.syscall.syscall import create_syscall_executor
from aios.utils import probe

from .metrics import analyze
from .predictors import make_predictor
from .real_backend import (
    DEFAULT_API_BASE,
    DEFAULT_BACKEND,
    DEFAULT_MODEL,
    RealLLMAdapter,
)
from .mock_backend import MockLLMAdapter
from .scenario import generate, load_config, load_scenario
from .tracer import JsonlSink
from .workload import run_scenario


class _NullManager:
    """占位管理器。

    实验只发 LLM 请求，内存、存储、工具三条路径不会被调度器调用，
    传空实现可以避免初始化真实后端。
    """

    def address_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _quiet_logging() -> None:
    """把日志降到 WARNING，避免同步 I/O 污染时间戳。"""
    logging.getLogger().setLevel(logging.WARNING)
    for name in ("aios", "litellm", "httpx", "urllib3"):
        logging.getLogger(name).setLevel(logging.WARNING)


LLM_DEFAULTS: Dict[str, Any] = {
    "backend": "mock",  # mock | real
    "model": DEFAULT_MODEL,
    "llm_backend": DEFAULT_BACKEND,
    "api_base": DEFAULT_API_BASE,
    "api_key_env": "ZHIPUAI_API_KEY",
    "timeout": 120.0,
    "timeout_retries": 0,
    "temperature": None,  # None 表示不传，adapter 用默认值；mock 下等价于旧行为
    "thinking": "disabled",
}


def resolve_llm_options(
    config: Optional[Dict[str, Any]] = None, overrides: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """合并三层：默认值 < 配置文件的 llm: 块 < 命令行。"""
    merged = dict(LLM_DEFAULTS)
    if config and isinstance(config.get("llm"), dict):
        merged.update({k: v for k, v in config["llm"].items() if v is not None})
    if overrides:
        merged.update({k: v for k, v in overrides.items() if v is not None})
    return merged


def build_llm(options: Dict[str, Any], mock_model_name: str = "mock-model") -> LLMAdapter:
    """按选项构造 adapter。backend=mock 时与改动前完全一致。"""
    if options.get("backend", "mock") == "mock":
        return MockLLMAdapter(model_name=mock_model_name)
    return RealLLMAdapter(
        model=options["model"],
        backend=options["llm_backend"],
        api_base=options["api_base"],
        api_key_env=options["api_key_env"],
        timeout=float(options["timeout"]),
        temperature=0.0 if options.get("temperature") is None else float(options["temperature"]),
        thinking=options["thinking"],
        timeout_retries=int(options.get("timeout_retries", 0)),
    )


def _git_head() -> Optional[str]:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        return out.stdout.strip()
    except Exception:
        return None


def _apply_group_barrier(adapter: LLMAdapter) -> LLMAdapter:
    """把结果写回推迟到整批调用结束，复现原版 adapter 的组屏障行为。"""
    original_notify = adapter._notify_syscall
    original_execute = adapter.execute_llm_syscalls
    state: Dict[str, Any] = {"depth": 0, "pending": []}

    def notify(syscall: Any, response: Any, status: Optional[str] = None) -> None:
        if state["depth"] > 0:
            state["pending"].append((syscall, response, status))
        else:
            original_notify(syscall, response, status)

    def execute(llm_syscalls: List[Any]) -> Any:
        state["depth"] += 1
        if state["depth"] == 1:
            state["pending"] = []
        try:
            return original_execute(llm_syscalls)
        finally:
            state["depth"] -= 1
            if state["depth"] == 0:
                pending = state["pending"]
                state["pending"] = []
                for syscall, response, status in pending:
                    original_notify(syscall, response, status)

    adapter._notify_syscall = notify  # type: ignore[method-assign]
    adapter.execute_llm_syscalls = execute  # type: ignore[method-assign]
    return adapter


def build_scheduler(
    batch_interval: float,
    llm: LLMAdapter,
    max_concurrency: int = 4,
    selection: Optional[Any] = None,
    predictor: Optional[Any] = None,
    request_timeout: Optional[float] = None,
    scheduler_kind: str = "bounded",
) -> Any:
    from aios.hooks.stores._global import (
        global_llm_req_queue_get_message,
        global_memory_req_queue_get_message,
        global_storage_req_queue_get_message,
        global_tool_req_queue_get_message,
    )

    options = dict(
        llm=llm,
        memory_manager=_NullManager(),
        storage_manager=_NullManager(),
        tool_manager=_NullManager(),
        log_mode="silent",
        get_llm_syscall=global_llm_req_queue_get_message,
        get_memory_syscall=global_memory_req_queue_get_message,
        get_storage_syscall=global_storage_req_queue_get_message,
        get_tool_syscall=global_tool_req_queue_get_message,
        batch_interval=batch_interval,
    )
    if scheduler_kind == "bounded":
        return BoundedScheduler(
            **options,
            max_concurrency=max_concurrency,
            selection=selection,
            predictor=predictor,
            request_timeout=request_timeout,
        )
    if scheduler_kind == "batched":
        return FIFOScheduler(**options, max_batch_size=max_concurrency)
    if scheduler_kind in ("original", "notify"):
        return FIFOScheduler(**options)
    raise ValueError(f"未知的调度器类型: {scheduler_kind}")


def run_once(
    rows: List[Dict[str, Any]],
    out_dir: Path,
    batch_interval: float,
    model_name: str = "mock-model",
    max_concurrency: int = 4,
    selection_policy: str = "fifo",
    predictor_mode: str = "sliding",
    cold_start_ms: float = 500.0,
    predictor_window: int = 32,
    predictor_params: Optional[Dict[str, Any]] = None,
    selection_params: Optional[Dict[str, Any]] = None,
    request_timeout: Optional[float] = None,
    llm: Optional[LLMAdapter] = None,
    temperature: Optional[float] = None,
    scheduler_kind: str = "bounded",
) -> Dict[str, Any]:
    """用给定场景跑一次，把事件写到 out_dir/events.jsonl。"""
    _quiet_logging()

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    sink: Any = JsonlSink(str(out_dir / "events.jsonl"))
    if os.environ.get("BENCH_HIRES") == "1":
        from .hires import HighResSink

        sink = HighResSink(sink)
    probe.set_sink(sink)

    scheduler: Optional[Any] = None
    started_wall = time.time()
    error: Optional[str] = None
    summary: Dict[str, Any] = {}

    try:
        if llm is None:  # 默认仍是假后端，与改动前一致
            llm = MockLLMAdapter(model_name=model_name)
        predictor = make_predictor(
            predictor_mode,
            model_name=llm.llm_configs[0].name,
            cold_start_ms=cold_start_ms,
            window=predictor_window,
            params=predictor_params,
        )
        selection = (
            make_selection(selection_policy, predictor, selection_params)
            if scheduler_kind == "bounded"
            else None
        )
        if scheduler_kind == "original":
            llm = _apply_group_barrier(llm)
        scheduler = build_scheduler(
            batch_interval=batch_interval,
            llm=llm,
            max_concurrency=max_concurrency,
            selection=selection,
            predictor=predictor,
            request_timeout=request_timeout,
            scheduler_kind=scheduler_kind,
        )
        execute_request, _, _ = create_syscall_executor()

        scheduler.start()
        started_mono = time.monotonic()
        try:
            scenario_kwargs: Dict[str, Any] = {}
            if temperature is not None:
                scenario_kwargs["temperature"] = temperature
            summary = run_scenario(rows, execute_request, start_mono=started_mono, **scenario_kwargs)
        except BaseException as exc:  # 记录后继续收尾，保证调度器被停掉
            error = repr(exc)
            raise
        finally:
            scheduler.stop()
            summary.setdefault("wall_ms", (time.monotonic() - started_mono) * 1000.0)
    finally:
        probe.clear_sink()
        sink.close()

    meta = {
        "events": str(out_dir / "events.jsonl"),
        "event_count": sink.count,
        "batch_interval": batch_interval,
        "max_concurrency": max_concurrency,
        "scheduler_kind": scheduler_kind,
        "selection_policy": selection_policy,
        "predictor_mode": predictor_mode,
        "predictor_params": predictor_params or {},
        "selection_params": selection_params or {},
        "cold_start_ms": cold_start_ms,
        "predictor_window": predictor_window,
        "request_timeout": request_timeout,
        "model_name": llm.llm_configs[0].name if getattr(llm, "llm_configs", None) else model_name,
        "llm": llm.describe() if hasattr(llm, "describe") else {"backend": "mock", "model": model_name},
        "temperature": temperature,
        "git_head": _git_head(),
        "started_wall": started_wall,
        "summary": {
            key: value
            for key, value in summary.items()
            if key != "failures"
        },
        "error": error,
    }
    with open(out_dir / "run_meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    return meta


def run_experiment(
    config_path: Optional[str],
    out_root: str,
    batch_interval: Optional[float] = None,
    repeats: int = 1,
    model_name: str = "mock-model",
    max_concurrency: Optional[int] = None,
    selection_policy: Optional[str] = None,
    predictor_mode: Optional[str] = None,
    cold_start_ms: Optional[float] = None,
    predictor_window: Optional[int] = None,
    request_timeout: Optional[float] = None,
    do_analyze: bool = True,
    llm_options: Optional[Dict[str, Any]] = None,
    scheduler_kind: Optional[str] = None,
    seed: Optional[int] = None,
) -> Dict[str, Any]:
    """按配置跑整组实验，重复运行写到不同子目录。"""
    _quiet_logging()

    config = load_config(config_path)
    if seed is not None:
        config["seed"] = int(seed)
    out_root_path = Path(out_root)
    out_root_path.mkdir(parents=True, exist_ok=True)

    llm_opts = resolve_llm_options(config, llm_options)
    temperature = llm_opts.get("temperature")
    if llm_opts["backend"] == "mock" and temperature is None:
        temperature = None  # mock 下不传，保持旧行为

    if batch_interval is None:
        batch_interval = float(config.get("batch_interval", 0.1))

    if max_concurrency is None:
        max_concurrency = int(config.get("max_concurrency", 4))

    if selection_policy is None:
        selection_policy = str(config.get("selection_policy", "fifo"))

    if predictor_mode is None:
        predictor_mode = str(config.get("predictor_mode", "sliding"))

    if cold_start_ms is None:
        cold_start_ms = float(config.get("cold_start_ms", 500.0))

    if predictor_window is None:
        predictor_window = int(config.get("predictor_window", 32))

    if request_timeout is None:
        configured_timeout = config.get("request_timeout")
        request_timeout = float(configured_timeout) if configured_timeout else None

    if scheduler_kind is None:
        scheduler_kind = str(config.get("scheduler", "bounded"))

    scenario_path = out_root_path / "scenario.jsonl"
    rows = generate(config, str(scenario_path))
    # 后面的重复运行复用同一份场景，保证每个请求的服务时间一致。
    rows = load_scenario(str(scenario_path))

    overview = {
        "config_path": config_path,
        "config": config,
        "batch_interval": batch_interval,
        "max_concurrency": max_concurrency,
        "scheduler_kind": scheduler_kind,
        "selection_policy": selection_policy,
        "predictor_mode": predictor_mode,
        "cold_start_ms": cold_start_ms,
        "predictor_window": predictor_window,
        "request_timeout": request_timeout,
        "llm": {k: v for k, v in llm_opts.items() if k != "api_key"},
        "scenario": str(scenario_path),
        "requests": len(rows),
        "tasks": config.get("num_tasks"),
        "runs": [],
    }

    for index in range(repeats):
        run_dir = out_root_path / f"run_{index:02d}"
        meta = run_once(
            rows=rows,
            out_dir=run_dir,
            batch_interval=batch_interval,
            model_name=model_name,
            max_concurrency=max_concurrency,
            selection_policy=selection_policy,
            predictor_mode=predictor_mode,
            cold_start_ms=cold_start_ms,
            predictor_window=predictor_window,
            request_timeout=request_timeout,
            llm=build_llm(llm_opts, model_name),
            temperature=temperature,
            scheduler_kind=scheduler_kind,
        )
        overview["runs"].append(meta)
        print(
            f"[bench] run {index + 1}/{repeats} "
            f"events={meta['event_count']} "
            f"delivered={meta['summary'].get('delivered')}/"
            f"{meta['summary'].get('requests')} "
            f"wall={meta['summary'].get('wall_ms', 0) / 1000:.2f}s"
        )

    with open(out_root_path / "experiment.json", "w", encoding="utf-8") as fh:
        json.dump(overview, fh, ensure_ascii=False, indent=2)

    if do_analyze:
        analyze(str(out_root_path))

    return overview


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="运行 AIOS 调度对比实验")
    parser.add_argument("--config", required=True, help="场景配置 YAML 路径")
    parser.add_argument("--out", required=True, help="输出目录")
    parser.add_argument("--batch-interval", type=float, default=None, help="调度器批次间隔，秒")
    parser.add_argument("--max-concurrency", type=int, default=None, help="并发上限，默认读配置")
    parser.add_argument("--selection-policy", default=None, help="选择策略：fifo、shortest、hrrn")
    parser.add_argument("--predictor-mode", default=None, help="估计器：sliding、constant、oracle")
    parser.add_argument("--cold-start-ms", type=float, default=None, help="耗时估计冷启动值，毫秒")
    parser.add_argument("--predictor-window", type=int, default=None, help="滑动均值窗口")
    parser.add_argument("--request-timeout", type=float, default=None, help="请求超时，秒")
    parser.add_argument("--repeats", type=int, default=1, help="重复次数")
    parser.add_argument("--model-name", default="mock-model", help="假后端模型名")
    parser.add_argument("--no-analyze", action="store_true", help="只跑实验，不做汇总")
    parser.add_argument("--backend", choices=["mock", "real"], default=None, help="mock=假后端（默认），real=真实 API")
    parser.add_argument("--llm-model", default=None, help="真实模型名，如 glm-5.3-flash")
    parser.add_argument("--llm-backend", default=None, help="litellm 提供商前缀，默认 openai")
    parser.add_argument("--api-base", default=None, help="OpenAI 兼容端点")
    parser.add_argument("--api-key-env", default=None, help="存放 key 的环境变量名")
    parser.add_argument("--llm-timeout", type=float, default=None, help="单次调用超时，秒")
    parser.add_argument("--temperature", type=float, default=None, help="采样温度")
    parser.add_argument("--thinking", choices=["disabled", "enabled"], default=None, help="GLM 思考模式")
    parser.add_argument("--scheduler", choices=["bounded", "batched", "original", "notify"], default=None, help="调度器类型")
    parser.add_argument("--seed", type=int, default=None, help="覆盖场景随机种子")
    args = parser.parse_args(argv)

    run_experiment(
        config_path=args.config,
        out_root=args.out,
        batch_interval=args.batch_interval,
        repeats=args.repeats,
        model_name=args.model_name,
        max_concurrency=args.max_concurrency,
        selection_policy=args.selection_policy,
        predictor_mode=args.predictor_mode,
        cold_start_ms=args.cold_start_ms,
        predictor_window=args.predictor_window,
        request_timeout=args.request_timeout,
        do_analyze=not args.no_analyze,
        scheduler_kind=args.scheduler,
        seed=args.seed,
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
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
