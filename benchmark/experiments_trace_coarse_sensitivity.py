"""E16 / E16b 份额基线口径的敏感性重算（不新增任何仿真）。

背景与计划见 `docs-4v4/results-v2/AUDIT_v2.md` §X5（写于本脚本运行之前）。
数据：已归档的 `docs-4v4/results-v2/trace-coarse/runs.csv`（E16，2080 行）与
`docs-4v4/results-v2/trace-coarse-posthoc/runs.csv`（E16b，1440 行）。

两种口径：

- **A（as-run）**：每个臂用自己的 `flat` 运行做基线——E16 / E16b 的原始实现；
- **B（共同基线）**：`flat` 统一取 **default 臂**的 `flat` 运行——与 E14 / E15 / E18 一致。

判据与门槛原样复用 E16 的 `verdicts()`（含 `H16_THRESHOLDS`）与 E16b 的 `verdicts()`
（含 `H16B_THRESHOLDS` / `H16B_2_BAND` / `H16B_3_TOLERANCE`），不因结果修改。

校验（不通过即中止，不写出任何结果）：

1. 口径 A 必须逐格复现已归档 `summary.json` 的 `share`（归档值按 4 位小数写出，容差 1e-4）；
2. E16 口径 B 的 default 臂 `tiered` 必须逐格复现 E15 `summary.md` 第三节的 `share_tiered`
   （证明口径 B 就是 E15/E18 的口径，容差 1e-4）。

产物：`docs-4v4/results-v2/trace-coarse/sensitivity_baseline.{md,json}` 与
`docs-4v4/results-v2/trace-coarse-posthoc/sensitivity_baseline.{md,json}`。
"""

import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Tuple

from benchmark.experiments_sigma_sweep_sensitivity import parse_e15_table
from benchmark.experiments_trace_coarse import (
    ARM_IDS,
    COUNTER_COLUMNS,
    H16_THRESHOLDS,
    MODES as E16_MODES,
    TIER_POLICIES,
    counter_table,
    ratio_table,
    verdicts as e16_verdicts,
)
from benchmark.experiments_trace_coarse_posthoc import (
    H16B_THRESHOLDS,
    MODES as E16B_MODES,
    SHUFFLE_MODE,
    verdicts as e16b_verdicts,
)

E16_RUNS = Path("docs-4v4/results-v2/trace-coarse/runs.csv")
E16_ARCHIVED = Path("docs-4v4/results-v2/trace-coarse/summary.json")
E16_OUT = Path("docs-4v4/results-v2/trace-coarse")
E16B_RUNS = Path("docs-4v4/results-v2/trace-coarse-posthoc/runs.csv")
E16B_ARCHIVED = Path("docs-4v4/results-v2/trace-coarse-posthoc/summary.json")
E16B_OUT = Path("docs-4v4/results-v2/trace-coarse-posthoc")

COMMON_BASELINE_ARM = "default"
# E16 / E16b 的归档 share 按 4 位小数写出（round(share, 4)），因此容差取 1e-4。
A_TOLERANCE = 1e-4
E15_TOLERANCE = 1e-4

ShareKey = Tuple[str, float, str, str, str]


def load_runs(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for record in csv.DictReader(handle):
            row: Dict[str, Any] = dict(record)
            row["seed"] = int(record["seed"])
            row["utilization"] = float(record["utilization"])
            row["mean_response_s"] = float(record["mean_response_s"])
            for column in COUNTER_COLUMNS:
                if column not in record:
                    continue
                text = (record[column] or "").strip()
                row[column] = float(text) if text else None
            rows.append(row)
    return rows


def build_share_rows(ratios: Dict[Tuple[str, float, str, str, str], Dict[int, float]],
                     cells: List[Tuple[str, float]],
                     modes: Tuple[str, ...],
                     baseline_arm: Optional[str]) -> List[Dict[str, Any]]:
    """与 E16 / E16b 的 `share_rows` 同构，只把 flat 基线参数化。"""
    rows: List[Dict[str, Any]] = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            oracle = ratios[(trace_name, utilization, "oracle_shortest", "none", "tier_independent")]
            seeds = sorted(oracle)
            oracle_ratio = fmean(oracle[seed] for seed in seeds)
            for arm_id in ARM_IDS:
                source = arm_id if baseline_arm is None else baseline_arm
                flat = ratios[(trace_name, utilization, policy, source, "flat")]
                if sorted(flat) != seeds:
                    raise SystemExit(f"[sens16] 种子集合不一致：{trace_name} {utilization} "
                                     f"{policy} {source}")
                flat_ratio = fmean(flat[seed] for seed in seeds)
                denominator = flat_ratio - oracle_ratio
                for mode in modes[1:]:
                    values = ratios[(trace_name, utilization, policy, arm_id, mode)]
                    if sorted(values) != seeds:
                        raise SystemExit(f"[sens16] 种子集合不一致：{trace_name} {utilization} "
                                         f"{policy} {arm_id} {mode}")
                    mode_ratio = fmean(values[seed] for seed in seeds)
                    share = (flat_ratio - mode_ratio) / denominator if denominator > 0 else None
                    rows.append({
                        "trace": trace_name,
                        "utilization": utilization,
                        "policy": policy,
                        "arm": arm_id,
                        "mode": mode,
                        "flat_ratio": round(flat_ratio, 4),
                        "mode_ratio": round(mode_ratio, 4),
                        "oracle_ratio": round(oracle_ratio, 4),
                        "oracle_gap": round(denominator, 4),
                        "share": None if share is None else round(share, 4),
                        "_share": share,
                    })
    return rows


def index_rows(rows: List[Dict[str, Any]]) -> Dict[ShareKey, Dict[str, Any]]:
    return {(row["trace"], float(row["utilization"]), row["policy"], row["arm"], row["mode"]): row
            for row in rows}


def check_archived(rows_a: List[Dict[str, Any]], archived_path: Path) -> Dict[str, Any]:
    archived = json.loads(archived_path.read_text(encoding="utf-8"))["share"]
    mine = index_rows(rows_a)
    worst = 0.0
    compared = 0
    mismatched: List[List[Any]] = []
    for row in archived:
        key = (row["trace"], float(row["utilization"]), row["policy"], row["arm"], row["mode"])
        item = mine.get(key)
        if item is None:
            mismatched.append([*key, "missing"])
            continue
        theirs = row["share"]
        ours = item["_share"]
        if theirs is None or ours is None:
            if (theirs is None) != (ours is None):
                mismatched.append([*key, ours, theirs])
            continue
        compared += 1
        difference = abs(ours - float(theirs))
        worst = max(worst, difference)
        if difference > A_TOLERANCE:
            mismatched.append([*key, ours, theirs])
    if len(mine) != len(archived):
        mismatched.append(["row_count", len(mine), len(archived)])
    return {"cells_compared": compared, "rows_archived": len(archived), "max_abs_diff": worst,
            "mismatched": mismatched, "tolerance": A_TOLERANCE,
            "passed": not mismatched and worst <= A_TOLERANCE}


def check_e15(rows_b: List[Dict[str, Any]]) -> Dict[str, Any]:
    reference = parse_e15_table()
    mine = index_rows(rows_b)
    worst = 0.0
    compared = 0
    mismatched: List[List[Any]] = []
    for (trace_name, utilization, policy), values in sorted(reference.items()):
        item = mine.get((trace_name, utilization, policy, COMMON_BASELINE_ARM, "tiered"))
        if item is None or item["_share"] is None:
            mismatched.append([trace_name, utilization, policy, "missing"])
            continue
        compared += 1
        difference = abs(item["_share"] - values["share_tiered"])
        worst = max(worst, difference)
        if difference > E15_TOLERANCE:
            mismatched.append([trace_name, utilization, policy, item["_share"],
                               values["share_tiered"]])
    return {"cells_compared": compared, "max_abs_diff": worst, "mismatched": mismatched,
            "tolerance": E15_TOLERANCE, "passed": not mismatched and worst <= E15_TOLERANCE}


def _fmt(value: Optional[float]) -> str:
    return "—" if value is None else f"{value:.4f}"


def _verdict_rows(payload_a: Dict[str, Any], payload_b: Dict[str, Any],
                  thresholds: Dict[str, int]) -> List[str]:
    lines = ["| 假设 | A 命中 | B 命中 | 门槛 | A 结论 | B 结论 |", "| --- | --- | --- | --- | --- | --- |"]
    for name in thresholds:
        left, right = payload_a[name], payload_b[name]
        lines.append(f"| {name} | {left['hits']}/{left['cells']} | {right['hits']}/{right['cells']} | "
                     f"{left['threshold']}/{left['cells']} | "
                     f"{'通过' if left['passed'] else '未通过'} | "
                     f"{'通过' if right['passed'] else '未通过'} |")
    return lines


def render_e16(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    add("# E16 份额基线口径的敏感性重算（不新增仿真）")
    add("")
    add("计划与背景：`docs-4v4/results-v2/AUDIT_v2.md` §X5（写于本次重算之前）。")
    add("数据：`docs-4v4/results-v2/trace-coarse/runs.csv`（2080 行，已归档）。")
    add("")
    add("## 一、校验")
    add("")
    add("| 校验 | 结果 |")
    add("| --- | --- |")
    a = payload["check_archived"]
    add(f"| 1 口径 A 逐格复现已归档 `summary.json` 的 share | rows={a['rows_archived']} "
        f"cells={a['cells_compared']} max_abs_diff={a['max_abs_diff']:.3e} passed={a['passed']} |")
    b = payload["check_e15"]
    add(f"| 2 口径 B 的 default 臂 `tiered` 逐格复现 E15 第三节的 `share_tiered` | "
        f"cells={b['cells_compared']} max_abs_diff={b['max_abs_diff']:.3e} passed={b['passed']} |")
    add("")
    add("## 二、判定对比（A = as-run 每臂基线；B = 共同基线）")
    add("")
    lines.extend(_verdict_rows(payload["verdicts_a"], payload["verdicts_b"], H16_THRESHOLDS))
    add("")
    add("只报告的 shortest 单策略计数（不改变门槛）：")
    add("")
    add("| 假设 | A shortest | B shortest |")
    add("| --- | --- | --- |")
    for name in H16_THRESHOLDS:
        left = payload["verdicts_a"][f"{name}_shortest_only"]
        right = payload["verdicts_b"][f"{name}_shortest_only"]
        add(f"| {name} | {left['hits']}/{left['cells']} | {right['hits']}/{right['cells']} |")
    add("")
    add("## 三、H16.3（跨臂比较，唯一基线敏感的判据）明细")
    add("")
    add("`delta = share(tiered) − share(coarse3)`；命中条件 `delta_b1024 > delta_default`。")
    add("")
    add("| trace | ρ | policy | delta_default(A) | delta_b1024(A) | delta_default(B) | "
        "delta_b1024(B) | A hit | B hit |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    detail_a = {(item["trace"], item["utilization"], item["policy"]): item
                for item in payload["verdicts_a"]["H16.3"]["detail"]}
    for item in payload["verdicts_b"]["H16.3"]["detail"]:
        key = (item["trace"], item["utilization"], item["policy"])
        left = detail_a[key]
        add(f"| `{item['trace']}` | {item['utilization']} | {item['policy']} | "
            f"{_fmt(left['delta_default'])} | {_fmt(left['delta_b1024'])} | "
            f"{_fmt(item['delta_default'])} | {_fmt(item['delta_b1024'])} | "
            f"{left['hit']} | {item['hit']} |")
    add("")
    add("## 四、b1024 臂份额明细（报告 5.17 结果三引用的量）")
    add("")
    add("| trace | ρ | policy | mode | share_A | share_B |")
    add("| --- | --- | --- | --- | --- | --- |")
    for row in payload["b1024_rows"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['mode']} | "
            f"{_fmt(row['share_a'])} | {_fmt(row['share_b'])} |")
    add("")
    add("## 五、局限")
    add("")
    for item in payload["limits"]:
        add(f"- {item}")
    return "\n".join(lines) + "\n"


def render_e16b(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    add("# E16b 份额基线口径的敏感性重算（不新增仿真）")
    add("")
    add("计划与背景：`docs-4v4/results-v2/AUDIT_v2.md` §X5（写于本次重算之前）。")
    add("数据：`docs-4v4/results-v2/trace-coarse-posthoc/runs.csv`（1440 行，已归档）。")
    add("")
    add("## 一、校验")
    add("")
    add("| 校验 | 结果 |")
    add("| --- | --- |")
    a = payload["check_archived"]
    add(f"| 1 口径 A 逐格复现已归档 `summary.json` 的 share | rows={a['rows_archived']} "
        f"cells={a['cells_compared']} max_abs_diff={a['max_abs_diff']:.3e} passed={a['passed']} |")
    add(f"| 2 default 臂份额在 A / B 下逐位相同（判据只用 default 臂） | "
        f"cells={payload['default_identical_cells']} "
        f"max_abs_diff={payload['default_max_abs_diff']:.3e} "
        f"passed={payload['default_identical']} |")
    add("")
    add("## 二、判定对比（判据只用 default 臂，预期完全相同）")
    add("")
    lines.extend(_verdict_rows(payload["verdicts_a"], payload["verdicts_b"], H16B_THRESHOLDS))
    add("")
    add("## 三、b1024 臂（只作一致性报告，不在判据内）的差值符号")
    add("")
    add("`delta = share(coarse3) − share(coarse3_shuffle)`；同臂跨模式差值的符号在两种口径下"
        "理论上不变（分子与基线无关），此处实测确认。")
    add("")
    add("| trace | ρ | policy | delta_A | delta_B | A 符号 | B 符号 | 符号一致 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in payload["b1024_deltas"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | "
            f"{_fmt(row['delta_a'])} | {_fmt(row['delta_b'])} | {row['sign_a']} | "
            f"{row['sign_b']} | {row['sign_match']} |")
    add("")
    add("## 四、局限")
    add("")
    for item in payload["limits"]:
        add(f"- {item}")
    return "\n".join(lines) + "\n"


def run_e16() -> Dict[str, Any]:
    runs = load_runs(E16_RUNS)
    ratios = ratio_table(runs)
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows_a = build_share_rows(ratios, cells, E16_MODES, None)
    rows_b = build_share_rows(ratios, cells, E16_MODES, COMMON_BASELINE_ARM)

    check_a = check_archived(rows_a, E16_ARCHIVED)
    print(f"[sens16] archived check: rows={check_a['rows_archived']} "
          f"cells={check_a['cells_compared']} max_abs_diff={check_a['max_abs_diff']:.3e} "
          f"passed={check_a['passed']}")
    if not check_a["passed"]:
        raise SystemExit("[sens16] 口径 A 与已归档结果不一致，中止（未写出任何结果）")

    check_b = check_e15(rows_b)
    print(f"[sens16] e15 check: cells={check_b['cells_compared']} "
          f"max_abs_diff={check_b['max_abs_diff']:.3e} passed={check_b['passed']}")
    if not check_b["passed"]:
        raise SystemExit("[sens16] 口径 B 未能复现 E15 的口径，中止（未写出任何结果）")

    counters = counter_table(runs)
    verdicts_a = e16_verdicts(rows_a, counters)
    verdicts_b = e16_verdicts(rows_b, counters)
    for name in H16_THRESHOLDS:
        left, right = verdicts_a[name], verdicts_b[name]
        print(f"[sens16] {name}: A={left['hits']}/{left['cells']} passed={left['passed']} | "
              f"B={right['hits']}/{right['cells']} passed={right['passed']} | "
              f"threshold={left['threshold']}")

    index_a = index_rows(rows_a)
    index_b = index_rows(rows_b)
    b1024_rows = []
    for key in sorted(index_a):
        if key[3] != "b1024":
            continue
        b1024_rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "mode": key[4],
            "share_a": index_a[key]["_share"],
            "share_b": index_b[key]["_share"],
        })

    payload = {
        "check_archived": check_a,
        "check_e15": check_b,
        "verdicts_a": verdicts_a,
        "verdicts_b": verdicts_b,
        "b1024_rows": b1024_rows,
        "limits": [
            "本节只做口径重算，不新增任何仿真；所有原始行来自已归档的 runs.csv。",
            "口径 B 与 E14/E15/E18 一致；口径 A 是 E16 的原始实现。两者都如实保留。",
            "H16.1 / H16.2 / H16.4 / H16.5 的判据只用 default 臂，其 flat 基线在两种口径下相同，"
            "因此命中数不变；H16.3 是跨臂比较，命中数可能变化。",
            "门槛 12/16、8/16 与 12/16 未因结果修改；若某假设在口径 B 下翻转，按翻转如实报告。",
            "报告 5.17 中引用的 b1024 绝对份额依赖基线，需按第四节改写。",
        ],
    }
    E16_OUT.mkdir(parents=True, exist_ok=True)
    (E16_OUT / "sensitivity_baseline.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (E16_OUT / "sensitivity_baseline.md").write_text(render_e16(payload), encoding="utf-8")
    print(f"[sens16] wrote {E16_OUT / 'sensitivity_baseline.md'}")
    return payload


def run_e16b() -> Dict[str, Any]:
    runs = load_runs(E16B_RUNS)
    ratios = ratio_table(runs)
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows_a = build_share_rows(ratios, cells, E16B_MODES, None)
    rows_b = build_share_rows(ratios, cells, E16B_MODES, COMMON_BASELINE_ARM)

    check_a = check_archived(rows_a, E16B_ARCHIVED)
    print(f"[sens16b] archived check: rows={check_a['rows_archived']} "
          f"cells={check_a['cells_compared']} max_abs_diff={check_a['max_abs_diff']:.3e} "
          f"passed={check_a['passed']}")
    if not check_a["passed"]:
        raise SystemExit("[sens16b] 口径 A 与已归档结果不一致，中止（未写出任何结果）")

    index_a = index_rows(rows_a)
    index_b = index_rows(rows_b)
    default_worst = 0.0
    default_cells = 0
    for key, row in index_a.items():
        if key[3] != COMMON_BASELINE_ARM:
            continue
        default_cells += 1
        left, right = row["_share"], index_b[key]["_share"]
        if left is None or right is None:
            if (left is None) != (right is None):
                raise SystemExit(f"[sens16b] default 臂份额 None 不一致：{key}")
            continue
        default_worst = max(default_worst, abs(left - right))
    default_identical = default_worst == 0.0
    print(f"[sens16b] default arm identical: cells={default_cells} "
          f"max_abs_diff={default_worst:.3e} passed={default_identical}")

    counters = counter_table(runs)
    verdicts_a = e16b_verdicts(rows_a, counters)
    verdicts_b = e16b_verdicts(rows_b, counters)
    for name in H16B_THRESHOLDS:
        left, right = verdicts_a[name], verdicts_b[name]
        print(f"[sens16b] {name}: A={left['hits']}/{left['cells']} passed={left['passed']} | "
              f"B={right['hits']}/{right['cells']} passed={right['passed']} | "
              f"threshold={left['threshold']}")

    b1024_deltas = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            coarse_a = index_a[(trace_name, utilization, policy, "b1024", "coarse3")]["_share"]
            shuffle_a = index_a[(trace_name, utilization, policy, "b1024", SHUFFLE_MODE)]["_share"]
            coarse_b = index_b[(trace_name, utilization, policy, "b1024", "coarse3")]["_share"]
            shuffle_b = index_b[(trace_name, utilization, policy, "b1024", SHUFFLE_MODE)]["_share"]
            if None in (coarse_a, shuffle_a, coarse_b, shuffle_b):
                continue
            delta_a = coarse_a - shuffle_a
            delta_b = coarse_b - shuffle_b
            sign_a = "正" if delta_a > 0 else ("负" if delta_a < 0 else "零")
            sign_b = "正" if delta_b > 0 else ("负" if delta_b < 0 else "零")
            b1024_deltas.append({
                "trace": trace_name, "utilization": utilization, "policy": policy,
                "delta_a": delta_a, "delta_b": delta_b, "sign_a": sign_a, "sign_b": sign_b,
                "sign_match": sign_a == sign_b,
            })

    payload = {
        "check_archived": check_a,
        "default_identical": default_identical,
        "default_identical_cells": default_cells,
        "default_max_abs_diff": default_worst,
        "verdicts_a": verdicts_a,
        "verdicts_b": verdicts_b,
        "b1024_deltas": b1024_deltas,
        "limits": [
            "本节只做口径重算，不新增任何仿真；所有原始行来自已归档的 runs.csv。",
            "E16b 的三条判据只用 default 臂，其 flat 基线在两种口径下相同，因此判定不变；"
            "b1024 臂只作一致性报告。",
            "同臂跨模式差值的符号在两种口径下不变（分子与基线无关），幅度按 1/(flat − oracle) 缩放；"
            "第三节实测确认符号一致。",
            "报告 5.18 中引用的 b1024 差值幅度（−0.326~−0.868）依赖基线，需按第三节改写。",
        ],
    }
    E16B_OUT.mkdir(parents=True, exist_ok=True)
    (E16B_OUT / "sensitivity_baseline.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (E16B_OUT / "sensitivity_baseline.md").write_text(render_e16b(payload), encoding="utf-8")
    print(f"[sens16b] wrote {E16B_OUT / 'sensitivity_baseline.md'}")
    return payload


def main() -> int:
    run_e16()
    run_e16b()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
