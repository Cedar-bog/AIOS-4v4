"""E3f-post2（事后探索、只读）：E3b-3 与 E3f 两份保真数据的通道对比。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E3f-post2；判据在该节写死，本脚本只做计算与报告。
产物：`docs-4v4/results-v2/fidelity-compare/{compare.json,compare.md}`。
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Sequence

E3B3_CSV = Path("docs-4v4/results-v2/aging-fidelity/fidelity.csv")
E3F_CSV = Path("docs-4v4/results-v2/aging-arrival/arrival.csv")
OUT_ROOT = Path("docs-4v4/results-v2/fidelity-compare")

MATCH_SCENARIO = "v2_continuous_overload"
MATCH_LABELS = ("fifo", "shortest")
MATCH_SEEDS = (0, 1)

CHANNELS = (
    "service_error_ms",
    "enqueue_gap_ms",
    "sched_wait_ms",
    "notify_lag_ms",
    "wakeup_gap_ms",
    "sleep_ms",
    "service_measured_ms",
)

V0_P95_MS = 3.0
V0_MEDIAN_ABS_MS = 1.0
HQ_MEDIAN_MS = 1.0
HQ_P95_MS = 5.0


def _read(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _quantile(values: Sequence[float], q: float) -> Optional[float]:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


def _describe(values: Sequence[Optional[float]]) -> Dict[str, Any]:
    clean = [float(value) for value in values if value is not None]
    if not clean:
        return {"n": 0, "mean": None, "median": None, "p05": None, "p95": None,
                "min": None, "max": None}
    return {
        "n": len(clean),
        "mean": round(fmean(clean), 4),
        "median": round(median(clean), 4),
        "p05": round(_quantile(clean, 0.05), 4),
        "p95": round(_quantile(clean, 0.95), 4),
        "min": round(min(clean), 4),
        "max": round(max(clean), 4),
    }


def _fmt(value: Optional[float], digits: int = 3) -> str:
    return "—" if value is None else f"{value:.{digits}f}"


def _float(row: Dict[str, str], name: str) -> Optional[float]:
    raw = row.get(name)
    if raw in (None, ""):
        return None
    return float(raw)


def _approx_observe_error(row: Dict[str, str]) -> Optional[float]:
    parts = [_float(row, name) for name in
             ("sched_wait_ms", "service_error_ms", "notify_lag_ms", "wakeup_gap_ms")]
    if any(value is None for value in parts):
        return None
    return sum(float(value) for value in parts)


def main() -> int:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    b3_rows = _read(E3B3_CSV)
    f_rows = _read(E3F_CSV)

    f_matched = [
        row for row in f_rows
        if row["scenario"] == MATCH_SCENARIO
        and row["label"] in MATCH_LABELS
        and int(row["seed"]) in MATCH_SEEDS
    ]
    if not f_matched:
        raise SystemExit("[compare] 匹配子集为空")

    # V-0：在 E3b-3 上验证 observe 近似
    v0_diffs: List[float] = []
    for row in b3_rows:
        exact = _float(row, "observe_error_ms")
        approx = _approx_observe_error(row)
        if exact is None or approx is None:
            continue
        v0_diffs.append(exact - approx)
    v0_abs = [abs(value) for value in v0_diffs]
    v0_stats = _describe(v0_diffs)
    v0_abs_stats = _describe(v0_abs)
    v0_passed = bool(
        v0_abs_stats["p95"] is not None
        and v0_abs_stats["p95"] <= V0_P95_MS
        and v0_abs_stats["median"] is not None
        and v0_abs_stats["median"] <= V0_MEDIAN_ABS_MS
    )

    sets = {
        "e3b3_all": b3_rows,
        "e3f_matched": f_matched,
        "e3f_all": f_rows,
    }

    channel_stats: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for channel in CHANNELS:
        channel_stats[channel] = {
            name: _describe([_float(row, channel) for row in rows])
            for name, rows in sets.items()
        }

    observe_stats = {
        "e3b3_exact": _describe([_float(row, "observe_error_ms") for row in b3_rows]),
        "e3b3_approx": _describe([_approx_observe_error(row) for row in b3_rows]),
        "e3f_matched_approx": _describe([_approx_observe_error(row) for row in f_matched]),
        "e3f_all_approx": _describe([_approx_observe_error(row) for row in f_rows]),
    }

    def _compare(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
        if left["median"] is None or right["median"] is None:
            return {"median_gap": None, "p95_gap": None, "passed": None}
        median_gap = abs(left["median"] - right["median"])
        p95_gap = abs(left["p95"] - right["p95"])
        return {
            "median_gap": round(median_gap, 4),
            "p95_gap": round(p95_gap, 4),
            "passed": bool(median_gap <= HQ_MEDIAN_MS and p95_gap <= HQ_P95_MS),
        }

    hq1 = _compare(channel_stats["service_error_ms"]["e3b3_all"],
                   channel_stats["service_error_ms"]["e3f_matched"])
    hq2 = (
        _compare(observe_stats["e3b3_exact"], observe_stats["e3f_matched_approx"])
        if v0_passed else {"median_gap": None, "p95_gap": None, "passed": None}
    )

    payload = {
        "inputs": {
            "e3b3": str(E3B3_CSV),
            "e3f": str(E3F_CSV),
            "e3b3_rows": len(b3_rows),
            "e3f_rows": len(f_rows),
            "e3f_matched_rows": len(f_matched),
            "matched": {"scenario": MATCH_SCENARIO, "labels": list(MATCH_LABELS),
                        "seeds": list(MATCH_SEEDS)},
        },
        "V0": {
            "definition": "observe_error_ms − (sched_wait_ms + service_error_ms + notify_lag_ms + wakeup_gap_ms)",
            "diff": v0_stats,
            "abs_diff": v0_abs_stats,
            "threshold_p95_ms": V0_P95_MS,
            "threshold_median_abs_ms": V0_MEDIAN_ABS_MS,
            "note": (
                "预注册原文为「差值的 p95 ≤ 3.0 ms」；实现按更严格的 |差值| p95 判定，"
                "并同时给出带符号 p95。"
            ),
            "passed": v0_passed,
        },
        "channels": channel_stats,
        "observe": observe_stats,
        "H_Q1": {"channel": "service_error_ms", "threshold_median_ms": HQ_MEDIAN_MS,
                 "threshold_p95_ms": HQ_P95_MS, **hq1},
        "H_Q2": {"channel": "observe_error_ms", "threshold_median_ms": HQ_MEDIAN_MS,
                 "threshold_p95_ms": HQ_P95_MS, "gated_by_V0": v0_passed, **hq2},
        "H_Q3": {
            "channels": ["enqueue_gap_ms", "sched_wait_ms"],
            "note": "E3d 未注入这两个通道；这里只报告差异，不作判定。",
            "enqueue_gap_ms": {
                "e3b3_all": channel_stats["enqueue_gap_ms"]["e3b3_all"],
                "e3f_matched": channel_stats["enqueue_gap_ms"]["e3f_matched"],
                "e3f_all": channel_stats["enqueue_gap_ms"]["e3f_all"],
            },
            "sched_wait_ms": {
                "e3b3_all": channel_stats["sched_wait_ms"]["e3b3_all"],
                "e3f_matched": channel_stats["sched_wait_ms"]["e3f_matched"],
                "e3f_all": channel_stats["sched_wait_ms"]["e3f_all"],
            },
        },
    }
    (OUT_ROOT / "compare.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines: List[str] = []
    lines.append("# E3f-post2：E3b-3 与 E3f 保真通道对比（事后探索、只读，2026-12-23）")
    lines.append("")
    lines.append("预注册见 `PREREG_v2.md` §E3f-post2；脚本 `benchmark/diagnostics_fidelity_compare.py`；复现命令：")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_fidelity_compare")
    lines.append("```")
    lines.append("")
    lines.append(
        f"输入：E3b-3 {len(b3_rows)} 行（4 次运行）；E3f {len(f_rows)} 行（96 次运行），"
        f"其中匹配子集 {len(f_matched)} 行（{MATCH_SCENARIO} × {list(MATCH_LABELS)} × 种子 {list(MATCH_SEEDS)}）。"
    )
    lines.append("")
    lines.append("## V-0 observe 近似的有效性门")
    lines.append("")
    lines.append(
        "E3f 未记录 `observe_error_ms`；近似式 "
        "`sched_wait_ms + service_error_ms + notify_lag_ms + wakeup_gap_ms`，"
        "在 E3b-3 上与精确值比较（差值即 return → release 段）："
    )
    lines.append("")
    lines.append("| 量 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for name, stats in (("差值（带符号）", v0_stats), ("|差值|", v0_abs_stats)):
        lines.append(
            f"| {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
            f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | {_fmt(stats['max'])} |"
        )
    lines.append("")
    lines.append(
        f"判据：|差值| p95 ≤ {V0_P95_MS} ms 且中位 ≤ {V0_MEDIAN_ABS_MS} ms → "
        f"**{'通过' if v0_passed else '不通过'}**"
        f"（实测 |差值| p95 {_fmt(v0_abs_stats['p95'])} ms、中位 {_fmt(v0_abs_stats['median'])} ms）。"
    )
    lines.append(f"口径说明：{payload['V0']['note']}")
    lines.append("")
    lines.append("## 逐通道分布")
    lines.append("")
    lines.append("| 通道 | 数据集 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for channel in CHANNELS:
        for name in ("e3b3_all", "e3f_matched", "e3f_all"):
            stats = channel_stats[channel][name]
            lines.append(
                f"| {channel} | {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
                f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | {_fmt(stats['max'])} |"
            )
    for name in ("e3b3_exact", "e3b3_approx", "e3f_matched_approx", "e3f_all_approx"):
        stats = observe_stats[name]
        lines.append(
            f"| observe_error_ms | {name} | {stats['n']} | {_fmt(stats['mean'])} | {_fmt(stats['median'])} | "
            f"{_fmt(stats['p05'])} | {_fmt(stats['p95'])} | {_fmt(stats['min'])} | {_fmt(stats['max'])} |"
        )
    lines.append("")
    lines.append("## 判据")
    lines.append("")
    lines.append(
        f"- **H-Q1（服务通道，探索性）**：匹配子集上 `service_error_ms` 中位差 {_fmt(hq1['median_gap'])} ms"
        f"（阈值 {HQ_MEDIAN_MS}）、p95 差 {_fmt(hq1['p95_gap'])} ms（阈值 {HQ_P95_MS}）→ "
        f"{'分布未变（支持参考端解释）' if hq1['passed'] else '分布已变（支持标定端解释）'}。"
    )
    if v0_passed:
        lines.append(
            f"- **H-Q2（observe 通道，探索性）**：匹配子集上 `observe_error_ms` 中位差 {_fmt(hq2['median_gap'])} ms"
            f"、p95 差 {_fmt(hq2['p95_gap'])} ms → "
            f"{'分布未变（支持参考端解释）' if hq2['passed'] else '分布已变（支持标定端解释）'}。"
        )
    else:
        lines.append(
            "- **H-Q2（observe 通道）**：V-0 未通过，按预注册**不参与判定**，只报告差值。"
        )
    lines.append(
        "- **H-Q3（到达侧通道）**：E3d 未注入 `enqueue_gap_ms` / `sched_wait_ms`；"
        "上表给出两份数据的差异，**不作判定**。"
    )
    lines.append("")
    lines.append("## 适用范围")
    lines.append("")
    lines.append("- 本节不修改 E3b-3 / E3d / E3f 的任何归档，不重跑任何实验。")
    lines.append("- 匹配子集把 E3f 限制在与 E3b-3 相同的 4 个单元上，但两次会话的机器状态不同；")
    lines.append("  差异同时包含「会话间机器状态」与「标定漂移」，本诊断不能区分两者。")
    lines.append("- E3d 的噪声表按 `planned_service_ms` 十分位做条件 bootstrap；本节只比较边缘分布，")
    lines.append("  未做十分位条件比较，因此「边缘分布一致」不蕴含「分位条件分布一致」。")
    (OUT_ROOT / "compare.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[compare] e3b3={len(b3_rows)} e3f={len(f_rows)} matched={len(f_matched)}")
    print(f"[compare] V-0 passed={v0_passed} abs_p95={v0_abs_stats['p95']} abs_median={v0_abs_stats['median']}")
    print(f"[compare] H-Q1 median_gap={hq1['median_gap']} p95_gap={hq1['p95_gap']} passed={hq1['passed']}")
    print(f"[compare] H-Q2 median_gap={hq2['median_gap']} p95_gap={hq2['p95_gap']} passed={hq2['passed']}")
    for channel in ("service_error_ms", "enqueue_gap_ms", "sched_wait_ms"):
        for name in ("e3b3_all", "e3f_matched", "e3f_all"):
            stats = channel_stats[channel][name]
            print(f"[compare] {channel} {name}: median={stats['median']} p95={stats['p95']} n={stats['n']}")
    print(f"[compare] wrote {OUT_ROOT / 'compare.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
