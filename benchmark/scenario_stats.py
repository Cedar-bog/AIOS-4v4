"""重新生成场景统计，写入 docs-4v4/results-v2/scenario_stats.json。

统计口径与历史文件保持一致：百分位用线性插值（等价于 numpy 默认），标准差用总体
标准差；分位数与 benchmark/metrics.py 的最近秩口径不同，引用时需注明来源。
"""

import argparse
import json
import math
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional

from .scenario import generate, load_config

CONFIG_DIR = Path("benchmark/configs")
DEFAULT_OUT = Path("docs-4v4/results-v2/scenario_stats.json")
DEFAULT_CONFIGS = [
    "v2_continuous_steady",
    "v2_continuous_overload",
    "v2_continuous_short_heavy",
    "v2_continuous_long_heavy",
    "v2_continuous_multi_step",
    "v2_real_continuous",
    "v2_real_overload",
]


def _percentile(values: List[float], quantile: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = quantile * (len(ordered) - 1)
    low = math.floor(index)
    high = math.ceil(index)
    return ordered[low] + (ordered[high] - ordered[low]) * (index - low)


def _counts(rows: List[Dict[str, Any]], field: str) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for row in rows:
        value = row.get(field)
        if value in (None, ""):
            continue
        key = str(value)
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items(), key=lambda item: int(item[0]) if item[0].isdigit() else 0))


def scenario_stats(config: Dict[str, Any]) -> Dict[str, Any]:
    rows = generate(config)
    services = [float(row["service_ms"]) for row in rows]
    offsets = [
        float(row["arrival_offset_ms"])
        for row in rows
        if row.get("arrival_offset_ms") is not None
    ]
    stats: Dict[str, Any] = {
        "requests": len(rows),
        "tasks": len({row["task_id"] for row in rows}),
        "max_concurrency": int(config.get("max_concurrency", 4)),
        "mean_service_ms": round(statistics.fmean(services), 1),
        "p50_service_ms": round(_percentile(services, 0.5), 1),
        "p95_service_ms": round(_percentile(services, 0.95), 1),
        "p99_service_ms": round(_percentile(services, 0.99), 1),
        "min_service_ms": round(min(services), 1),
        "max_service_ms": round(max(services), 1),
        "std_service_ms": round(statistics.pstdev(services), 1),
        "arrival_span_ms": round(max(offsets) - min(offsets), 1) if offsets else None,
        "tiers": _counts(rows, "max_tokens"),
    }
    classes = _counts(rows, "prompt_class")
    if classes:
        stats["classes"] = classes
    return stats


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--configs", nargs="*", default=DEFAULT_CONFIGS)
    args = parser.parse_args(argv)

    payload = {
        name: scenario_stats(load_config(str(CONFIG_DIR / f"{name}.yaml")))
        for name in args.configs
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[scenario-stats] wrote {args.out} ({len(payload)} configs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
