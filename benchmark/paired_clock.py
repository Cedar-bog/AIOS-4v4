"""E8c 成对读钟分布补测（预注册见 docs-4v4/results-v2/PREREG_v2.md §E8c）。

E8 的 `paired_clock_width` 把直方图上限设为 20 ms，而两个时钟的纪元差实测约 20.1 ms，
于是 100% 的样本落在直方图之外，`p50/p95/p99` 全为 `None`。本脚本把上限放宽到 60 ms 重测，
并额外记录"超过一个节拍 + 1 ms 取整"的样本比例。必须在安静窗口运行，不与任何实验并行。

    python -m benchmark.paired_clock --repeats 10 --duration 2.0
"""

import argparse
import json
import time
from array import array
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

TICK_MS = 15.625
LATTICE_WIDTH_MS = TICK_MS + 1.0
DEFAULT_OUT = Path("docs-4v4/results-v2/hires/paired_clock.json")


def measure(duration_s: float = 2.0, bin_ms: float = 0.005, span_ms: float = 60.0) -> Dict[str, Any]:
    """单线程紧循环成对读钟，返回 (b − a) 的分布统计（毫秒）。

    分位数由直方图给出，量化误差不超过一个箱宽（0.005 ms）；最小值、最大值与
    "超过 min + 16.625 ms" 的样本数由原始样本精确统计。H8.17 的判定用精确比例
    （`above / total ≤ 1%`，与"P99 ≤ 16.625 ms"代数等价），避免某次运行因样本落在
    直方图之外而使 P99 不可测、被静默排除在判定之外。
    """
    bins = int(span_ms / bin_ms)
    hist = [0] * bins
    samples = array("d")
    deadline = time.perf_counter() + duration_s
    while True:
        first = time.monotonic()
        second = time.perf_counter()
        value = (second - first) * 1000.0
        samples.append(value)
        index = int(value / bin_ms)
        if 0 <= index < bins:
            hist[index] += 1
        if second > deadline:
            break

    total = len(samples)
    low = min(samples)
    high = max(samples)
    threshold = low + LATTICE_WIDTH_MS
    above = sum(1 for value in samples if value > threshold)

    def quantile(q: float) -> Optional[float]:
        target = q * total
        seen = 0
        for position, count in enumerate(hist):
            seen += count
            if seen >= target:
                return round(position * bin_ms - low, 4)
        return None

    return {
        "draws": total,
        "min_ms": round(low, 4),
        "max_ms": round(high, 4),
        "width_ms": round(high - low, 4),
        "rel_p50_ms": quantile(0.5),
        "rel_p95_ms": quantile(0.95),
        "rel_p99_ms": quantile(0.99),
        "rel_p999_ms": quantile(0.999),
        "rel_max_ms": round(high - low, 4),
        "above_lattice_count": above,
        "above_lattice_ratio": round(above / total, 8) if total else None,
        "p99_le_lattice_exact": bool(total and above * 100 <= total),
        "bin_ms": bin_ms,
        "span_ms": span_ms,
        "hist_covered": sum(hist),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--duration", type=float, default=2.0)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)

    runs: List[Dict[str, Any]] = []
    for index in range(args.repeats):
        payload = measure(duration_s=args.duration)
        payload["repeat"] = index
        runs.append(payload)
        print(
            f"[paired] {index + 1}/{args.repeats} draws={payload['draws']} "
            f"min={payload['min_ms']} width={payload['width_ms']} "
            f"rel_p99={payload['rel_p99_ms']} above={payload['above_lattice_count']}",
            flush=True,
        )

    p99_values = [run["rel_p99_ms"] for run in runs if run["rel_p99_ms"] is not None]
    unmeasurable = [run["repeat"] for run in runs if run["rel_p99_ms"] is None]
    exact_pass = all(run["p99_le_lattice_exact"] for run in runs)
    summary = {
        "repeats": args.repeats,
        "duration_s": args.duration,
        "lattice_width_ms": LATTICE_WIDTH_MS,
        "max_rel_p99_ms": max(p99_values) if p99_values else None,
        "repeats_passing": sum(1 for value in p99_values if value <= LATTICE_WIDTH_MS),
        "total_draws": sum(run["draws"] for run in runs),
        "total_above_lattice": sum(run["above_lattice_count"] for run in runs),
        "max_above_lattice_ratio": max(
            (run["above_lattice_ratio"] for run in runs if run["above_lattice_ratio"] is not None),
            default=None,
        ),
        "p99_unmeasurable_repeats": unmeasurable,
        "H8.17": {
            "criterion": "(b − a) − min(b − a) 的 P99 ≤ 16.625 ms（按 10 次中最大 P99 判定）",
            "estimator": "精确比例 above/total ≤ 1%（与 P99 ≤ 16.625 ms 代数等价，不丢弃任何一次运行）",
            "max_rel_p99_ms": max(p99_values) if p99_values else None,
            "histogram_repeats_passing": sum(1 for value in p99_values if value <= LATTICE_WIDTH_MS),
            "p99_unmeasurable_repeats": unmeasurable,
            "pass": exact_pass,
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps({"summary": summary, "runs": runs}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"[paired] wrote {args.out}")
    print(f"[paired] H8.17: pass={summary['H8.17']['pass']} "
          f"max_rel_p99={summary['max_rel_p99_ms']} "
          f"passing={summary['repeats_passing']}/{args.repeats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
