"""E16b：粗档位的**划分**与**标签语义**哪个起作用（离线、确定性；E16 的事后探索）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E16b（写于 E16 结果之后、E16b 运行之前）。
E16b 的全部假设都是**探索性**的：E16b 是在看到 E16 结果之后设计的，不能加强任何验证性结论。

E16 暴露的退化：`coarse3` 与 `coarse3_perm` 在 320 对行、全部列上逐位相同（置换只改键名，
不改划分；估计器逐键学组均值，`shortest` 只消费排序、`hrrn` 消费组均值，都对键名不敏感），
因此 E16 的 H16.2 / H16.4 **不可判定**（不是"未通过"）。E16b 用 `coarse3_shuffle` 把
"键空间相同但划分被破坏"做成可判定的对照：声明值多重集与 `coarse3` 逐位相同（这正是 E16
预注册原文想要、但在 `caps[π(b)]` 构造下不可满足的校验 5），键空间相同，但声明值与请求的
真实 output 独立。

产物：`docs-4v4/results-v2/trace-coarse-posthoc/{runs.csv,summary.json,summary.md}`。
"""

import argparse
import csv
import hashlib
import json
import random
from collections import Counter
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Tuple

from benchmark.experiments_trace_coarse import (
    ARMS,
    ARM_IDS,
    COUNTER_COLUMNS,
    TOLERANCE,
    coarse_caps,
    counter_table,
    declared_tokens,
    draw_permutation,
    make_predictor,
    predictor_table,
    ratio_table,
    with_mode_e16,
)
from benchmark.experiments_trace_tier import (
    PREDICTOR_KIND,
    TIER_INDEPENDENT,
    TIER_POLICIES,
    TRACES,
    UTILIZATIONS,
    diagnostics,
)
from benchmark.trace_replay import Request, make_scenario, read_trace, replay

E16_RUNS = Path("docs-4v4/results-v2/trace-coarse/runs.csv")
MODES = ("flat", "coarse3", "coarse3_perm", "coarse3_shuffle")
SHUFFLE_MODE = "coarse3_shuffle"
H16B_THRESHOLDS = {"H16b.1": 12, "H16b.2": 12, "H16b.3": 12}
H16B_2_BAND = 0.10
H16B_3_TOLERANCE = 0.05
IDENTITY_COLUMNS = ("trace", "seed", "utilization", "policy", "mode", "arm")


def _number(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _text(value: Any) -> str:
    return "" if value is None else str(value)


def draw_shuffle(trace_name: str, seed: int, size: int) -> List[int]:
    """位置置换 σ；RNG 种子 = sha256 前 8 字节，与 E16 的 `draw_permutation` 同一写法。"""
    digest = hashlib.sha256(f"e16b:{trace_name}:{seed}:coarse3_shuffle".encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))
    order = list(range(size))
    rng.shuffle(order)
    return order


def declared_shuffle(requests: List[Request], caps: Tuple[int, int, int],
                     order: List[int]) -> List[int]:
    declared = declared_tokens(requests, "coarse3", caps, (0, 1, 2))
    return [declared[order[index]] for index in range(len(declared))]


def with_mode_e16b(requests: List[Request], mode: str, trace_name: str, seed: int,
                   caps: Tuple[int, int, int], perm: Tuple[int, int, int],
                   order: List[int]) -> List[Request]:
    if mode in ("flat", "coarse3", "coarse3_perm"):
        return with_mode_e16(requests, mode, trace_name, seed, caps, perm)
    if mode == SHUFFLE_MODE:
        tokens = declared_shuffle(requests, caps, order)
        return [Request(item.index, item.arrival, item.context, item.output, item.service, value)
                for item, value in zip(requests, tokens)]
    raise ValueError(f"unknown mode: {mode}")


def compare_e16(runs: List[Dict[str, Any]],
                reference: Dict[Tuple[str, int, float, str, str, str], Dict[str, str]]) -> Dict[str, Any]:
    """与 E16 归档的 runs.csv 逐行比对（键含 arm，其余列全部比对，含 perm）。"""
    compared = 0
    rows = 0
    missing: List[List[Any]] = []
    mismatched: List[List[Any]] = []
    worst = 0.0
    worst_at: Optional[List[Any]] = None
    for row in runs:
        key = (row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"],
               row["mode"], row["arm"])
        expected = reference.get(key)
        if expected is None:
            missing.append(list(key))
            continue
        rows += 1
        for column, value in row.items():
            if column in IDENTITY_COLUMNS or column not in expected:
                continue
            left, right = _number(value), _number(expected[column])
            if left is None and right is None:
                if _text(value) != _text(expected[column]):
                    mismatched.append([*key, column, _text(value), _text(expected[column])])
                continue
            if left is None or right is None:
                mismatched.append([*key, column, _text(value), _text(expected[column])])
                continue
            difference = abs(left - right)
            compared += 1
            if difference > worst:
                worst = difference
                worst_at = [*key, column]
    return {
        "rows_compared": rows,
        "values_compared": compared,
        "missing_rows": missing,
        "mismatched_values": mismatched,
        "max_abs_diff": worst,
        "worst_at": worst_at,
        "tolerance": TOLERANCE,
        "passed": not missing and not mismatched and worst <= TOLERANCE,
    }


def verify_degeneracy(runs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """复核 E16 的退化：`coarse3` 与 `coarse3_perm` 行逐位相同（除 mode/perm 两列）。"""
    index: Dict[Tuple[str, int, float, str, str], Dict[str, Any]] = {}
    for row in runs:
        if row["mode"] in ("coarse3", "coarse3_perm"):
            index[(row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"],
                   row["arm"], row["mode"])] = row
    pairs = 0
    differing: List[List[Any]] = []
    for key, coarse in index.items():
        if key[-1] != "coarse3":
            continue
        other = index.get((*key[:-1], "coarse3_perm"))
        if other is None:
            differing.append([*key[:-1], "missing"])
            continue
        pairs += 1
        for column, value in coarse.items():
            if column in ("mode", "perm"):
                continue
            if _text(value) != _text(other[column]):
                differing.append([*key[:-1], column, _text(value), _text(other[column])])
    return {
        "pairs": pairs,
        "differing_pairs": len(differing),
        "differing": differing[:50],
        "passed": pairs > 0 and not differing,
    }


def verify_independence(scenarios, capacity: int, caps_by_trace: Dict[str, Tuple[int, int, int]],
                        perms: Dict[Tuple[str, int], Tuple[int, int, int]],
                        orders: Dict[Tuple[str, int], List[int]]) -> Dict[str, Any]:
    """档位无关性：4 个模式下 `fifo` / `oracle_shortest` 的指标相同。"""
    comparisons = 0
    mismatches: List[List[Any]] = []
    for name, utilization, seed, requests, _ in scenarios:
        caps = caps_by_trace[name]
        perm = perms[(name, seed)]
        order = orders[(name, seed)]
        base_requests = with_mode_e16b(requests, "flat", name, seed, caps, perm, order)
        for policy in TIER_INDEPENDENT:
            base = replay(base_requests, policy, capacity)
            for mode in MODES[1:]:
                mode_requests = with_mode_e16b(requests, mode, name, seed, caps, perm, order)
                arm_ids: Tuple[Optional[str], ...] = ARM_IDS if policy == "fifo" else (None,)
                for arm_id in arm_ids:
                    other = replay(mode_requests, policy, capacity, predictor=make_predictor(arm_id))
                    comparisons += 1
                    if other != base:
                        mismatches.append([name, utilization, seed, policy, mode, arm_id])
    return {"comparisons": comparisons, "mismatches": mismatches, "passed": not mismatches}


def check_shuffle(scenarios, caps_by_trace: Dict[str, Tuple[int, int, int]],
                  perms: Dict[Tuple[str, int], Tuple[int, int, int]],
                  orders: Dict[Tuple[str, int], List[int]]) -> Dict[str, Any]:
    """校验 3（多重集逐位相同）与 4（只有 3 个声明值），并只报告标签正确率。"""
    requests_checked = 0
    multiset_mismatches: List[List[Any]] = []
    max_distinct = 0
    min_distinct = 10 ** 9
    below_output = 0
    same_as_coarse3 = 0
    expected_correct = 0.0
    for name, utilization, seed, requests, _ in scenarios:
        caps = caps_by_trace[name]
        perm = perms[(name, seed)]
        order = orders[(name, seed)]
        coarse = declared_tokens(requests, "coarse3", caps, perm)
        shuffled = declared_shuffle(requests, caps, order)
        if sorted(coarse) != sorted(shuffled):
            multiset_mismatches.append([name, utilization, seed])
        distinct = len(set(shuffled))
        max_distinct = max(max_distinct, distinct)
        min_distinct = min(min_distinct, distinct)
        counts = Counter(coarse)
        total = len(coarse)
        expected_correct += sum(value * (value - 1) for value in counts.values()) / (total * (total - 1))
        for item, left, right in zip(requests, coarse, shuffled):
            requests_checked += 1
            if right < item.output:
                below_output += 1
            if left == right:
                same_as_coarse3 += 1
    return {
        "requests_checked": requests_checked,
        "multiset_mismatches": multiset_mismatches,
        "min_distinct_declared": min_distinct,
        "max_distinct_declared": max_distinct,
        "shuffle_below_output": below_output,
        "shuffle_same_as_coarse3": same_as_coarse3,
        "shuffle_same_as_coarse3_rate": round(same_as_coarse3 / requests_checked, 6)
        if requests_checked else None,
        "shuffle_chance_rate": round(expected_correct / len(scenarios), 6) if scenarios else None,
        "passed": not multiset_mismatches and max_distinct <= 3,
    }


def share_rows(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    ratios = ratio_table(runs)
    cells = sorted({(row["trace"], row["utilization"]) for row in runs})
    rows: List[Dict[str, Any]] = []
    for trace_name, utilization in cells:
        for policy in TIER_POLICIES:
            oracle = ratios[(trace_name, utilization, "oracle_shortest", "none", "tier_independent")]
            seeds = sorted(oracle)
            oracle_ratio = fmean(oracle[seed] for seed in seeds)
            for arm_id in ARM_IDS:
                flat = ratios[(trace_name, utilization, policy, arm_id, "flat")]
                if sorted(flat) != seeds:
                    raise SystemExit(f"[e16b] 种子集合不一致：{trace_name} {utilization} {policy} {arm_id}")
                flat_ratio = fmean(flat[seed] for seed in seeds)
                denominator = flat_ratio - oracle_ratio
                for mode in MODES[1:]:
                    values = ratios[(trace_name, utilization, policy, arm_id, mode)]
                    if sorted(values) != seeds:
                        raise SystemExit(f"[e16b] 种子集合不一致：{trace_name} {utilization} "
                                         f"{policy} {arm_id} {mode}")
                    mode_ratio = fmean(values[seed] for seed in seeds)
                    share = (flat_ratio - mode_ratio) / denominator if denominator > 0 else None
                    per_seed = []
                    for seed in seeds:
                        seed_denominator = flat[seed] - oracle[seed]
                        per_seed.append((flat[seed] - values[seed]) / seed_denominator
                                        if seed_denominator > 0 else None)
                    valid = [value for value in per_seed if value is not None]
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
                        "share": round(share, 4) if share is not None else None,
                        "share_seed_median": round(median(valid), 4) if valid else None,
                        "seeds_better_than_flat": sum(1 for seed in seeds if values[seed] < flat[seed]),
                        "seeds": len(seeds),
                        "_share": share,
                    })
    return rows


def _cell_verdict(cells: List[Dict[str, Any]], threshold: int) -> Dict[str, Any]:
    hits = sum(1 for item in cells if item["hit"])
    return {
        "cells": len(cells),
        "hits": hits,
        "threshold": threshold,
        "passed": hits >= threshold,
        "detail": cells,
    }


def verdicts(share: List[Dict[str, Any]], counters: List[Dict[str, Any]]) -> Dict[str, Any]:
    index = {(row["trace"], row["utilization"], row["policy"], row["arm"], row["mode"]): row
             for row in share}
    hit_rate = {(row["trace"], row["utilization"], row["policy"], row["arm"], row["mode"]):
                row["key_hit_rate"] for row in counters}
    cells = sorted({(row["trace"], row["utilization"], row["policy"]) for row in share})
    result: Dict[str, Any] = {}

    def _share(trace_name, utilization, policy, arm_id, mode) -> Optional[float]:
        return index[(trace_name, utilization, policy, arm_id, mode)]["_share"]

    h1, h2, h3 = [], [], []
    max_hit_gap = 0.0
    for trace_name, utilization, policy in cells:
        coarse3 = _share(trace_name, utilization, policy, "default", "coarse3")
        shuffled = _share(trace_name, utilization, policy, "default", SHUFFLE_MODE)
        h1.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "share_coarse3": None if coarse3 is None else round(coarse3, 4),
            "share_coarse3_shuffle": None if shuffled is None else round(shuffled, 4),
            "hit": coarse3 is not None and shuffled is not None and shuffled < coarse3,
        })
        h2.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "share_coarse3_shuffle": None if shuffled is None else round(shuffled, 4),
            "band": H16B_2_BAND,
            "hit": shuffled is not None and abs(shuffled) <= H16B_2_BAND,
        })
        coarse3_rate = hit_rate[(trace_name, utilization, policy, "default", "coarse3")]
        shuffle_rate = hit_rate[(trace_name, utilization, policy, "default", SHUFFLE_MODE)]
        if coarse3_rate is not None and shuffle_rate is not None:
            max_hit_gap = max(max_hit_gap, abs(coarse3_rate - shuffle_rate))
        h3.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "key_hit_rate_coarse3": coarse3_rate,
            "key_hit_rate_coarse3_shuffle": shuffle_rate,
            "hit": coarse3_rate is not None and shuffle_rate is not None
                   and shuffle_rate >= coarse3_rate - H16B_3_TOLERANCE,
        })

    for name, items in (("H16b.1", h1), ("H16b.2", h2), ("H16b.3", h3)):
        result[name] = _cell_verdict(items, H16B_THRESHOLDS[name])
        shortest = [item for item in items if item["policy"] == "shortest"]
        result[f"{name}_shortest_only"] = {
            "cells": len(shortest),
            "hits": sum(1 for item in shortest if item["hit"]),
            "note": "只报告的敏感性（shortest 单策略的 8 格），不改变预注册门槛",
        }
    result["key_hit_rate_max_abs_gap"] = max_hit_gap
    return result


def render(summary: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    design = summary["design"]
    add("# E16b 粗档位的划分与标签语义哪个起作用（E16 的事后探索）")
    add("")
    add("预注册：`docs-4v4/results-v2/PREREG_v2.md` §E16b（写于 **E16 结果之后**、E16b 运行之前）。")
    add("")
    add("**性质**：E16b 是在看到 E16 结果之后设计的补充实验，全部假设为**探索性**，不能加强任何"
        "验证性结论；它只做两件事——把 E16 里因构造退化而**不可判定**的 H16.2 / H16.4 换成可判定"
        "的形式，并检验 E18 机制解释的边界。")
    add("")
    add("## 一、设计与构造")
    add("")
    add(f"- 场景：{design['scenarios']} 个（{design['traces']} 条 trace × ρ∈{design['utilizations']} "
        f"× {design['seeds']} 种子），每场景 {design['requests']} 请求、capacity {design['capacity']}；"
        "与 E16 完全相同。")
    add(f"- 模式（{len(MODES)}）：`{'`、`'.join(MODES)}`。")
    add(f"- 臂（{len(ARMS)}）：" + "；".join(
        f"`{arm['id']}` = `CountingPredictor(cold_start_ms=500.0, token_bucket={arm['token_bucket']}, "
        f"window={arm['window']})`" for arm in ARMS) + "。")
    add(f"- 运行数：{design['runs']} = {design['scenarios']} 场景 × "
        f"（{len(TIER_INDEPENDENT)} 参照 + {len(ARMS)} 臂 × {len(MODES)} 模式 × {len(TIER_POLICIES)} 策略）。")
    add("")
    add("### 1.1 `coarse3_shuffle` 的构造")
    add("")
    add("取 `coarse3` 的声明值列表 D（长度 = 请求数），按 (trace, seed) 抽取一个均匀随机位置置换 σ"
        "（RNG 种子 = `sha256(f\"e16b:{trace}:{seed}:coarse3_shuffle\")` 前 8 字节），声明值 = `D[σ(i)]`。"
        "于是：**声明值多重集与 `coarse3` 逐位相同**（这正是 E16 预注册原文想要、但在 `caps[π(b)]` "
        "构造下不可满足的校验 5）、键空间完全相同（同样只有 3 个输出档位），但**划分被破坏**——"
        "声明值与请求的真实 output 独立（受固定多重集约束）。")
    add("")
    add("## 二、校验（不通过即中止）")
    add("")
    e16 = summary["checks"]["e16_identity"]
    add(f"| 1 与 E16 归档逐位一致（flat / coarse3 / coarse3_perm + 参照行） | {e16['passed']} | "
        f"rows={e16['rows_compared']} values={e16['values_compared']} "
        f"missing={len(e16['missing_rows'])} mismatched={len(e16['mismatched_values'])} "
        f"max_abs_diff={e16['max_abs_diff']:.3e} |")
    degenerate = summary["checks"]["degeneracy"]
    add(f"| 2 退化复核（coarse3 与 coarse3_perm 逐位相同） | {degenerate['passed']} | "
        f"pairs={degenerate['pairs']} differing_pairs={degenerate['differing_pairs']} |")
    shuffle = summary["checks"]["shuffle"]
    add(f"| 3 声明值多重集逐位相同 | {not shuffle['multiset_mismatches']} | "
        f"multiset_mismatches={len(shuffle['multiset_mismatches'])} "
        f"requests={shuffle['requests_checked']} |")
    add(f"| 4 声明值只取 3 个不同值 | {shuffle['max_distinct_declared'] <= 3} | "
        f"distinct={shuffle['min_distinct_declared']}–{shuffle['max_distinct_declared']} |")
    independence = summary["checks"]["independence"]
    add(f"| 5 档位无关性（4 模式） | {independence['passed']} | "
        f"comparisons={independence['comparisons']} mismatches={len(independence['mismatches'])} |")
    counts = summary["checks"]["counts"]
    add(f"| 6 配置数与运行数（以运行时为准） | {counts['passed']} | modes={counts['modes']} "
        f"arms={counts['arms']} runs={counts['runs']} rows_written={counts['rows_written']} |")
    add("")
    add(f"只报告的补充量：`coarse3_shuffle` 中声明值低于真实 output 的请求数 = "
        f"{shuffle['shuffle_below_output']}（占 {shuffle['requests_checked']} 的 "
        f"{shuffle['shuffle_below_output'] / shuffle['requests_checked'] * 100:.1f}%）；"
        f"声明值恰与 `coarse3` 相同的请求数 = {shuffle['shuffle_same_as_coarse3']}"
        f"（实测 {shuffle['shuffle_same_as_coarse3_rate'] * 100:.1f}%），"
        f"而随机置换下“同值”的**边际期望率** = {shuffle['shuffle_chance_rate'] * 100:.1f}%——"
        "两者相等即说明**声明值与请求的真实档位统计独立**（标签正确率不高于碰巧）。"
        "这些量不参与任何判定。")
    add("")
    add("## 三、份额明细（share = (flat − mode)/(flat − oracle)）")
    add("")
    for arm_id in ARM_IDS:
        add(f"### 3.{ARM_IDS.index(arm_id) + 1} 臂 `{arm_id}`")
        add("")
        add("| trace | ρ | policy | mode | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | share | "
            "share_seed_median | seeds_better_than_flat |")
        add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        for row in summary["share"]:
            if row["arm"] != arm_id:
                continue
            add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['mode']} | "
                f"{row['flat_ratio']} | {row['mode_ratio']} | {row['oracle_ratio']} | "
                f"{row['oracle_gap']} | {row['share']} | {row['share_seed_median']} | "
                f"{row['seeds_better_than_flat']}/{row['seeds']} |")
        add("")
    add("## 四、判定（全部为探索性）")
    add("")
    for name in ("H16b.1", "H16b.2", "H16b.3"):
        block = summary["verdicts"][name]
        add(f"### {name}（探索性）")
        add("")
        add(f"- 命中 {block['hits']}/{block['cells']} 格，门槛 {block['threshold']}/{block['cells']}，"
            f"**{'通过' if block['passed'] else '未通过'}**。")
        extra = summary["verdicts"][f"{name}_shortest_only"]
        add(f"- 只报告的敏感性：shortest 单策略 {extra['hits']}/{extra['cells']} 格（不改变门槛）。")
        add("")
        add("| trace | ρ | policy | 判据量 | hit |")
        add("| --- | --- | --- | --- | --- |")
        for item in block["detail"]:
            fields = [f"{key}={value}" for key, value in item.items()
                      if key not in ("trace", "utilization", "policy", "hit")]
            add(f"| `{item['trace']}` | {item['utilization']} | {item['policy']} | "
                f"{'；'.join(fields)} | {item['hit']} |")
        add("")
    add(f"只报告量：`coarse3` 与 `coarse3_shuffle` 的 `key_hit_rate` 最大绝对差 = "
        f"{summary['verdicts']['key_hit_rate_max_abs_gap']:.6f}"
        f"（预注册门槛为差值 ≤ {H16B_3_TOLERANCE}）。")
    add("")
    add("## 五、预测器质量（只报告）")
    add("")
    add("| trace | ρ | policy | arm | mode | pred_mae_ms | pred_spearman | runs |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["predictor"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['arm']} | "
            f"{row['mode']} | {row['pred_mae_ms']} | {row['pred_spearman']} | {row['runs']} |")
    add("")
    add("## 六、计数器（只报告）")
    add("")
    add("| trace | ρ | policy | arm | mode | predict_calls | key_hits | global_fallbacks | "
        "cold_starts | distinct_keys | key_hit_rate | global_fallback_rate |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in summary["counters"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['arm']} | "
            f"{row['mode']} | {row['predict_calls']} | {row['key_hits']} | "
            f"{row['global_fallbacks']} | {row['cold_starts']} | {row['distinct_keys']} | "
            f"{row['key_hit_rate']} | {row['global_fallback_rate']} |")
    add("")
    add("## 七、局限")
    add("")
    for item in summary["limits"]:
        add(f"- {item}")
    add("")
    return "\n".join(lines)


LIMITS = [
    "E16b 是**事后探索**：设计在看到 E16 结果之后，全部假设为探索性，不能加强任何验证性结论。",
    "`coarse3_shuffle` 破坏的是**划分**（哪些请求共享同一个键），不是标签噪声：声明值多重集与"
    "`coarse3` 逐位相同、键空间相同，因此它是“同键空间、无信息”的对照，不是“标签噪声”的对照"
    "（后者由 E14 的 `tiered_noisy_*` 衡量）。",
    "`coarse3_shuffle` 按构造仍有约三成请求碰巧拿到与 `coarse3` 相同的声明值；该比例等于边际"
    "期望（见校验小节），因此声明值与真实档位**统计独立**，但它不是“0% 正确标签”。",
    "置换按 (trace, seed) 抽取、与 ρ 无关，因此同一条 trace 的 4 个 ρ 共享同一个打乱映射；"
    "跨 ρ 的比较不是独立样本。",
    "`coarse3` 的 caps 来自实验 trace 自身的输出三分位，是**构造**而不是可部署设计；"
    "本实验不把 `coarse3` / `coarse3_shuffle` 写成生产建议。",
    "`b1024` 臂只改 `token_bucket`（窗口固定 32），因为 E18 测得窗口方向的份额极差只有 0.014375；"
    "结论不能外推到“任何降低碎片化的手段”。",
    "所有份额都是相对 `fifo` 的响应时间比，oracle 差距很小的格（见 `oracle_gap` 列）上 share 的"
    "分母很小、噪声放大；逐种子中位数与 `seeds_better_than_flat` 一并给出。",
    "本实验是离线虚拟时间模拟：没有真实端点、没有网络抖动、没有限流。",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/trace-coarse-posthoc"))
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()

    traces = {name: read_trace(path) for name, path in TRACES.items()}
    trace_names = sorted(traces)
    caps_by_trace = {name: coarse_caps(traces[name]) for name in trace_names}
    perms = {(name, seed): draw_permutation(name, seed)
             for name in trace_names for seed in range(args.seeds)}
    orders = {(name, seed): draw_shuffle(name, seed, args.requests)
              for name in trace_names for seed in range(args.seeds)}

    reference_e16: Dict[Tuple[str, int, float, str, str, str], Dict[str, str]] = {}
    with E16_RUNS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            reference_e16[(row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"],
                           row["mode"], row["arm"])] = row

    scenarios = []
    for name in trace_names:
        for utilization in UTILIZATIONS:
            for seed in range(args.seeds):
                requests, rate = make_scenario(traces[name], seed, args.requests, utilization,
                                               args.capacity)
                scenarios.append((name, utilization, seed, requests, rate))
    print(f"[e16b] scenarios={len(scenarios)} traces={len(trace_names)} seeds={args.seeds} "
          f"requests={args.requests} capacity={args.capacity}")

    independence = verify_independence(scenarios, args.capacity, caps_by_trace, perms, orders)
    print(f"[e16b] tier independence: comparisons={independence['comparisons']} "
          f"mismatches={len(independence['mismatches'])} passed={independence['passed']}")
    if not independence["passed"]:
        raise SystemExit("[e16b] 档位无关性校验未通过，中止（未写出任何矩阵结果）")

    shuffle_check = check_shuffle(scenarios, caps_by_trace, perms, orders)
    print(f"[e16b] shuffle construction: requests={shuffle_check['requests_checked']} "
          f"multiset_mismatches={len(shuffle_check['multiset_mismatches'])} "
          f"distinct={shuffle_check['min_distinct_declared']}–{shuffle_check['max_distinct_declared']} "
          f"below_output={shuffle_check['shuffle_below_output']} "
          f"same_as_coarse3_rate={shuffle_check['shuffle_same_as_coarse3_rate']} "
          f"chance_rate={shuffle_check['shuffle_chance_rate']} passed={shuffle_check['passed']}")
    if not shuffle_check["passed"]:
        raise SystemExit("[e16b] shuffle 构造校验未通过，中止（未写出任何矩阵结果）")

    runs: List[Dict[str, Any]] = []
    for name, utilization, seed, requests, rate in scenarios:
        caps = caps_by_trace[name]
        perm = perms[(name, seed)]
        order = orders[(name, seed)]
        for policy in TIER_INDEPENDENT:
            records: List[Dict[str, Any]] = []
            metrics = replay(requests, policy, args.capacity, records=records)
            mae, rho = diagnostics(records)
            row: Dict[str, Any] = {
                "trace": name, "seed": seed, "utilization": utilization,
                "arrival_rps": round(rate, 4), "capacity": args.capacity,
                "policy": policy, "mode": "tier_independent", "arm": "none", "perm": "",
                "predictor_kind": PREDICTOR_KIND[policy], "token_bucket": None, "window": None,
                "pred_mae_ms": mae, "pred_spearman": rho,
            }
            for column in COUNTER_COLUMNS:
                row[column] = None
            runs.append({**row, **metrics})
        for arm in ARMS:
            for mode in MODES:
                mode_requests = with_mode_e16b(requests, mode, name, seed, caps, perm, order)
                for policy in TIER_POLICIES:
                    records = []
                    predictor = make_predictor(arm["id"])
                    metrics = replay(mode_requests, policy, args.capacity, records=records,
                                     predictor=predictor)
                    counters = predictor.counters()
                    mae, rho = diagnostics(records)
                    row = {
                        "trace": name, "seed": seed, "utilization": utilization,
                        "arrival_rps": round(rate, 4), "capacity": args.capacity,
                        "policy": policy, "mode": mode, "arm": arm["id"],
                        "perm": "".join(str(value) for value in perm)
                        if mode == "coarse3_perm" else "",
                        "predictor_kind": "duration",
                        "token_bucket": arm["token_bucket"], "window": arm["window"],
                        "pred_mae_ms": mae, "pred_spearman": rho,
                    }
                    for column in COUNTER_COLUMNS:
                        row[column] = counters.get(column)
                    runs.append({**row, **metrics})

    fields = list(runs[0])
    if any(list(row) != fields for row in runs):
        raise SystemExit("[e16b] 行字段顺序不一致，中止（未写出任何矩阵结果）")

    selected = [row for row in runs if row["mode"] != SHUFFLE_MODE]
    check_e16 = compare_e16(selected, reference_e16)
    print(f"[e16b] e16 identity: rows={check_e16['rows_compared']} "
          f"values={check_e16['values_compared']} missing={len(check_e16['missing_rows'])} "
          f"mismatched={len(check_e16['mismatched_values'])} "
          f"max_diff={check_e16['max_abs_diff']:.3e} passed={check_e16['passed']}")
    if not check_e16["passed"]:
        raise SystemExit("[e16b] 与 E16 归档的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    degeneracy = verify_degeneracy(runs)
    print(f"[e16b] degeneracy recheck: pairs={degeneracy['pairs']} "
          f"differing_pairs={degeneracy['differing_pairs']} passed={degeneracy['passed']}")
    if not degeneracy["passed"]:
        raise SystemExit("[e16b] 退化复核未通过，中止（未写出任何矩阵结果）")

    expected_runs = len(scenarios) * (len(TIER_INDEPENDENT)
                                      + len(ARMS) * len(MODES) * len(TIER_POLICIES))
    counts = {
        "modes": len(MODES),
        "arms": len(ARMS),
        "runs": expected_runs,
        "rows_written": len(runs),
        "passed": expected_runs == len(runs),
    }
    print(f"[e16b] counts: modes={counts['modes']} arms={counts['arms']} "
          f"runs={counts['runs']} rows_written={counts['rows_written']} passed={counts['passed']}")
    if not counts["passed"]:
        raise SystemExit("[e16b] 运行数与设计不符，中止（未写出任何矩阵结果）")

    args.out.mkdir(parents=True, exist_ok=True)
    runs_path = args.out / "runs.csv"
    with runs_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(runs)

    share = share_rows(runs)
    counters_rows = counter_table(runs)
    predictor_rows = predictor_table(runs)
    verdict_block = verdicts(share, counters_rows)

    summary: Dict[str, Any] = {
        "design": {
            "traces": len(trace_names),
            "utilizations": list(UTILIZATIONS),
            "seeds": args.seeds,
            "requests": args.requests,
            "capacity": args.capacity,
            "scenarios": len(scenarios),
            "runs": expected_runs,
            "modes": list(MODES),
            "arms": [dict(arm) for arm in ARMS],
            "policies": list(TIER_POLICIES),
            "reference_policies": list(TIER_INDEPENDENT),
        },
        "caps": [{"trace": name, "rows": len(traces[name]),
                  "c1": caps_by_trace[name][0], "c2": caps_by_trace[name][1],
                  "c3": caps_by_trace[name][2]} for name in trace_names],
        "checks": {
            "e16_identity": check_e16,
            "degeneracy": degeneracy,
            "shuffle": shuffle_check,
            "independence": independence,
            "counts": counts,
        },
        "share": [{key: value for key, value in row.items() if key != "_share"} for row in share],
        "predictor": predictor_rows,
        "counters": counters_rows,
        "verdicts": verdict_block,
        "limits": LIMITS,
    }
    (args.out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "summary.md").write_text(render(summary), encoding="utf-8")

    for name in ("H16b.1", "H16b.2", "H16b.3"):
        block = verdict_block[name]
        print(f"[e16b] {name}: hits={block['hits']}/{block['cells']} "
              f"threshold={block['threshold']} passed={block['passed']}")
    print(f"[e16b] key_hit_rate max abs gap = {verdict_block['key_hit_rate_max_abs_gap']:.6f}")
    print(f"[e16b] wrote {runs_path} rows={len(runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
