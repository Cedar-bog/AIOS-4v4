"""E16：trace 上的粗档位 —— 标签分辨率与键空间密度哪个占优（离线、确定性）。

预注册见 `docs-4v4/results-v2/PREREG_v2.md` §E16（写于实现之前、运行之前）。场景、到达、
服务时间、份额口径（逐种子比值之均值、以 `fifo` 归一）全部复用 E14/E15/E18，E16 只在
"声明的 `max_new_tokens`"与"预测器分桶"两维上变化。

产物：`docs-4v4/results-v2/trace-coarse/{runs.csv,summary.json,summary.md}`（不写逐请求记录）。
"""

import argparse
import csv
import hashlib
import itertools
import json
import random
from collections import Counter
from pathlib import Path
from statistics import fmean, median
from typing import Any, Dict, List, Optional, Tuple

from benchmark.experiments_trace_tier import (
    MODES as E14_MODES,
    PREDICTOR_KIND,
    TIER_INDEPENDENT,
    TIER_POLICIES,
    TRACES,
    UTILIZATIONS,
    diagnostics,
    with_mode,
)
from benchmark.experiments_trace_tier_ceiling import CountingPredictor
from benchmark.trace_replay import Request, make_scenario, read_trace, replay

E14_RUNS = Path("docs-4v4/results-v2/trace-tier/runs.csv")
E18_RUNS = Path("docs-4v4/results-v2/estimator-sweep/runs.csv")
E18_B1024_CONFIG = "dur_b1024_w32"
TOLERANCE = 1e-9

NEW_MODES = ("coarse3", "coarse3_perm")
MODES = E14_MODES + NEW_MODES
ARMS = (
    {"id": "default", "token_bucket": 256, "window": 32},
    {"id": "b1024", "token_bucket": 1024, "window": 32},
)
ARM_IDS = tuple(arm["id"] for arm in ARMS)
NON_IDENTITY_PERMS = tuple(perm for perm in itertools.permutations(range(3)) if perm != (0, 1, 2))
IDENTITY_COLUMNS = ("trace", "seed", "utilization", "policy", "mode", "arm", "perm")
COUNTER_COLUMNS = (
    "predict_calls", "key_hits", "global_fallbacks", "prior_fallbacks", "cold_starts",
    "distinct_keys", "observe_calls", "key_hit_rate", "global_fallback_rate",
    "prior_fallback_rate", "cold_start_rate",
)
H16_THRESHOLDS = {"H16.1": 12, "H16.2": 12, "H16.3": 8, "H16.4": 8, "H16.5": 12}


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


def coarse_caps(trace: List[Tuple[int, int]]) -> Tuple[int, int, int]:
    """过滤后全 trace 输出长度的三分位：`sorted[n//3] / sorted[2n//3] / sorted[-1]`。"""
    outputs = sorted(output for _, output in trace)
    count = len(outputs)
    return outputs[count // 3], outputs[(2 * count) // 3], outputs[-1]


def bucket_index(output: int, caps: Tuple[int, int, int]) -> int:
    for index, cap in enumerate(caps):
        if output <= cap:
            return index
    return len(caps) - 1


def draw_permutation(trace_name: str, seed: int) -> Tuple[int, int, int]:
    """从 5 个非恒等置换中均匀抽取；RNG 种子 = sha256 前 8 字节。"""
    digest = hashlib.sha256(f"e16:{trace_name}:{seed}:coarse3_perm".encode("utf-8")).digest()
    rng = random.Random(int.from_bytes(digest[:8], "big"))
    return NON_IDENTITY_PERMS[rng.randrange(len(NON_IDENTITY_PERMS))]


def declared_tokens(requests: List[Request], mode: str, caps: Tuple[int, int, int],
                    perm: Tuple[int, int, int]) -> List[int]:
    if mode == "coarse3":
        return [caps[bucket_index(item.output, caps)] for item in requests]
    if mode == "coarse3_perm":
        return [caps[perm[bucket_index(item.output, caps)]] for item in requests]
    raise ValueError(f"unknown mode: {mode}")


def with_mode_e16(requests: List[Request], mode: str, trace_name: str, seed: int,
                  caps: Tuple[int, int, int], perm: Tuple[int, int, int]) -> List[Request]:
    """E14 的 `with_mode` 只认自己的 4 个模式；E16 在外层包一层，不改 E14 的代码。"""
    if mode in E14_MODES:
        return with_mode(requests, mode, trace_name, seed)
    tokens = declared_tokens(requests, mode, caps, perm)
    return [Request(item.index, item.arrival, item.context, item.output, item.service, value)
            for item, value in zip(requests, tokens)]


def make_predictor(arm_id: Optional[str]) -> Optional[CountingPredictor]:
    if arm_id is None:
        return None
    arm = next(item for item in ARMS if item["id"] == arm_id)
    return CountingPredictor(cold_start_ms=500.0, token_bucket=arm["token_bucket"],
                             window=arm["window"])


def compare(selected: List[Dict[str, Any]],
            reference: Dict[Tuple[str, int, float, str, str], Dict[str, str]]) -> Dict[str, Any]:
    compared = 0
    rows = 0
    missing: List[List[Any]] = []
    mismatched: List[List[Any]] = []
    worst = 0.0
    worst_at: Optional[List[Any]] = None
    for row in selected:
        key = (row["trace"], int(row["seed"]), float(row["utilization"]), row["policy"], row["mode"])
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


def verify_independence(scenarios, capacity: int, caps_by_trace: Dict[str, Tuple[int, int, int]],
                        perms: Dict[Tuple[str, int], Tuple[int, int, int]]) -> Dict[str, Any]:
    """档位无关性：`fifo` / `oracle_shortest` 的指标与声明的 max_new_tokens 无关。

    `fifo` 在 6 个模式 × 2 个臂下校验；`oracle_shortest` 的预测器就是策略本身（`Oracle`），
    不存在"臂"，因此只按 6 个模式校验——这条偏离预注册字面写法，运行时如实记录。
    """
    comparisons = 0
    mismatches: List[List[Any]] = []
    for name, utilization, seed, requests, _ in scenarios:
        caps = caps_by_trace[name]
        perm = perms[(name, seed)]
        base_requests = with_mode_e16(requests, "flat", name, seed, caps, perm)
        for policy in TIER_INDEPENDENT:
            base = replay(base_requests, policy, capacity)
            for mode in MODES[1:]:
                mode_requests = with_mode_e16(requests, mode, name, seed, caps, perm)
                arm_ids: Tuple[Optional[str], ...] = ARM_IDS if policy == "fifo" else (None,)
                for arm_id in arm_ids:
                    other = replay(mode_requests, policy, capacity, predictor=make_predictor(arm_id))
                    comparisons += 1
                    if other != base:
                        mismatches.append([name, utilization, seed, policy, mode, arm_id])
    return {"comparisons": comparisons, "mismatches": mismatches, "passed": not mismatches}


def check_modes(scenarios, caps_by_trace: Dict[str, Tuple[int, int, int]],
                perms: Dict[Tuple[str, int], Tuple[int, int, int]]) -> Dict[str, Any]:
    """校验 4（上界）与修订后的校验 5（取值集合相同 + 计数向量是置换）。

    预注册原文要求"声明值多重集逐位相同"，但构造 `caps[π(b)]` 只在三个桶的请求数相等时
    才能满足，而 500 个请求分 3 桶不可能相等；首次运行据此中止。修订见 PREREG §E16
    "运行前修订（第二次）"。这里按修订后的形式校验，并把计数差与实测的"标签仍正确"比例
    作为只报告量返回。
    """
    requests_checked = 0
    bound_violations = 0
    max_distinct = 0
    min_distinct = 10 ** 9
    support_mismatches: List[List[Any]] = []
    count_mismatches: List[List[Any]] = []
    perm_below_output = 0
    label_correct = 0
    max_count_delta = 0
    count_rows: List[Dict[str, Any]] = []
    for name, utilization, seed, requests, _ in scenarios:
        caps = caps_by_trace[name]
        perm = perms[(name, seed)]
        declared = declared_tokens(requests, "coarse3", caps, perm)
        permuted = declared_tokens(requests, "coarse3_perm", caps, perm)
        for item, value in zip(requests, declared):
            requests_checked += 1
            if value < item.output:
                bound_violations += 1
        for item, value in zip(requests, permuted):
            if value < item.output:
                perm_below_output += 1
        label_correct += sum(1 for left, right in zip(declared, permuted) if left == right)
        distinct = len(set(declared))
        max_distinct = max(max_distinct, distinct)
        min_distinct = min(min_distinct, distinct)
        if set(declared) != set(permuted):
            support_mismatches.append([name, utilization, seed])
        coarse_counts = Counter(declared)
        perm_counts = Counter(permuted)
        if sorted(coarse_counts.values()) != sorted(perm_counts.values()):
            count_mismatches.append([name, utilization, seed])
        delta = max(abs(coarse_counts[value] - perm_counts[value]) for value in set(declared))
        max_count_delta = max(max_count_delta, delta)
        count_rows.append({
            "trace": name, "utilization": utilization, "seed": seed,
            "perm": "".join(str(value) for value in perm),
            "coarse3_counts": [coarse_counts[value] for value in caps],
            "coarse3_perm_counts": [perm_counts[value] for value in caps],
            "max_count_delta": delta,
        })
    return {
        "requests_checked": requests_checked,
        "bound_violations": bound_violations,
        "min_distinct_declared": min_distinct,
        "max_distinct_declared": max_distinct,
        "support_mismatches": support_mismatches,
        "count_permutation_mismatches": count_mismatches,
        "max_count_delta": max_count_delta,
        "count_rows": count_rows,
        "perm_below_output": perm_below_output,
        "perm_label_correct": label_correct,
        "perm_label_correct_rate": round(label_correct / requests_checked, 6) if requests_checked else None,
        "passed": (bound_violations == 0 and max_distinct <= 3
                   and not support_mismatches and not count_mismatches),
    }


def ratio_table(runs: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str, str], Dict[int, float]]:
    fifo = {(row["trace"], row["utilization"], row["seed"]): row["mean_response_s"]
            for row in runs if row["policy"] == "fifo"}
    table: Dict[Tuple[str, float, str, str, str], Dict[int, float]] = {}
    for row in runs:
        if row["policy"] == "fifo":
            continue
        key = (row["trace"], row["utilization"], row["policy"], row["arm"], row["mode"])
        table.setdefault(key, {})[int(row["seed"])] = (
            row["mean_response_s"] / fifo[(row["trace"], row["utilization"], row["seed"])])
    return table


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
                    raise SystemExit(f"[e16] 种子集合不一致：{trace_name} {utilization} {policy} {arm_id}")
                flat_ratio = fmean(flat[seed] for seed in seeds)
                denominator = flat_ratio - oracle_ratio
                for mode in MODES[1:]:
                    values = ratios[(trace_name, utilization, policy, arm_id, mode)]
                    if sorted(values) != seeds:
                        raise SystemExit(f"[e16] 种子集合不一致：{trace_name} {utilization} "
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


def counter_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] in ("none", "oracle"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["arm"],
                            row["mode"]), []).append(row)
    rows: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        entry: Dict[str, Any] = {"trace": key[0], "utilization": key[1], "policy": key[2],
                                 "arm": key[3], "mode": key[4], "runs": len(items)}
        for column in COUNTER_COLUMNS:
            values = [item[column] for item in items if item[column] is not None]
            entry[column] = round(fmean(values), 6) if values else None
        rows.append(entry)
    return rows


def predictor_table(runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    grouped: Dict[Tuple[str, float, str, str, str], List[Dict[str, Any]]] = {}
    for row in runs:
        if row["predictor_kind"] in ("none", "oracle"):
            continue
        grouped.setdefault((row["trace"], row["utilization"], row["policy"], row["arm"],
                            row["mode"]), []).append(row)
    rows: List[Dict[str, Any]] = []
    for key in sorted(grouped):
        items = grouped[key]
        mae = [item["pred_mae_ms"] for item in items if item["pred_mae_ms"] is not None]
        rho = [item["pred_spearman"] for item in items if item["pred_spearman"] is not None]
        rows.append({
            "trace": key[0], "utilization": key[1], "policy": key[2], "arm": key[3],
            "mode": key[4],
            "pred_mae_ms": round(fmean(mae), 3) if mae else None,
            "pred_spearman": round(fmean(rho), 4) if rho else None,
            "runs": len(items),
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

    h16_1, h16_2, h16_3, h16_4, h16_5 = [], [], [], [], []
    for trace_name, utilization, policy in cells:
        coarse3 = _share(trace_name, utilization, policy, "default", "coarse3")
        permuted = _share(trace_name, utilization, policy, "default", "coarse3_perm")
        tiered = _share(trace_name, utilization, policy, "default", "tiered")
        coarse3_b = _share(trace_name, utilization, policy, "b1024", "coarse3")
        tiered_b = _share(trace_name, utilization, policy, "b1024", "tiered")
        h16_1.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "share_coarse3": None if coarse3 is None else round(coarse3, 4),
            "share_tiered": None if tiered is None else round(tiered, 4),
            "hit": coarse3 is not None and tiered is not None and coarse3 <= tiered,
        })
        h16_2.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "share_coarse3": None if coarse3 is None else round(coarse3, 4),
            "share_coarse3_perm": None if permuted is None else round(permuted, 4),
            "hit": coarse3 is not None and permuted is not None and coarse3 > permuted,
        })
        default_delta = (None if tiered is None or coarse3 is None else tiered - coarse3)
        b1024_delta = (None if tiered_b is None or coarse3_b is None else tiered_b - coarse3_b)
        h16_3.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "delta_default": None if default_delta is None else round(default_delta, 4),
            "delta_b1024": None if b1024_delta is None else round(b1024_delta, 4),
            "hit": default_delta is not None and b1024_delta is not None and b1024_delta > default_delta,
        })
        h16_4.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "share_coarse3_perm": None if permuted is None else round(permuted, 4),
            "hit": permuted is not None and permuted < 0,
        })
        coarse3_rate = hit_rate[(trace_name, utilization, policy, "default", "coarse3")]
        tiered_rate = hit_rate[(trace_name, utilization, policy, "default", "tiered")]
        h16_5.append({
            "trace": trace_name, "utilization": utilization, "policy": policy,
            "key_hit_rate_coarse3": coarse3_rate,
            "key_hit_rate_tiered": tiered_rate,
            "hit": coarse3_rate is not None and tiered_rate is not None
                   and coarse3_rate >= tiered_rate,
        })

    for name, items in (("H16.1", h16_1), ("H16.2", h16_2), ("H16.3", h16_3),
                        ("H16.4", h16_4), ("H16.5", h16_5)):
        result[name] = _cell_verdict(items, H16_THRESHOLDS[name])
        shortest = [item for item in items if item["policy"] == "shortest"]
        result[f"{name}_shortest_only"] = {
            "cells": len(shortest),
            "hits": sum(1 for item in shortest if item["hit"]),
            "note": "只报告的敏感性（shortest 单策略的 8 格），不改变预注册门槛",
        }
    return result


def render(summary: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    design = summary["design"]
    add("# E16 trace 上的粗档位：标签分辨率与键空间密度哪个占优")
    add("")
    add("预注册：`docs-4v4/results-v2/PREREG_v2.md` §E16（写于实现之前、运行之前）。")
    add("口径：与 E14/E15/E18 完全相同的 80 个场景；只在“声明的 `max_new_tokens`”与“预测器分桶”"
        "两维变化；纯虚拟时间、确定性。")
    add("")
    add("## 一、设计与构造")
    add("")
    add(f"- 场景：{design['scenarios']} 个（{design['traces']} 条 trace × ρ∈{design['utilizations']} "
        f"× {design['seeds']} 种子），每场景 {design['requests']} 请求、capacity {design['capacity']}。")
    add(f"- 模式（{len(MODES)}）：`{'`、`'.join(MODES)}`；前 4 个直接复用 E14 的 `with_mode`。")
    add(f"- 臂（{len(ARMS)}）：" + "；".join(
        f"`{arm['id']}` = `CountingPredictor(cold_start_ms=500.0, token_bucket={arm['token_bucket']}, "
        f"window={arm['window']})`" for arm in ARMS) + "。")
    add(f"- 运行数：{design['runs']} = {design['scenarios']} 场景 × "
        f"（{len(TIER_INDEPENDENT)} 参照 + {len(ARMS)} 臂 × {len(MODES)} 模式 × {len(TIER_POLICIES)} 策略）。")
    add("")
    add("### 1.1 coarse3 的 caps（来自过滤后全 trace 输出长度的三分位）")
    add("")
    add("| trace | n | c1 | c2 | c3 |")
    add("| --- | --- | --- | --- | --- |")
    for item in summary["caps"]:
        add(f"| `{item['trace']}` | {item['rows']} | {item['c1']} | {item['c2']} | {item['c3']} |")
    add("")
    add("### 1.2 coarse3_perm 的置换抽取（按 (trace, seed)，与 ρ 无关）")
    add("")
    add(f"- 候选：5 个非恒等置换；恒等置换出现次数 = {summary['permutations']['identity_count']}。")
    add("- 抽到的置换分布：" + "，".join(
        f"`{key}`×{value}" for key, value in sorted(summary["permutations"]["distribution"].items())) + "。")
    add("")
    add("## 二、校验（不通过即中止）")
    add("")
    e14 = summary["checks"]["e14"]
    add(f"| 1 E14 逐位复现（default 臂 4 模式 + 参照行） | {e14['passed']} | rows={e14['rows_compared']} "
        f"values={e14['values_compared']} missing={len(e14['missing_rows'])} "
        f"mismatched={len(e14['mismatched_values'])} max_abs_diff={e14['max_abs_diff']:.3e} |")
    e18 = summary["checks"]["e18"]
    add(f"| 2 E18 逐位复现（b1024 臂 tiered 行 vs `{E18_B1024_CONFIG}`） | {e18['passed']} | "
        f"rows={e18['rows_compared']} values={e18['values_compared']} missing={len(e18['missing_rows'])} "
        f"mismatched={len(e18['mismatched_values'])} max_abs_diff={e18['max_abs_diff']:.3e} |")
    independence = summary["checks"]["independence"]
    add(f"| 3 档位无关性（fifo：6 模式 × 2 臂；oracle_shortest：6 模式） | {independence['passed']} | "
        f"comparisons={independence['comparisons']} mismatches={len(independence['mismatches'])} |")
    modes = summary["checks"]["modes"]
    add(f"| 4 coarse3 是上界且只有 3 个声明值 | {modes['bound_violations'] == 0 and modes['max_distinct_declared'] <= 3} | "
        f"requests={modes['requests_checked']} violations={modes['bound_violations']} "
        f"distinct={modes['min_distinct_declared']}–{modes['max_distinct_declared']} |")
    add(f"| 5 匹配键空间（取值集合相同 + 计数向量是置换；见运行前修订） | "
        f"{not modes['support_mismatches'] and not modes['count_permutation_mismatches']} | "
        f"support_mismatches={len(modes['support_mismatches'])} "
        f"count_mismatches={len(modes['count_permutation_mismatches'])} "
        f"max_count_delta={modes['max_count_delta']} |")
    add(f"| 6 置换抽取（恒等置换必须为 0） | {summary['permutations']['identity_count'] == 0} | "
        f"drawn={summary['permutations']['drawn']} identity={summary['permutations']['identity_count']} |")
    counts = summary["checks"]["counts"]
    add(f"| 7 配置数与运行数（以运行时为准） | {counts['passed']} | modes={counts['modes']} "
        f"arms={counts['arms']} runs={counts['runs']} rows_written={counts['rows_written']} |")
    add("")
    add(f"只报告的补充量：`coarse3_perm` 中声明值低于真实输出的请求数 = {modes['perm_below_output']}"
        f"（占 {modes['requests_checked']} 的 "
        f"{modes['perm_below_output'] / modes['requests_checked'] * 100:.1f}%）；"
        f"标签仍与 `coarse3` 相同的请求数 = {modes['perm_label_correct']}"
        f"（实测 {modes['perm_label_correct_rate'] * 100:.1f}%，预注册手算值 13% 有误、"
        f"正确期望为 20%，见运行前修订）；"
        f"两个模式计数向量的最大差 = {modes['max_count_delta']}（共 {modes['requests_checked']} 请求）。"
        "这些都是事后补充的诊断，不参与任何判定。")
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
    add("## 四、判定")
    add("")
    for name in ("H16.1", "H16.2", "H16.3", "H16.4", "H16.5"):
        block = summary["verdicts"][name]
        add(f"### {name}（{'验证性' if name in ('H16.1', 'H16.2') else '探索性'}）")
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
    "`coarse3` 的 caps 来自实验 trace 自身的输出三分位，是**构造**而不是可部署设计；"
    "本实验不把 `coarse3` 写成生产建议。",
    "`coarse3_perm` 只破坏“真值 → 标签”的对应：取值集合相同、计数向量是 `coarse3` 计数向量的"
    "一个置换（修订后的校验 5），但**边际分布不是逐位相同**——预注册原文要求的多重集逐位相同"
    "在构造上不可满足，见 PREREG §E16 的运行前修订与 AUDIT §W。",
    "`coarse3_perm` 按构造仍保留一部分正确标签（期望 20%，实测值见校验小节）；它衡量的是"
    "“标签错配”的代价，不是“标签噪声”的代价（后者由 E14 的 noisy 模式衡量）。",
    "`coarse3_perm` 的置换按 (trace, seed) 抽取、与 ρ 无关，因此同一条 trace 的 4 个 ρ 共享同一个"
    "错配映射；跨 ρ 的比较不是独立样本。",
    "`b1024` 臂只改 `token_bucket`（窗口固定 32），因为 E18 测得窗口方向的份额极差只有 0.014375；"
    "结论不能外推到“任何降低碎片化的手段”。",
    "所有份额都是相对 `fifo` 的响应时间比，oracle 差距很小的格（见 `oracle_gap` 列）上 share 的"
    "分母很小、噪声放大；逐种子中位数与 `seeds_better_than_flat` 一并给出。",
    "本实验是离线虚拟时间模拟：没有真实端点、没有网络抖动、没有限流；真实 API 上的档位可见性"
    "仍只能由 E7 类实验支撑。",
    "`oracle_shortest` 的预测器就是策略本身，不存在“臂”，因此校验 3 对它只按 6 个模式执行。",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/results-v2/trace-coarse"))
    parser.add_argument("--requests", type=int, default=500)
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--capacity", type=int, default=4)
    args = parser.parse_args()

    traces = {name: read_trace(path) for name, path in TRACES.items()}
    trace_names = sorted(traces)
    caps_by_trace = {name: coarse_caps(traces[name]) for name in trace_names}
    perms = {(name, seed): draw_permutation(name, seed)
             for name in trace_names for seed in range(args.seeds)}

    reference_e14: Dict[Tuple[str, int, float, str, str], Dict[str, str]] = {}
    with E14_RUNS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            reference_e14[(row["trace"], int(row["seed"]), float(row["utilization"]),
                           row["policy"], row["mode"])] = row
    reference_e18: Dict[Tuple[str, int, float, str, str], Dict[str, str]] = {}
    with E18_RUNS.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["config"] != E18_B1024_CONFIG:
                continue
            reference_e18[(row["trace"], int(row["seed"]), float(row["utilization"]),
                           row["policy"], row["mode"])] = row

    scenarios = []
    for name in trace_names:
        for utilization in UTILIZATIONS:
            for seed in range(args.seeds):
                requests, rate = make_scenario(traces[name], seed, args.requests, utilization,
                                               args.capacity)
                scenarios.append((name, utilization, seed, requests, rate))
    print(f"[e16] scenarios={len(scenarios)} traces={len(trace_names)} seeds={args.seeds} "
          f"requests={args.requests} capacity={args.capacity}")

    independence = verify_independence(scenarios, args.capacity, caps_by_trace, perms)
    print(f"[e16] tier independence: comparisons={independence['comparisons']} "
          f"mismatches={len(independence['mismatches'])} passed={independence['passed']}")
    if not independence["passed"]:
        raise SystemExit("[e16] 档位无关性校验未通过，中止（未写出任何矩阵结果）")

    modes_check = check_modes(scenarios, caps_by_trace, perms)
    print(f"[e16] mode construction: requests={modes_check['requests_checked']} "
          f"bound_violations={modes_check['bound_violations']} "
          f"distinct={modes_check['min_distinct_declared']}–{modes_check['max_distinct_declared']} "
          f"support_mismatches={len(modes_check['support_mismatches'])} "
          f"count_mismatches={len(modes_check['count_permutation_mismatches'])} "
          f"max_count_delta={modes_check['max_count_delta']} "
          f"label_correct_rate={modes_check['perm_label_correct_rate']} "
          f"passed={modes_check['passed']}")
    if not modes_check["passed"]:
        raise SystemExit("[e16] 模式构造校验未通过，中止（未写出任何矩阵结果）")

    identity_count = sum(1 for perm in perms.values() if perm == (0, 1, 2))
    print(f"[e16] permutations: drawn={len(perms)} identity={identity_count}")
    if identity_count:
        raise SystemExit("[e16] 抽到恒等置换，中止（未写出任何矩阵结果）")

    runs: List[Dict[str, Any]] = []
    for name, utilization, seed, requests, rate in scenarios:
        caps = caps_by_trace[name]
        perm = perms[(name, seed)]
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
                mode_requests = with_mode_e16(requests, mode, name, seed, caps, perm)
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
                        "perm": "".join(str(value) for value in perm) if mode == "coarse3_perm" else "",
                        "predictor_kind": "duration",
                        "token_bucket": arm["token_bucket"], "window": arm["window"],
                        "pred_mae_ms": mae, "pred_spearman": rho,
                    }
                    for column in COUNTER_COLUMNS:
                        row[column] = counters.get(column)
                    runs.append({**row, **metrics})

    fields = list(runs[0])
    if any(list(row) != fields for row in runs):
        raise SystemExit("[e16] 行字段顺序不一致，中止（未写出任何矩阵结果）")

    selected_e14 = [row for row in runs
                    if row["arm"] in ("none", "default") and row["mode"] in E14_MODES + ("tier_independent",)]
    check_e14 = compare(selected_e14, reference_e14)
    print(f"[e16] e14 cross-check: rows={check_e14['rows_compared']} "
          f"values={check_e14['values_compared']} missing={len(check_e14['missing_rows'])} "
          f"mismatched={len(check_e14['mismatched_values'])} "
          f"max_diff={check_e14['max_abs_diff']:.3e} passed={check_e14['passed']}")
    if not check_e14["passed"]:
        raise SystemExit("[e16] 与 E14 的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    selected_e18 = [row for row in runs if row["arm"] == "b1024" and row["mode"] == "tiered"]
    check_e18 = compare(selected_e18, reference_e18)
    print(f"[e16] e18 cross-check: rows={check_e18['rows_compared']} "
          f"values={check_e18['values_compared']} missing={len(check_e18['missing_rows'])} "
          f"mismatched={len(check_e18['mismatched_values'])} "
          f"max_diff={check_e18['max_abs_diff']:.3e} passed={check_e18['passed']}")
    if not check_e18["passed"]:
        raise SystemExit("[e16] 与 E18 的逐位一致性校验未通过，中止（未写出任何矩阵结果）")

    expected_runs = len(scenarios) * (len(TIER_INDEPENDENT)
                                      + len(ARMS) * len(MODES) * len(TIER_POLICIES))
    counts = {
        "modes": len(MODES),
        "arms": len(ARMS),
        "runs": expected_runs,
        "rows_written": len(runs),
        "passed": expected_runs == len(runs),
    }
    print(f"[e16] counts: modes={counts['modes']} arms={counts['arms']} "
          f"runs={counts['runs']} rows_written={counts['rows_written']} passed={counts['passed']}")
    if not counts["passed"]:
        raise SystemExit("[e16] 运行数与设计不符，中止（未写出任何矩阵结果）")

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

    permutation_counts = Counter(perms.values())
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
        "permutations": {
            "drawn": len(perms),
            "identity_count": identity_count,
            "distribution": {"".join(str(value) for value in perm): count
                             for perm, count in permutation_counts.items()},
            "draws": [{"trace": name, "seed": seed,
                       "perm": "".join(str(value) for value in perms[(name, seed)])}
                      for name in trace_names for seed in range(args.seeds)],
        },
        "checks": {
            "e14": check_e14,
            "e18": check_e18,
            "independence": independence,
            "modes": modes_check,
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

    for name in ("H16.1", "H16.2", "H16.3", "H16.4", "H16.5"):
        block = verdict_block[name]
        print(f"[e16] {name}: hits={block['hits']}/{block['cells']} "
              f"threshold={block['threshold']} passed={block['passed']}")
    print(f"[e16] wrote {runs_path} rows={len(runs)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
