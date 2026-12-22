"""E7 独立核验：不信任运行器自报的 `verification` 块，从 `events.jsonl` 重算并逐项比对。

`compact.json` 里的 `verification` 是运行器自己写的（状态码、429、通知缺失/重复、后端调用
与错误）。本模块把它当作**被核验对象**而不是证据：从 `events.jsonl` 的原始时间戳独立重建
每个请求的入队间隔、队列等待、调度等待、服务时间、通知延迟与响应时间，与 `requests.csv`、
`summary.json`、`compact.json` 三处逐一比对；同时核验场景文件相对 v3 只改了 `max_tokens`
一个字段。

端点定义与 `benchmark/metrics.py` 一致（`queue_wait = exec_start − enqueue`、
`notify_lag = notify − backend_done`、`response = return − arrive`），但实现完全独立重写；
`events.jsonl` 的 `ts` 是 `time.monotonic()` 的秒，CSV 列是毫秒。`return`（调用方线程）与
`release`（有界调度器工作线程）并发写出，先后不固定，本模块只要求两者都晚于 `notify`，
并把 `release` 先于 `return` 的次数如实记录。

不重跑任何真实请求，不发起网络调用。分位数口径与 `benchmark/metrics.py` 的最近秩法一致
（`index = ceil(q·n) − 1`），这里独立重写一遍以便交叉校验。

输出（默认 `docs-4v4/results-v2/real-v7/`）：
  verify_v7.json   逐运行逐项检查结果
  verify_v7.md     可读摘要
"""

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

DEFAULT_ROOT = Path("docs-4v4/results-v2/real-v7")
DEFAULT_V3_ROOT = Path("docs-4v4/results-v2/real-v3")
DEFAULT_LOG = Path(".real_v7.log")
LABELS = ("fifo", "hrrn_sliding", "hrrn_calibrated")
SEEDS = (0, 1)
EXPECTED_REQUESTS = 80
EXPECTED_CHAIN_HEAD = (
    "arrive", "enqueue", "batch", "admit", "predict", "grouped",
    "exec_start", "backend_start", "backend_done", "notify",
)
# `return` 由调用方线程在被唤醒后写出，`release` 由有界调度器工作线程在 finally 里写出，
# 两者并发，日志先后不固定；只要求这两个事件都出现在 notify 之后。
EXPECTED_CHAIN_TAIL = frozenset({"return", "release"})
EXPECTED_PREDICTOR = {
    "fifo": "global_mean",
    "hrrn_sliding": "sliding",
    "hrrn_calibrated": "calibrated",
}
FLAT_MAX_TOKENS = 1600
TS_TOLERANCE_MS = 0.01
SUMMARY_TOLERANCE_MS = 0.002


def _percentile(values: Sequence[float], quantile: float) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(quantile * len(ordered)) - 1))
    return ordered[index]


def _ms(end: float, start: float) -> float:
    """`events.jsonl` 的 `ts` 是 `time.monotonic()` 的秒，CSV 列是毫秒。"""
    return (end - start) * 1000.0


def _check(name: str, passed: bool, detail: Any = None) -> Dict[str, Any]:
    return {"check": name, "passed": bool(passed), "detail": detail}


def _load_events(path: Path) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    by_request: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    loose: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            event = json.loads(line)
            request_id = event.get("bench_request_id")
            if request_id:
                by_request[request_id].append(event)
            else:
                loose.append(event)
    return by_request, loose


def _load_requests(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _load_scenario(path: Path) -> List[Dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def verify_run(run_dir: Path, v3_dir: Optional[Path]) -> List[Dict[str, Any]]:
    checks: List[Dict[str, Any]] = []
    required = ("requests.csv", "summary.json", "events.jsonl", "compact.json",
                "scenario.jsonl", "run_meta.json", "summary.csv")
    missing = [name for name in required if not (run_dir / name).exists()]
    checks.append(_check("files_present", not missing, {"missing": missing}))
    if missing:
        return checks

    rows = _load_requests(run_dir / "requests.csv")
    by_request, loose = _load_events(run_dir / "events.jsonl")
    summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
    compact = json.loads((run_dir / "compact.json").read_text(encoding="utf-8"))

    checks.append(_check(
        "request_count",
        len(rows) == EXPECTED_REQUESTS and len(by_request) == EXPECTED_REQUESTS,
        {"csv_rows": len(rows), "event_request_ids": len(by_request), "expected": EXPECTED_REQUESTS},
    ))

    # 事件链：顺序、单调、通知恰好一次
    chain_bad: List[str] = []
    ts_bad: List[str] = []
    notify_bad: List[str] = []
    tail_early: List[str] = []
    release_first: List[str] = []
    for request_id, events in sorted(by_request.items()):
        names = tuple(event["event"] for event in events)
        head = names[:len(EXPECTED_CHAIN_HEAD)]
        tail = names[len(EXPECTED_CHAIN_HEAD):]
        if head != EXPECTED_CHAIN_HEAD or len(tail) != 2 or frozenset(tail) != EXPECTED_CHAIN_TAIL:
            chain_bad.append(request_id)
            continue
        stamps = [event["ts"] for event in events]
        if any(later < earlier for earlier, later in zip(stamps, stamps[1:])):
            ts_bad.append(request_id)
        if sum(1 for event in events if event["event"] == "notify") != 1:
            notify_bad.append(request_id)
        by_name = {event["event"]: event["ts"] for event in events}
        if min(by_name["return"], by_name["release"]) < by_name["notify"]:
            tail_early.append(request_id)
        # 两个事件常落在同一个 15.6ms 刻度上，时间戳相等，只有写入顺序能区分先后。
        if tail[0] == "release":
            release_first.append(request_id)
    checks.append(_check("event_chain_uniform", not chain_bad, {"bad": chain_bad[:10], "n_bad": len(chain_bad)}))
    checks.append(_check("event_ts_monotonic", not ts_bad, {"bad": ts_bad[:10], "n_bad": len(ts_bad)}))
    checks.append(_check("notify_exactly_once", not notify_bad, {"bad": notify_bad[:10], "n_bad": len(notify_bad)}))
    checks.append(_check(
        "tail_after_notify",
        not tail_early,
        {"bad": tail_early[:10], "n_bad": len(tail_early),
         "n_release_before_return": len(release_first),
         "release_before_return": release_first[:10]},
    ))

    # 状态码、错误、重试
    csv_status = sorted({row["status_code"] for row in rows})
    event_status = sorted({
        str(event.get("status_code"))
        for events in by_request.values()
        for event in events
        if event["event"] == "return"
    })
    errors = [row["request_id"] for row in rows if row["error"] or row["backend_error"]]
    attempts = sorted({
        event.get("attempts")
        for events in by_request.values()
        for event in events
        if event["event"] == "backend_done"
    })
    checks.append(_check(
        "status_all_200",
        csv_status == ["200"] and event_status == ["200"],
        {"csv": csv_status, "events": event_status},
    ))
    checks.append(_check("no_request_errors", not errors, {"bad": errors[:10], "n_bad": len(errors)}))
    checks.append(_check(
        "no_timeout_retries",
        attempts == [1],
        {"backend_done_attempts": attempts, "note": "attempts>1 表示发生过超时重试"},
    ))

    # 从事件重算六个时长，与 requests.csv 比对（端点定义同 benchmark/metrics.py）
    required_events = ("arrive", "enqueue", "batch", "exec_start", "backend_done", "notify", "return")
    recomputed: Dict[str, Dict[str, float]] = {}
    for request_id, events in by_request.items():
        stamps = {event["event"]: event["ts"] for event in events}
        if any(name not in stamps for name in required_events):
            continue
        recomputed[request_id] = {
            "enqueue_gap_ms": _ms(stamps["enqueue"], stamps["arrive"]),
            "queue_wait_ms": _ms(stamps["exec_start"], stamps["enqueue"]),
            "sched_wait_ms": _ms(stamps["exec_start"], stamps["batch"]),
            "service_ms": _ms(stamps["backend_done"], stamps["exec_start"]),
            "notify_lag_ms": _ms(stamps["notify"], stamps["backend_done"]),
            "response_ms": _ms(stamps["return"], stamps["arrive"]),
            "return_lag_ms": _ms(stamps["return"], stamps["notify"]),
        }
    duration_columns = (
        "enqueue_gap_ms", "queue_wait_ms", "sched_wait_ms",
        "service_ms", "notify_lag_ms", "response_ms",
    )
    deltas: Dict[str, float] = defaultdict(float)
    segment_residual = 0.0
    for row in rows:
        values = recomputed.get(row["request_id"])
        if values is None:
            continue
        for key in duration_columns:
            deltas[key] = max(deltas[key], abs(float(row[key]) - values[key]))
        # CSV 自身应满足 response = 入队间隔 + 排队 + 服务 + 通知延迟 + 返回滞后
        residual = float(row["response_ms"]) - (
            float(row["enqueue_gap_ms"]) + float(row["queue_wait_ms"]) + float(row["service_ms"])
            + float(row["notify_lag_ms"]) + values["return_lag_ms"]
        )
        segment_residual = max(segment_residual, abs(residual))
    checks.append(_check(
        "durations_match_events",
        all(value <= TS_TOLERANCE_MS for value in deltas.values()),
        {"max_abs_delta_ms": {key: round(value, 6) for key, value in deltas.items()},
         "n_requests_recomputed": len(recomputed),
         "tolerance_ms": TS_TOLERANCE_MS},
    ))
    checks.append(_check(
        "response_equals_segment_sum",
        segment_residual <= TS_TOLERANCE_MS,
        {"max_abs_residual_ms": round(segment_residual, 6), "tolerance_ms": TS_TOLERANCE_MS,
         "segments": "enqueue_gap + queue_wait + service + notify_lag + return_lag"},
    ))

    # 并发上限：exec_start..backend_done 区间不重叠
    intervals = sorted(
        (
            next(e["ts"] for e in events if e["event"] == "exec_start"),
            next(e["ts"] for e in events if e["event"] == "backend_done"),
        )
        for events in by_request.values()
    )
    points: List[Tuple[float, int]] = []
    for start, end in intervals:
        points.append((start, 1))
        points.append((end, -1))
    points.sort()
    peak = 0
    active = 0
    for _, delta in points:
        active += delta
        peak = max(peak, active)
    overlap = 0
    max_end = float("-inf")
    for start, end in intervals:
        if start < max_end:
            overlap += 1
        max_end = max(max_end, end)
    in_flight = [
        event.get("in_flight")
        for events in by_request.values()
        for event in events
        if event["event"] in ("admit", "release")
    ]
    reported_peak = compact["overview"]["peak_concurrency"]
    checks.append(_check(
        "concurrency_le_1",
        overlap == 0 and peak <= 1 and max(v for v in in_flight if v is not None) <= 1,
        {"overlapping_intervals": overlap, "swept_peak": peak,
         "reported_peak": reported_peak,
         "max_in_flight": max(v for v in in_flight if v is not None)},
    ))
    checks.append(_check(
        "reported_peak_matches",
        reported_peak == peak,
        {"reported_peak": reported_peak, "swept_peak": peak},
    ))

    # summary.json 的分组统计
    run_key = next(iter(summary["runs"]))
    group = summary["runs"][run_key]["groups"]["all"]["metrics"]
    response_values = [float(row["response_ms"]) for row in rows]
    queue_values = [float(row["queue_wait_ms"]) for row in rows]
    service_values = [float(row["service_ms"]) for row in rows]
    expected = {
        "response_ms": (fmean(response_values), _percentile(response_values, 0.95)),
        "queue_wait_ms": (fmean(queue_values), _percentile(queue_values, 0.95)),
        "service_ms": (fmean(service_values), _percentile(service_values, 0.95)),
    }
    mismatches = {}
    for key, (mean_value, p95_value) in expected.items():
        reported = group.get(key)
        if reported is None:
            mismatches[key] = "missing"
            continue
        for field, mine in (("mean", mean_value), ("p95", p95_value)):
            if abs(float(reported[field]) - mine) > SUMMARY_TOLERANCE_MS:
                mismatches[f"{key}.{field}"] = {"reported": reported[field], "recomputed": round(mine, 3)}
    checks.append(_check(
        "summary_stats_match",
        not mismatches,
        {"mismatches": mismatches, "tolerance_ms": SUMMARY_TOLERANCE_MS},
    ))

    # compact.json 的 verification 块作为被核验对象
    block = compact["verification"]
    independent = {
        "requests": len(rows),
        "delivered": sum(1 for row in rows if row["delivered"] == "True"),
        "status_codes": {code: sum(1 for row in rows if row["status_code"] == code) for code in csv_status},
        "notify_missing": sum(1 for row in rows if int(row["notify_count"]) == 0),
        "notify_duplicate": sum(1 for row in rows if int(row["notify_count"]) > 1),
        "backend_calls": sum(1 for events in by_request.values() for e in events if e["event"] == "backend_start"),
        "backend_errors": errors,
    }
    block_mismatch = {
        key: {"reported": block.get(key), "independent": value}
        for key, value in independent.items()
        if block.get(key) != value
    }
    checks.append(_check(
        "verification_block_matches",
        not block_mismatch,
        {"mismatches": block_mismatch, "reported_clean": block.get("clean")},
    ))

    # 档位与估计器口径
    checks.append(_check(
        "flat_tier_and_predictor",
        compact.get("tier_override") == FLAT_MAX_TOKENS
        and compact.get("predictor_mode") == EXPECTED_PREDICTOR.get(run_dir.name),
        {"tier_override": compact.get("tier_override"),
         "predictor_mode": compact.get("predictor_mode"),
         "policy": compact.get("policy")},
    ))
    checks.append(_check(
        "all_max_tokens_flat",
        {int(row["max_tokens"]) for row in rows} == {FLAT_MAX_TOKENS},
        {"csv_max_tokens": sorted({int(row["max_tokens"]) for row in rows})},
    ))

    # 场景相对 v3 只改 max_tokens
    if v3_dir is not None and (v3_dir / "scenario.jsonl").exists():
        mine = _load_scenario(run_dir / "scenario.jsonl")
        theirs = _load_scenario(v3_dir / "scenario.jsonl")
        diff_fields: Dict[str, int] = defaultdict(int)
        row_mismatch = 0
        if len(mine) != len(theirs):
            row_mismatch = abs(len(mine) - len(theirs))
        for a, b in zip(mine, theirs):
            for key in sorted(set(a) | set(b)):
                if a.get(key) != b.get(key):
                    diff_fields[key] += 1
        v3_tiers = sorted({int(item["max_tokens"]) for item in theirs})
        v7_tiers = sorted({int(item["max_tokens"]) for item in mine})
        checks.append(_check(
            "scenario_diff_only_max_tokens",
            row_mismatch == 0 and set(diff_fields) <= {"max_tokens"},
            {"n_rows": len(mine), "row_count_mismatch": row_mismatch,
             "differing_fields": dict(diff_fields), "v3_max_tokens": v3_tiers, "v7_max_tokens": v7_tiers},
        ))
    else:
        checks.append(_check("scenario_diff_only_max_tokens", False, {"error": "v3 scenario 缺失"}))
    return checks


def verify_log(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {"present": False}
    text = path.read_text(encoding="utf-8", errors="replace")
    lowered = text.lower()
    return {
        "present": True,
        "n_lines": len(text.splitlines()),
        "n_429": lowered.count("429"),
        "n_408": lowered.count("408"),
        "n_timeout": lowered.count("timeout"),
        "n_retry": lowered.count("retry"),
        "n_clean_true": text.count("clean=True"),
        "n_clean_false": text.count("clean=False"),
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--v3-root", type=Path, default=DEFAULT_V3_ROOT)
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    parser.add_argument("--out", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args(argv)

    payload: Dict[str, Any] = {"runs": {}, "log": verify_log(args.log)}
    for seed in SEEDS:
        for label in LABELS:
            run_dir = args.root / f"seed{seed}" / label
            key = f"seed{seed}/{label}"
            v3_dir = args.v3_root / f"seed{seed}" / "fifo"
            payload["runs"][key] = verify_run(run_dir, v3_dir)

    all_checks = [check for checks in payload["runs"].values() for check in checks]
    payload["n_runs"] = len(payload["runs"])
    payload["n_checks"] = len(all_checks)
    payload["n_failed"] = sum(1 for check in all_checks if not check["passed"])
    payload["failed"] = [
        {"run": run, "check": check["check"], "detail": check["detail"]}
        for run, checks in payload["runs"].items()
        for check in checks
        if not check["passed"]
    ]
    payload["all_passed"] = payload["n_failed"] == 0

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "verify_v7.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (args.out / "verify_v7.md").write_text(render(payload), encoding="utf-8")
    print(
        f"[real-v7-verify] {payload['n_runs']} runs / {payload['n_checks']} checks / "
        f"{payload['n_failed']} failed -> {args.out}"
    )
    return 0


def render(payload: Dict[str, Any]) -> str:
    lines = [
        "# E7 独立核验（不信任运行器自报的 verification 块）",
        "",
        "由 `python -m benchmark.real_v7_verify` 生成。从 `events.jsonl` 的原始时间戳独立重建每个",
        "请求的队列等待、服务时间、通知延迟与响应时间，与 `requests.csv`、`summary.json`、",
        "`compact.json` 三处逐一比对；并核验场景文件相对 v3 只改了 `max_tokens`。不重跑任何请求。",
        "",
        f"- 运行数 {payload['n_runs']}，检查项 {payload['n_checks']}，未通过 {payload['n_failed']}。",
        f"- 总体：**{'全部通过' if payload['all_passed'] else '存在未通过项'}**。",
        "",
        "| 运行 | 检查项 | 结果 | 关键细节 |",
        "| --- | --- | --- | --- |",
    ]
    for run, checks in payload["runs"].items():
        for check in checks:
            detail = check["detail"]
            if isinstance(detail, dict):
                compact_detail = "; ".join(
                    f"{key}={value}" for key, value in detail.items() if value not in ([], {}, None, 0)
                )
            else:
                compact_detail = str(detail)
            lines.append(
                f"| {run} | {check['check']} | {'通过' if check['passed'] else '**未通过**'} | "
                f"{compact_detail[:160]} |"
            )
    if payload["failed"]:
        lines += ["", "## 未通过项明细", ""]
        for item in payload["failed"]:
            lines.append(f"- `{item['run']}` / {item['check']}：`{json.dumps(item['detail'], ensure_ascii=False)}`")

    race: List[str] = []
    for run, checks in payload["runs"].items():
        for check in checks:
            if check["check"] != "tail_after_notify" or not isinstance(check["detail"], dict):
                continue
            count = check["detail"].get("n_release_before_return", 0)
            if count:
                ids = "、".join(check["detail"].get("release_before_return", []))
                race.append(f"- `{run}`：{count} 个请求的 `release` 早于 `return`（{ids}）。")
    lines += [
        "",
        "## 已知现象：`release` 与 `return` 的线程竞态",
        "",
        "`return` 由调用方线程在被唤醒后写出，`release` 由有界调度器工作线程在 `finally` 里写出，",
        "两者并发，写入先后不固定；两者都晚于 `notify`，名额也只在后端工作结束后才释放，",
        "因此不影响任何时长口径或并发计数。两个事件常落在同一个 15.6ms 刻度上（时间戳相等），",
        "只有写入顺序能区分先后。以下为实际观测到 `release` 先于 `return` 写入的请求：",
        "",
    ]
    lines += race or ["- 未观测到。"]
    log = payload["log"]
    lines += [
        "",
        "## 运行日志扫描",
        "",
        f"- 日志存在：{log.get('present')}，行数 {log.get('n_lines')}。",
        f"- 出现 429 {log.get('n_429')} 次、408 {log.get('n_408')} 次、timeout {log.get('n_timeout')} 次、"
        f"retry {log.get('n_retry')} 次。",
        f"- `clean=True` {log.get('n_clean_true')} 次，`clean=False` {log.get('n_clean_false')} 次。",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
