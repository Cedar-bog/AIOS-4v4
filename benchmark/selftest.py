"""测量环境自检。

运行方式：

    python -m benchmark.selftest

检查项目：
1. 场景生成可复现，服务时间和参数一致。
2. 单请求的七个时间点齐全且单调递增。
3. 同批请求体现出队头阻塞，原版没有并发上限。
4. 多步任务的每一步都能送达。
5. 错误和超时请求的归属正确，每个请求只通知一次。
6. 指标之间的关系合理。
"""

import json
import shutil
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional

from aios.scheduler.policies import (
    fifo,
    make_aging_shortest,
    make_hrrn,
    make_mlfq_shortest,
    make_shortest_first,
)

from .metrics import analyze
from .runner import run_once
from .scenario import DEFAULTS, _deep_merge, generate

REQUIRED_EVENTS = ["arrive", "enqueue", "batch", "exec_start", "backend_done", "notify", "return"]


def _config(overrides: Dict[str, Any]) -> Dict[str, Any]:
    return _deep_merge(DEFAULTS, overrides)


def _run(root: Path, config: Dict[str, Any], batch_interval: float, rows: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    root.mkdir(parents=True, exist_ok=True)
    if rows is None:
        rows = generate(config, str(root / "scenario.jsonl"))
    else:
        with open(root / "scenario.jsonl", "w", encoding="utf-8") as fh:
            for row in rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    run_once(
        rows,
        root / "run_00",
        batch_interval=batch_interval,
        max_concurrency=int(config.get("max_concurrency", 4)),
        request_timeout=(
            float(config["request_timeout"]) if config.get("request_timeout") else None
        ),
    )
    return analyze(str(root))


def _events_by_request(path: Path) -> Dict[str, Dict[str, List[float]]]:
    events: Dict[str, Dict[str, List[float]]] = {}
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            record = json.loads(line)
            request_id = record.get("bench_request_id")
            if request_id:
                events.setdefault(request_id, {}).setdefault(record["event"], []).append(record["ts"])
    return events


def check_scenario() -> None:
    config = _config({"seed": 99, "num_tasks": 30})
    first = generate(config)
    second = generate(config)
    assert first == second, "同一配置两次生成结果不一致"

    model = config["model"]
    for row in first:
        if row["fault"] == "slow":
            continue
        expected = (
            model["base_ms"]
            + model["prefill_ms_per_token"] * row["prompt_tokens"]
            + model["decode_ms_per_token"] * row["output_tokens"]
        )
        ratio = row["service_ms"] / expected
        assert 0.5 <= ratio <= 2.0, f"服务时间和参数偏差过大: {row}"

    print("PASS 场景生成可复现")


def check_scenario_v2() -> None:
    config = _config(
        {
            "seed": 17,
            "num_tasks": 120,
            "max_concurrency": 8,
            "arrival": {"pattern": "poisson", "utilization": 0.85},
            "prompt": {
                "distribution": "lognormal",
                "median_tokens": 300,
                "sigma": 0.8,
                "tokens_min": 50,
                "tokens_max": 4000,
            },
            "output": {
                "median_tokens": 40,
                "sigma": 0.9,
                "min_tokens": 1,
                "cap_mode": "resample",
            },
            "max_tokens": 512,
            "max_tokens_tiers": [
                {"max_tokens": 32, "ratio": 0.30},
                {"max_tokens": 128, "ratio": 0.35},
                {"max_tokens": 512, "ratio": 0.35},
            ],
        }
    )
    first = generate(config)
    second = generate(config)
    assert first == second, "v2 连续负载两次生成结果不一致"

    tiers = {row["max_tokens"] for row in first}
    assert tiers == {32, 128, 512}, f"档位取值异常: {tiers}"
    assert all(50 <= row["prompt_tokens"] <= 4000 for row in first), "lognormal 输入长度超出边界"
    assert all(1 <= row["output_tokens"] <= row["max_tokens"] for row in first), "输出长度应落在 [1, max_tokens]"
    services = [row["service_ms"] for row in first]
    assert len(set(services)) >= 100, "连续长尾服务时间不应堆在少数固定值"
    assert len(set(services)) / len(services) > 0.8, "服务时间应接近连续分布"
    mean_service = sum(services) / len(services)
    variance = sum((value - mean_service) ** 2 for value in services) / len(services)
    assert (variance ** 0.5) / mean_service > 0.4, "长尾负载的变异系数应明显大于零"
    offsets = sorted(
        row["arrival_offset_ms"] for row in first if row["step_index"] == 0
    )
    assert all(value is not None for value in offsets), "利用率模式应回填到达时间"
    assert offsets[-1] > offsets[0], "到达时间应有跨度"
    expected_gap_ms = mean_service / (0.85 * 8)
    observed_gap_ms = (offsets[-1] - offsets[0]) / (len(offsets) - 1)
    assert 0.6 * expected_gap_ms <= observed_gap_ms <= 1.4 * expected_gap_ms, (
        f"目标利用率换算的到达率偏差过大: expected_gap={expected_gap_ms:.1f} observed={observed_gap_ms:.1f}"
    )

    print("PASS v2 连续长尾场景生成")


def check_single_request(root: Path) -> None:
    config = _config({"seed": 1, "num_tasks": 1, "arrival": {"pattern": "all_at_once"}})
    _run(root, config, batch_interval=0.05)

    events = _events_by_request(root / "run_00" / "events.jsonl")
    assert len(events) == 1, "请求数量不对"
    entry = next(iter(events.values()))
    for name in REQUIRED_EVENTS:
        assert name in entry, f"缺少事件 {name}"
        assert len(entry[name]) == 1, f"事件 {name} 出现 {len(entry[name])} 次"

    order = [entry[name][0] for name in REQUIRED_EVENTS]
    assert order == sorted(order), "时间点不是单调递增"

    print("PASS 单请求时间点完整")


def check_batch_blocking(root: Path) -> None:
    config = _config(
        {
            "seed": 3,
            "num_tasks": 12,
            "max_concurrency": 4,
            "arrival": {"pattern": "all_at_once"},
            "output": {"median_tokens": 80, "sigma": 1.0},
            "model": {"decode_ms_per_token": 10.0},
        }
    )
    summary = _run(root, config, batch_interval=0.1)
    overview = summary["combined"]["overview"]
    metrics = summary["combined"]["groups"]["all"]["metrics"]

    assert overview["delivered"] == 12, "请求应全部送达"
    assert overview["peak_concurrency"] <= 4, "峰值并发不应超过上限"
    assert overview["peak_concurrency"] >= 2, "并发上限内应当有并行执行"
    assert metrics["notify_lag_ms"]["p90"] < 50.0, "结果应在完成后立即写回"

    print("PASS 并发上限和及时返回")


def check_multi_step(root: Path) -> None:
    config = _config(
        {
            "seed": 5,
            "num_tasks": 5,
            "steps": {"min": 3, "max": 3, "gap_ms": 50.0},
            "arrival": {"pattern": "all_at_once"},
        }
    )
    summary = _run(root, config, batch_interval=0.1)
    tasks = summary["combined"]["groups"]["tasks"]

    assert summary["combined"]["overview"]["requests"] == 15, "多步任务请求数应为 5 x 3"
    assert summary["combined"]["overview"]["delivered"] == 15, "多步任务应全部送达"
    assert tasks["delivered_all_steps"] == 5, "应有三步都完成的任务数等于 5"

    print("PASS 多步任务")


def check_faults(root: Path) -> None:
    config = _config(
        {
            "seed": 7,
            "num_tasks": 12,
            "arrival": {"pattern": "all_at_once"},
            "faults": {"error_rate": 0.0, "timeout_rate": 0.0, "slow_rate": 0.0},
        }
    )
    rows = generate(config, str(root / "scenario.jsonl"))
    pattern = ["ok"] * 4 + ["error"] * 4 + ["timeout"] * 4
    for row, fault in zip(rows, pattern):
        row["fault"] = fault

    # 故障注入会按预期打印错误堆栈，这里临时关掉日志，避免自检输出混乱。
    import logging

    logging.disable(logging.CRITICAL)
    try:
        summary = _run(root, config, batch_interval=0.1, rows=rows)
    finally:
        logging.disable(logging.NOTSET)
    overview = summary["combined"]["overview"]
    assert overview["delivered"] == 12, "故障请求也应正常返回结果"
    assert overview["notify_missing"] == 0, "不应有请求缺少通知"
    assert overview["notify_duplicate"] == 0, "不应有请求被通知多次"

    import csv

    with open(root / "requests.csv", "r", encoding="utf-8") as fh:
        records = list(csv.DictReader(fh))

    by_fault = {record["fault"]: record["status_code"] for record in records}
    assert by_fault["error"] == "500", "错误请求应返回 500"
    assert by_fault["timeout"] == "408", "超时请求应返回 408"

    print("PASS 故障请求归属和通知次数")


def check_metrics(root: Path) -> None:
    summary = _run(root, _config({"seed": 11, "num_tasks": 20}), batch_interval=0.1)
    metrics = summary["combined"]["groups"]["all"]["metrics"]

    assert metrics["response_ms"]["n"] == 20
    # 结构性性质而非测量证据：打点按节拍向下取整且 t_arrive <= t_exec_start、t_backend_done <= t_return，
    # 因此实测响应恒不小于实测服务，这两条断言永远不会失败（见 AUDIT_v2.md §J7）。
    assert metrics["response_ms"]["median"] >= metrics["service_ms"]["median"], "结构性性质：响应中位数不小于服务中位数"
    assert metrics["slowdown"]["max"] >= 1.0, "结构性性质：放大倍数不小于 1"
    assert metrics["notify_lag_ms"]["max"] >= 0.0
    assert metrics["queue_wait_ms"]["n"] == 20, "应输出排队时间统计"
    overview = summary["combined"]["overview"]
    for name in (
        "goodput_rps", "success_rate", "jain_slowdown", "jain_response",
        "long_p99_queue_wait_ms", "long_max_queue_wait_ms",
    ):
        assert name in overview, f"overview 缺少 v2 指标 {name}"
    assert 0.0 < (overview["jain_slowdown"] or 0.0) <= 1.0, "Jain 指数应在 (0, 1]"

    print("PASS 指标关系合理")


class _FakePredictor:
    """按对象返回固定预测值，用于选择规则的单元检查。"""

    def __init__(self, values: Dict[int, float]) -> None:
        self.values = values

    def predict(self, syscall: Any) -> float:
        return self.values[id(syscall)]


def _fake_syscall(wait_seconds: float) -> Any:
    query = SimpleNamespace(messages=[{"role": "user", "content": "x"}], max_new_tokens=128)
    return SimpleNamespace(query=query, created_time=time.time() - wait_seconds)


def check_policies() -> None:
    short_new = _fake_syscall(wait_seconds=0.0)
    long_waited = _fake_syscall(wait_seconds=10.0)
    waiting = [long_waited, short_new]

    predictor = _FakePredictor({id(long_waited): 1000.0, id(short_new): 100.0})

    assert fifo(waiting, time.monotonic()) == 0, "FIFO 应取最早到达的请求"
    assert make_shortest_first(predictor)(waiting, time.monotonic()) == 1, "短请求优先应取预计最短的请求"
    # 长请求等待 10 秒、预计 1 秒，响应比约 11；短请求刚到，响应比约 1。
    assert make_hrrn(predictor)(waiting, time.monotonic()) == 0, "响应比应偏向已等待的请求"

    # 短请求等待 20 秒后，响应比约 201，应超过长请求。
    later = time.time() + 20.0
    original_time = time.time
    try:
        time.time = lambda: later  # type: ignore[assignment]
        assert make_hrrn(predictor)(waiting, time.monotonic()) == 1, "等待足够久后应轮到短请求"
    finally:
        time.time = original_time  # type: ignore[assignment]

    # aging 与 MLFQ 使用调度器写入的单调入队时间。
    clock = 100.0
    old_long = SimpleNamespace(created_time=0.0, _scheduler_enqueue_monotonic=clock - 6.0)
    new_short = SimpleNamespace(created_time=0.0, _scheduler_enqueue_monotonic=clock)
    waiting_v2 = [old_long, new_short]
    predictor_v2 = _FakePredictor({id(old_long): 1000.0, id(new_short): 100.0})
    assert make_aging_shortest(predictor_v2, max_wait_seconds=5.0)(waiting_v2, clock) == 0, "超过等待阈值的请求应被 aging 提前"
    assert make_aging_shortest(predictor_v2, max_wait_seconds=10.0)(waiting_v2, clock) == 1, "未超过阈值时 aging 仍应优先短请求"
    assert make_mlfq_shortest(predictor_v2, max_wait_seconds=5.0, aging_steps=4)(waiting_v2, clock) == 0, "等待最久的请求应升到最高级"
    recent_long = SimpleNamespace(created_time=0.0, _scheduler_enqueue_monotonic=clock - 0.5)
    waiting_recent = [recent_long, new_short]
    predictor_recent = _FakePredictor({id(recent_long): 1000.0, id(new_short): 100.0})
    assert make_mlfq_shortest(predictor_recent)(waiting_recent, clock) == 1, "同一级内应按预计耗时从短到长"
    aged_mid = SimpleNamespace(created_time=0.0, _scheduler_enqueue_monotonic=clock - 1.3)
    waiting_mid = [aged_mid, new_short]
    predictor_mid = _FakePredictor({id(aged_mid): 1000.0, id(new_short): 100.0})
    assert make_mlfq_shortest(predictor_mid)(waiting_mid, clock) == 0, "更高等待级别应优先于预计耗时"

    print("PASS 选择规则")


def check_timeout(root: Path) -> None:
    config = _config(
        {
            "seed": 4,
            "num_tasks": 1,
            "max_concurrency": 1,
            "arrival": {"pattern": "all_at_once"},
            "request_timeout": 0.2,
        }
    )
    rows = generate(config, str(root / "scenario.jsonl"))
    rows[0]["service_ms"] = 1000.0
    summary = _run(root, config, batch_interval=0.1, rows=rows)

    import csv

    with open(root / "requests.csv", "r", encoding="utf-8") as fh:
        record = next(csv.DictReader(fh))

    response = float(record["response_ms"])
    assert record["delivered"] == "True", "超时请求也应通知调用方"
    assert record["status_code"] == "408", "超时应返回 408"
    assert 150.0 <= response <= 700.0, f"超时通知时间异常: {response}"
    assert float(record["notify_lag_ms"]) < 0, "超时通知应早于后端返回"
    assert float(record["service_ms"]) >= 900.0, "后端调用应继续跑到实际结束"

    print("PASS 超时通知和名额占用")


def check_cap_with_faults(root: Path) -> None:
    config = _config(
        {
            "seed": 7,
            "num_tasks": 12,
            "max_concurrency": 4,
            "arrival": {"pattern": "all_at_once"},
        }
    )
    rows = generate(config, str(root / "scenario.jsonl"))
    pattern = ["ok"] * 4 + ["error"] * 4 + ["timeout"] * 4
    for row, fault in zip(rows, pattern):
        row["fault"] = fault

    import logging

    logging.disable(logging.CRITICAL)
    try:
        summary = _run(root, config, batch_interval=0.1, rows=rows)
    finally:
        logging.disable(logging.NOTSET)

    overview = summary["combined"]["overview"]
    assert overview["delivered"] == 12, "故障请求也应送达"
    assert overview["peak_concurrency"] <= 4, "故障期间并发不应超过上限"
    assert overview["notify_missing"] == 0
    assert overview["notify_duplicate"] == 0

    print("PASS 故障下的并发上限")


def check_baseline_modes(root: Path) -> None:
    """消融模式：原版组屏障/及时通知/有界批次/持续补位。"""
    config = _config(
        {
            "seed": 21,
            "num_tasks": 6,
            "max_concurrency": 2,
            "arrival": {"pattern": "all_at_once"},
            "faults": {"error_rate": 0.0, "timeout_rate": 0.0, "slow_rate": 0.0},
        }
    )
    scenario_rows = generate(config, str(root / "scenario.jsonl"))
    fixed = [100.0, 600.0, 100.0, 600.0, 100.0, 600.0]
    for row, service in zip(scenario_rows, fixed):
        row["service_ms"] = service

    results: Dict[str, Dict[str, Any]] = {}
    for kind in ("original", "notify", "batched", "bounded"):
        run_root = root / kind
        run_root.mkdir(parents=True, exist_ok=True)
        with open(run_root / "scenario.jsonl", "w", encoding="utf-8") as fh:
            for row in scenario_rows:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        run_once(
            rows=scenario_rows,
            out_dir=run_root / "run_00",
            batch_interval=0.05,
            max_concurrency=2,
            scheduler_kind=kind,
            selection_policy="fifo",
        )
        results[kind] = analyze(str(run_root))

    for kind, summary in results.items():
        overview = summary["combined"]["overview"]
        assert overview["delivered"] == 6, f"{kind} 应送达全部请求"
        assert overview["notify_missing"] == 0 and overview["notify_duplicate"] == 0, f"{kind} 通知应恰好一次"

    original_lag = results["original"]["combined"]["groups"]["all"]["metrics"]["notify_lag_ms"]["mean"]
    notify_lag = results["notify"]["combined"]["groups"]["all"]["metrics"]["notify_lag_ms"]["mean"]
    assert original_lag > 200.0, f"原版组屏障应推迟短请求通知: {original_lag}"
    assert notify_lag < 100.0, f"及时通知模式下通知延迟应很小: {notify_lag}"
    assert results["original"]["combined"]["overview"]["peak_concurrency"] > 2, "原版不受并发上限约束"
    assert results["batched"]["combined"]["overview"]["peak_concurrency"] <= 2, "有界批次不应超过并发上限"
    assert results["bounded"]["combined"]["overview"]["peak_concurrency"] <= 2, "持续补位不应超过并发上限"
    assert (
        results["bounded"]["combined"]["overview"]["total_completion_ms"]
        < results["batched"]["combined"]["overview"]["total_completion_ms"] * 0.8
    ), "持续补位应明显缩短有界批次的总完成时间"

    print("PASS 消融模式（组屏障/及时通知/有界批次/持续补位）")


def check_trace_replay() -> None:
    from .trace_replay import make_scenario, replay

    pairs = [(200, 20), (800, 120), (1500, 400), (4000, 50), (300, 32), (900, 200)]
    trace = [(context, output) for context, output in pairs] * 4
    requests, _rate = make_scenario(trace, seed=1, size=24, utilization=0.9, capacity=2)
    assert len(requests) == 24, "trace 场景应抽样指定数量"
    for policy in ("batched_fifo", "fifo", "shortest", "hrrn", "aging_shortest", "mlfq", "oracle_shortest"):
        first = replay(requests, policy, capacity=2)
        second = replay(requests, policy, capacity=2)
        assert first == second, f"trace 重放应可复现: {policy}"
        assert first["success_rate"] == 1.0, "trace 重放应全部成功"
        assert first["count"] == 24
        if policy != "batched_fifo":
            assert first["peak_in_flight"] <= 2, f"trace 重放并发不应超过上限: {policy}"
        assert first["mean_response_s"] >= 0.0

    print("PASS trace 离散事件重放")


def check_shutdown() -> None:
    from aios.syscall.syscall import create_syscall_executor

    from .mock_backend import MockLLMAdapter
    from .query import BenchLLMQuery
    from .runner import build_scheduler

    llm = MockLLMAdapter()
    scheduler = build_scheduler(batch_interval=0.05, llm=llm, max_concurrency=1)
    execute_request, _, _ = create_syscall_executor()

    scheduler.start()
    outcome: Dict[str, Any] = {}

    def call() -> None:
        query = BenchLLMQuery(
            messages=[{"role": "user", "content": "x"}],
            bench_request_id="shutdown-1",
            bench_service_ms=300.0,
            bench_fault="ok",
        )
        outcome["payload"] = execute_request("agent", query)

    thread = threading.Thread(target=call, daemon=True)
    thread.start()

    deadline = time.monotonic() + 2.0
    while not scheduler._in_flight and not scheduler._waiting and time.monotonic() < deadline:
        time.sleep(0.005)

    scheduler.stop()
    thread.join(timeout=3.0)

    assert not thread.is_alive(), "关闭后调用方应被唤醒"
    payload = outcome.get("payload")
    assert payload is not None and payload.get("response") is not None, "在途请求应完成"

    print("PASS 关闭时处理在途请求")


def check_real_adapter_offline(root: Path) -> None:
    """真实后端的离线检查：把 litellm.completion 换成假函数，不联网。"""
    import itertools
    import os

    import litellm

    from . import real_backend
    from .real_backend import RealLLMAdapter

    saved_key = os.environ.get("ZHIPUAI_API_KEY")
    os.environ["ZHIPUAI_API_KEY"] = "offline-test-key"
    saved_completion = real_backend.litellm.completion
    calls: List[Dict[str, Any]] = []
    counter = itertools.count()  # 原子分配序号，避免并发线程在 sleep 后看到同样的列表长度

    def fake_completion(**kwargs):
        index = next(counter)
        calls.append(kwargs)
        time.sleep(0.02)
        if index == 1:  # 第 2 个调用模拟限流
            raise litellm.RateLimitError("simulated rate limit", "openai", kwargs["model"])
        return SimpleNamespace(
            usage=SimpleNamespace(prompt_tokens=12, completion_tokens=3, total_tokens=15),
            choices=[SimpleNamespace(message=SimpleNamespace(content="OK"), finish_reason="stop")],
        )

    real_backend.litellm.completion = fake_completion
    import logging
    saved_disable = logging.root.manager.disable
    logging.disable(logging.CRITICAL)  # 预期中的 429 会打错误日志，自检时静音
    try:
        config = _config(
            {
                "seed": 5,
                "num_tasks": 4,
                "max_concurrency": 2,
                "arrival": {"pattern": "all_at_once"},
            }
        )
        root.mkdir(parents=True, exist_ok=True)
        rows = generate(config, str(root / "scenario.jsonl"))
        adapter = RealLLMAdapter(model="glm-test", timeout=120.0)
        run_once(rows, root / "run_00", batch_interval=0.1, max_concurrency=2, llm=adapter)
        summary = analyze(str(root))
    finally:
        logging.disable(saved_disable)
        real_backend.litellm.completion = saved_completion
        if saved_key is None:
            os.environ.pop("ZHIPUAI_API_KEY", None)
        else:
            os.environ["ZHIPUAI_API_KEY"] = saved_key

    assert len(calls) == 4, "假 completion 应被调用 4 次，不重试"
    first = calls[0]
    assert first["max_retries"] == 0 and first["num_retries"] == 0, "真实后端必须关闭重试"
    assert first.get("extra_body", {}).get("thinking", {}).get("type") == "disabled", "默认关闭思考模式"
    assert first["api_key"] == "offline-test-key", "key 应来自环境变量"
    assert first["timeout"] == 120.0
    assert first["api_base"].endswith("/coding/paas/v4"), "应使用 Coding Plan 专用端点"

    events = _events_by_request(root / "run_00" / "events.jsonl")
    for request_id, by_name in events.items():
        assert len(by_name.get("backend_start", [])) == 1, f"{request_id} 应有一次 backend_start"
        assert len(by_name.get("backend_done", [])) == 1, f"{request_id} 应有一次 backend_done"

    overview = summary["combined"]["overview"]
    assert overview["delivered"] == 4, "429 也是送达的结果，调用方应拿到响应"
    status_codes = overview.get("status_codes") or {}
    assert status_codes.get("200") == 3 and status_codes.get("429") == 1, f"状态码分布应含 3 个 200 和 1 个 429: {status_codes}"

    print("PASS 真实后端离线检查")


def main() -> int:
    base = Path(tempfile.mkdtemp(prefix="aios-bench-selftest-"))
    try:
        check_scenario()
        check_scenario_v2()
        check_policies()
        check_trace_replay()
        check_single_request(base / "single")
        check_batch_blocking(base / "batch")
        check_multi_step(base / "multi")
        check_faults(base / "faults")
        check_cap_with_faults(base / "cap_faults")
        check_timeout(base / "timeout")
        check_metrics(base / "metrics")
        check_shutdown()
        check_baseline_modes(base / "baseline_modes")
        check_real_adapter_offline(base / "real_offline")
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
