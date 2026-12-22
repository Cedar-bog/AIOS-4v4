"""Replay the public Azure LLM inference trace through the scheduling policies.

The trace only records (ContextTokens, GeneratedTokens), not measured service
seconds. Each sampled pair is mapped to a deterministic service time with the
same per-token cost model used by the synthetic benchmark, and arrival times
are generated at a target utilization rho = lambda * E[S] / C.
"""

import argparse
import csv
import heapq
import json
import random
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean
from types import SimpleNamespace

from aios.scheduler.duration import DurationPredictor

MAX_TOKENS = 1024
POLICIES = (
    "batched_fifo",
    "fifo",
    "shortest",
    "hrrn",
    "aging_shortest",
    "mlfq",
    "oracle_shortest",
)


@dataclass(eq=False)
class Request:
    index: int
    arrival: float
    context: int
    output: int
    service: float
    max_new_tokens: int = MAX_TOKENS

    @property
    def query(self):
        # The predictor estimates tokens from message character length.
        return SimpleNamespace(
            messages=[{"content": "x" * (self.context * 4)}],
            max_new_tokens=self.max_new_tokens,
        )


class Oracle:
    def predict(self, request):
        return request.service * 1000.0

    def observe(self, request, elapsed):
        pass


def read_trace(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        rows = [
            (int(row["ContextTokens"]), int(row["GeneratedTokens"]))
            for row in csv.DictReader(source)
        ]
    return [(context, output) for context, output in rows if context > 0 and output > 0]


def make_scenario(trace, seed, size, utilization, capacity):
    rng = random.Random(seed)
    pairs = rng.sample(trace, size)
    services = [
        (20.0 + 0.02 * context + 5.0 * output) / 1000.0 * rng.lognormvariate(0.0, 0.15)
        for context, output in pairs
    ]
    rate = utilization * capacity / fmean(services)
    arrivals = [0.0]
    for _ in range(size - 1):
        arrivals.append(arrivals[-1] + rng.expovariate(rate))
    requests = [
        Request(index, arrivals[index], pair[0], pair[1], services[index])
        for index, pair in enumerate(pairs)
    ]
    return requests, rate


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, int((len(ordered) - 1) * fraction)))]


def jain_index(values):
    clean = [float(value) for value in values if value is not None and value > 0]
    if not clean:
        return None
    total = sum(clean)
    squares = sum(value * value for value in clean)
    return total * total / (len(clean) * squares) if squares > 0 else None


def make_selector(policy, predictor, max_wait_seconds=5.0, aging_steps=4):
    def select(waiting, now):
        if policy in ("fifo", "batched_fifo"):
            return 0
        if policy == "oracle_shortest":
            return min(range(len(waiting)), key=lambda index: waiting[index].service)
        if policy == "shortest":
            return min(range(len(waiting)), key=lambda index: predictor.predict(waiting[index]))
        if policy == "hrrn":
            return max(
                range(len(waiting)),
                key=lambda index: 1.0 + (now - waiting[index].arrival) * 1000.0
                / max(1.0, predictor.predict(waiting[index])),
            )
        if policy == "aging_shortest":
            oldest = max(
                range(len(waiting)),
                key=lambda index: now - waiting[index].arrival,
            )
            if now - waiting[oldest].arrival >= max_wait_seconds:
                return oldest
            return min(range(len(waiting)), key=lambda index: predictor.predict(waiting[index]))
        if policy == "mlfq":
            step_seconds = max_wait_seconds / aging_steps
            best_key = None
            best_index = 0
            for index, request in enumerate(waiting):
                wait = now - request.arrival
                level = min(aging_steps, int(wait / step_seconds))
                predicted = 0.0 if level >= aging_steps else predictor.predict(request)
                key = (-level, predicted, index)
                if best_key is None or key < best_key:
                    best_key = key
                    best_index = index
            return best_index
        raise ValueError(f"unknown policy: {policy}")

    return select


def replay(requests, policy, capacity, records=None, predictor=None):
    if predictor is None:
        predictor = Oracle() if policy == "oracle_shortest" else DurationPredictor(
            cold_start_ms=500.0, token_bucket=256
        )
    choose = make_selector(policy, predictor)
    events = [(request.arrival, 1, request.index) for request in requests]
    heapq.heapify(events)
    waiting = []
    in_flight = 0
    starts, ends = {}, {}
    predictions = {} if records is not None else None
    batch_finished = []
    batch_timer = False
    peak_in_flight = 0
    while events:
        now = events[0][0]
        batch_ready = False
        while events and events[0][0] == now:
            _, kind, index = heapq.heappop(events)
            if kind == 1:
                request = requests[index]
                waiting.append(request)
                if policy == "batched_fifo" and not in_flight and not batch_timer:
                    heapq.heappush(events, (now + 0.1, 2, -1))
                    batch_timer = True
            elif kind == 0:
                request = requests[index]
                in_flight -= 1
                if policy == "batched_fifo":
                    batch_finished.append(index)
                    if not in_flight:
                        for finished in batch_finished:
                            ends[finished] = now
                        batch_finished.clear()
                        if waiting:
                            heapq.heappush(events, (now + 0.1, 2, -1))
                            batch_timer = True
                else:
                    ends[index] = now
                predictor.observe(request, request.service * 1000.0)
            else:
                batch_timer = False
                batch_ready = True
        if policy == "batched_fifo" and not batch_ready:
            continue
        while waiting and in_flight < capacity:
            request = waiting.pop(choose(waiting, now))
            starts[request.index] = now
            if predictions is not None and policy not in ("fifo", "batched_fifo"):
                predictions[request.index] = predictor.predict(request)
            in_flight += 1
            peak_in_flight = max(peak_in_flight, in_flight)
            heapq.heappush(events, (now + request.service, 0, request.index))
    assert len(starts) == len(ends) == len(requests) and in_flight == 0
    if records is not None:
        for request in requests:
            records.append({
                "index": request.index,
                "arrival": request.arrival,
                "wait": starts[request.index] - request.arrival,
                "response": ends[request.index] - request.arrival,
                "service_ms": request.service * 1000.0,
                "predicted_ms": predictions.get(request.index),
                "max_new_tokens": request.max_new_tokens,
            })
    waits = [starts[request.index] - request.arrival for request in requests]
    responses = [ends[request.index] - request.arrival for request in requests]
    slowdowns = [response / request.service for response, request in zip(responses, requests)]
    services = [request.service for request in requests]
    cutoff = percentile(services, 0.5)
    long_waits = [waits[request.index] for request in requests if request.service > cutoff]
    span = max(ends.values()) - requests[0].arrival
    return {
        "count": len(requests),
        "mean_wait_s": round(fmean(waits), 4),
        "p50_wait_s": round(percentile(waits, 0.50), 4),
        "p95_wait_s": round(percentile(waits, 0.95), 4),
        "p99_wait_s": round(percentile(waits, 0.99), 4),
        "mean_response_s": round(fmean(responses), 4),
        "p50_response_s": round(percentile(responses, 0.50), 4),
        "p95_response_s": round(percentile(responses, 0.95), 4),
        "p99_response_s": round(percentile(responses, 0.99), 4),
        "mean_slowdown": round(fmean(slowdowns), 4),
        "jain_slowdown": round(jain_index(slowdowns), 4),
        "long_p95_wait_s": round(percentile(long_waits, 0.95), 4),
        "long_p99_wait_s": round(percentile(long_waits, 0.99), 4),
        "long_max_wait_s": round(max(long_waits), 4),
        "makespan_s": round(span, 4),
        "throughput_rps": round(len(requests) / span, 4),
        "goodput_rps": round(len(requests) / span, 4),
        "success_rate": 1.0,
        "peak_in_flight": peak_in_flight,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    parser.add_argument("--utilizations", type=float, nargs="+", default=[0.65, 0.85, 1.0, 1.5])
    args = parser.parse_args()
    trace = read_trace(args.trace)
    if (
        args.requests < 1
        or args.requests > len(trace)
        or args.seeds < 1
        or args.capacity < 1
        or any(value <= 0 for value in args.utilizations)
    ):
        parser.error("invalid sample size, seeds, capacity, or utilization")
    results = []
    for utilization in args.utilizations:
        for seed in range(args.seeds):
            requests, rate = make_scenario(trace, seed, args.requests, utilization, args.capacity)
            for policy in POLICIES:
                results.append({
                    "trace": args.trace.name,
                    "seed": seed,
                    "utilization": utilization,
                    "arrival_rps": round(rate, 4),
                    "capacity": args.capacity,
                    "policy": policy,
                    **replay(requests, policy, args.capacity),
                })
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    print(json.dumps({
        "output": str(args.out),
        "rows": len(results),
        "source_rows": len(trace),
        "utilizations": args.utilizations,
    }))


if __name__ == "__main__":
    main()
