"""E17 份额基线口径的敏感性重算（不新增任何仿真）。

背景与计划见 `docs-4v4/results-v2/AUDIT_v2.md` §X4（写于本脚本运行之前）。
数据：`docs-4v4/results-v2/sigma-sweep/runs.csv`（E17 已归档的 4480 行）。

三种口径：

- **A（as-run）**：每个臂用自己的 `flat` 运行做基线——E16 / E16b / E17 的原始实现；
- **B（共同基线）**：`flat` 统一取 **default 臂**的 `flat` 运行——与 E14 / E15 / E18 一致；
- **C（绝对口径）**：不使用任何 `flat` 基线，直接比较各臂 `tiered` 的
  `mean_response_s(policy,mode,seed)/mean_response_s(fifo,seed)`，只报告方向，不参与判定。

判据与门槛原样复用 `experiments_sigma_sweep` 的 `H17_THRESHOLDS` / `H17_2_LOSS`，不因结果修改。

两项校验（不通过即中止，不写出任何结果）：

1. 口径 A 必须逐格复现已归档 `summary.json` 的 `share`（最大绝对差 ≤ 1e-6；归档值本身按 6 位
   小数写出）——证明本脚本的重算与原实现一致；
2. 口径 B 在 σ=0.15 上必须逐格复现 E15 `summary.md` 第三节的 `share_tiered`（对应 default 臂）
   与 `share_info`（对应 analytic 臂）——证明口径 B 就是 E15/E18 的口径。E15 表内是四位小数，
   容差取 1e-4。

产物：`docs-4v4/results-v2/sigma-sweep/sensitivity_baseline.{md,json}`。
"""

import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Tuple

from benchmark.experiments_sigma_sweep import (
    ARM_IDS,
    H17_2_LOSS,
    H17_THRESHOLDS,
    SIGMAS,
    TIER_POLICIES,
)

RUNS = Path("docs-4v4/results-v2/sigma-sweep/runs.csv")
ARCHIVED = Path("docs-4v4/results-v2/sigma-sweep/summary.json")
E15_SUMMARY = Path("docs-4v4/results-v2/trace-tier-ceiling/summary.md")
OUT_DIR = Path("docs-4v4/results-v2/sigma-sweep")
COMMON_BASELINE_ARM = "default"
# 已归档 summary.json 的 share 字段按 6 位小数写出（round(share, 6)），因此容差取 1e-6。
A_TOLERANCE = 1e-6
E15_TOLERANCE = 1e-4


def load_runs() -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with RUNS.open(encoding="utf-8", newline="") as handle:
        for record in csv.DictReader(handle):
            row: Dict[str, Any] = dict(record)
            row["seed"] = int(record["seed"])
            row["utilization"] = float(record["utilization"])
            row["sigma"] = float(record["sigma"])
            row["mean_response_s"] = float(record["mean_response_s"])
            rows.append(row)
    return rows


def ratio_table(runs: List[Dict[str, Any]]) -> Dict[Tuple[str, float, str, str, float, str], Dict[int, float]]:
    fifo = {(row["trace"], row["utilization"], row["sigma"], row["seed"]): row["mean_response_s"]
            for row in runs if row["policy"] == "fifo"}
    table: Dict[Tuple[str, float, str, str, float, str], Dict[int, float]] = {}
    for row in runs:
        if row["policy"] == "fifo":
            continue
        key = (row["trace"], row["utilization"], row["policy"], row["arm"], row["sigma"], row["mode"])
        table.setdefault(key, {})[row["seed"]] = (
            row["mean_response_s"] / fifo[(row["trace"], row["utilization"], row["sigma"], row["seed"])])
    return table


def shares(ratios: Dict[Tuple[str, float, str, str, float, str], Dict[int, float]],
           baseline_arm: Optional[str]) -> Dict[Tuple[str, float, str, str, float], Optional[float]]:
    """baseline_arm=None → 每臂自己的 flat；否则所有臂共用该臂的 flat。"""
    scenarios = sorted({(key[0], key[1]) for key in ratios})
    result: Dict[Tuple[str, float, str, str, float], Optional[float]] = {}
    for trace_name, utilization in scenarios:
        for policy in TIER_POLICIES:
            for sigma in SIGMAS:
                oracle = ratios[(trace_name, utilization, "oracle_shortest", "none", sigma,
                                 "tier_independent")]
                seeds = sorted(oracle)
                oracle_ratio = fmean(oracle[seed] for seed in seeds)
                for arm_id in ARM_IDS:
                    source = arm_id if baseline_arm is None else baseline_arm
                    flat = ratios[(trace_name, utilization, policy, source, sigma, "flat")]
                    if sorted(flat) != seeds:
                        raise SystemExit(f"[sens] 种子集合不一致：{trace_name} {utilization} "
                                         f"{policy} {source} {sigma}")
                    flat_ratio = fmean(flat[seed] for seed in seeds)
                    denominator = flat_ratio - oracle_ratio
                    tiered = ratios[(trace_name, utilization, policy, arm_id, sigma, "tiered")]
                    mode_ratio = fmean(tiered[seed] for seed in seeds)
                    result[(trace_name, utilization, policy, arm_id, sigma)] = (
                        (flat_ratio - mode_ratio) / denominator if denominator > 0 else None)
    return result


def verdicts(table: Dict[Tuple[str, float, str, str, float], Optional[float]]) -> Dict[str, Any]:
    cells = sorted({(key[0], key[1], key[2]) for key in table})
    blocks: Dict[str, List[Dict[str, Any]]] = {name: [] for name in H17_THRESHOLDS}

    def value(trace_name: str, utilization: float, policy: str, arm_id: str, sigma: float) -> Optional[float]:
        return table[(trace_name, utilization, policy, arm_id, sigma)]

    for trace_name, utilization, policy in cells:
        impl = {sigma: value(trace_name, utilization, policy, "default", sigma) for sigma in SIGMAS}
        coarse = {sigma: value(trace_name, utilization, policy, "b1024", sigma) for sigma in SIGMAS}
        analytic = {sigma: value(trace_name, utilization, policy, "analytic", sigma) for sigma in SIGMAS}
        loss = {sigma: (analytic[sigma] - impl[sigma]
                        if analytic[sigma] is not None and impl[sigma] is not None else None)
                for sigma in SIGMAS}
        gain = {sigma: (coarse[sigma] - impl[sigma]
                        if coarse[sigma] is not None and impl[sigma] is not None else None)
                for sigma in SIGMAS}
        identity = {"trace": trace_name, "utilization": utilization, "policy": policy}
        chain = [loss[sigma] for sigma in SIGMAS]
        blocks["H17.1"].append({
            **identity, **{f"L_{sigma}": loss[sigma] for sigma in SIGMAS},
            "hit": all(item is not None for item in chain)
                   and all(left <= right for left, right in zip(chain, chain[1:])),
        })
        blocks["H17.2"].append({
            **identity, "L_0.0": loss[0.0],
            "hit": loss[0.0] is not None and loss[0.0] >= H17_2_LOSS,
        })
        blocks["H17.3"].append({
            **identity, "S_ana_0.15": analytic[0.15], "S_ana_0.30": analytic[0.30],
            "hit": analytic[0.30] is not None and analytic[0.15] is not None
                   and analytic[0.30] < analytic[0.15],
        })
        blocks["H17.4"].append({
            **identity, "G_0.0": gain[0.0], "G_0.30": gain[0.30],
            "hit": gain[0.30] is not None and gain[0.0] is not None and gain[0.30] > gain[0.0],
        })
        blocks["H17.5"].append({
            **identity, "G_0.0": gain[0.0],
            "hit": gain[0.0] is not None and gain[0.0] <= 0,
        })

    result: Dict[str, Any] = {}
    for name, items in blocks.items():
        hits = sum(1 for item in items if item["hit"])
        threshold = H17_THRESHOLDS[name]
        shortest_items = [item for item in items if item["policy"] == "shortest"]
        result[name] = {
            "cells": len(items), "hits": hits, "threshold": threshold, "passed": hits >= threshold,
            "shortest_hits": sum(1 for item in shortest_items if item["hit"]),
            "shortest_cells": len(shortest_items),
            "detail": items,
        }
    return result


def absolute_rows(ratios: Dict[Tuple[str, float, str, str, float, str], Dict[int, float]]
                  ) -> List[Dict[str, Any]]:
    scenarios = sorted({(key[0], key[1]) for key in ratios})
    rows: List[Dict[str, Any]] = []
    for trace_name, utilization in scenarios:
        for policy in TIER_POLICIES:
            for sigma in SIGMAS:
                tiered = {arm_id: ratios[(trace_name, utilization, policy, arm_id, sigma, "tiered")]
                          for arm_id in ARM_IDS}
                seeds = sorted(tiered["default"])
                means = {arm_id: fmean(tiered[arm_id][seed] for seed in seeds) for arm_id in ARM_IDS}
                rows.append({
                    "trace": trace_name, "utilization": utilization, "policy": policy, "sigma": sigma,
                    **{f"tiered_{arm_id}": round(means[arm_id], 6) for arm_id in ARM_IDS},
                    "b1024_beats_default_seeds": sum(
                        1 for seed in seeds if tiered["b1024"][seed] < tiered["default"][seed]),
                    "analytic_beats_b1024_seeds": sum(
                        1 for seed in seeds if tiered["analytic"][seed] < tiered["b1024"][seed]),
                    "seeds": len(seeds),
                })
    return rows


def parse_e15_table() -> Dict[Tuple[str, float, str], Dict[str, float]]:
    """只取 E15 `summary.md` 第三节「份额分解」表。

    该文件第四节及后续各模式表同样以 `| azure_` 开头且列数相同，整文件扫描会把同一
    (trace, ρ, 策略) 的行覆盖成错误值（且末列形如 `10/10`，无法转 float），因此必须
    按小节标题截取。
    """
    reference: Dict[Tuple[str, float, str], Dict[str, float]] = {}
    in_section = False
    for line in E15_SUMMARY.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            in_section = stripped.startswith("## 三、")
            continue
        if not in_section or not stripped.startswith("| azure_"):
            continue
        parts = [item.strip() for item in stripped.strip("|").split("|")]
        if len(parts) < 10:
            continue
        reference[(parts[0], float(parts[1]), parts[2])] = {
            "share_tiered": float(parts[7]),
            "share_info": float(parts[8]),
            "share_impl": float(parts[9]),
        }
    if not reference:
        raise SystemExit("[sens] 未能在 E15 summary.md 第三节解析到任何行，中止")
    return reference


def check_archived(table_a: Dict[Tuple[str, float, str, str, float], Optional[float]]) -> Dict[str, Any]:
    archived = json.loads(ARCHIVED.read_text(encoding="utf-8"))
    rows = archived["share"] if isinstance(archived, dict) and "share" in archived else archived
    worst = 0.0
    compared = 0
    mismatched: List[List[Any]] = []
    for row in rows:
        key = (row["trace"], float(row["utilization"]), row["policy"], row["arm"], float(row["sigma"]))
        if key not in table_a:
            mismatched.append([*key, "missing"])
            continue
        mine = table_a[key]
        theirs = row["share"]
        if mine is None or theirs is None:
            if mine is not theirs:
                mismatched.append([*key, mine, theirs])
            continue
        compared += 1
        difference = abs(mine - float(theirs))
        worst = max(worst, difference)
        if difference > A_TOLERANCE:
            mismatched.append([*key, mine, theirs])
    return {"cells_compared": compared, "max_abs_diff": worst, "mismatched": mismatched,
            "tolerance": A_TOLERANCE, "passed": not mismatched and worst <= A_TOLERANCE}


def check_e15(table_b: Dict[Tuple[str, float, str, str, float], Optional[float]]) -> Dict[str, Any]:
    reference = parse_e15_table()
    worst = 0.0
    compared = 0
    mismatched: List[List[Any]] = []
    for (trace_name, utilization, policy), values in sorted(reference.items()):
        for arm_id, column in (("default", "share_tiered"), ("analytic", "share_info")):
            mine = table_b[(trace_name, utilization, policy, arm_id, 0.15)]
            if mine is None:
                mismatched.append([trace_name, utilization, policy, arm_id, "None"])
                continue
            compared += 1
            difference = abs(mine - values[column])
            worst = max(worst, difference)
            if difference > E15_TOLERANCE:
                mismatched.append([trace_name, utilization, policy, arm_id, mine, values[column]])
    return {"cells_compared": compared, "max_abs_diff": worst, "mismatched": mismatched,
            "tolerance": E15_TOLERANCE, "passed": not mismatched and worst <= E15_TOLERANCE}


def _fmt(value: Optional[float]) -> str:
    return "—" if value is None else f"{value:.4f}"


def render(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    add = lines.append
    add("# E17 份额基线口径的敏感性重算（不新增仿真）")
    add("")
    add("计划与背景：`docs-4v4/results-v2/AUDIT_v2.md` §X4（写于本次重算之前）。")
    add("数据：`docs-4v4/results-v2/sigma-sweep/runs.csv`（4480 行，已归档）。")
    add("")
    add("## 一、校验")
    add("")
    add("| 校验 | 结果 |")
    add("| --- | --- |")
    a = payload["check_archived"]
    add(f"| 1 口径 A 逐格复现已归档 `summary.json` 的 share | cells={a['cells_compared']} "
        f"max_abs_diff={a['max_abs_diff']:.3e} passed={a['passed']} |")
    b = payload["check_e15"]
    add(f"| 2 口径 B 在 σ=0.15 逐格复现 E15 的 `share_tiered` / `share_info` | "
        f"cells={b['cells_compared']} max_abs_diff={b['max_abs_diff']:.3e} passed={b['passed']} |")
    add("")
    add("## 二、判定对比（A = as-run 每臂基线；B = 共同基线）")
    add("")
    add("| 假设 | 性质 | A 命中 | B 命中 | 门槛 | A 结论 | B 结论 |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    nature = {"H17.1": "验证性", "H17.2": "验证性", "H17.3": "探索性", "H17.4": "探索性",
              "H17.5": "探索性"}
    for name in H17_THRESHOLDS:
        left = payload["verdicts_a"][name]
        right = payload["verdicts_b"][name]
        add(f"| {name} | {nature[name]} | {left['hits']}/{left['cells']} | "
            f"{right['hits']}/{right['cells']} | {left['threshold']}/{left['cells']} | "
            f"{'通过' if left['passed'] else '未通过'} | {'通过' if right['passed'] else '未通过'} |")
    add("")
    add("只报告的 shortest 单策略计数（不改变门槛）：")
    add("")
    add("| 假设 | A shortest | B shortest |")
    add("| --- | --- | --- |")
    for name in H17_THRESHOLDS:
        left = payload["verdicts_a"][name]
        right = payload["verdicts_b"][name]
        add(f"| {name} | {left['shortest_hits']}/{left['shortest_cells']} | "
            f"{right['shortest_hits']}/{right['shortest_cells']} |")
    add("")
    add("## 三、口径 B 的份额明细（share = (flat_default − tiered)/(flat_default − oracle)）")
    add("")
    add("| trace | ρ | policy | arm | σ | share_A | share_B |")
    add("| --- | --- | --- | --- | --- | --- | --- |")
    for key in sorted(payload["shares_b"]):
        add(f"| `{key[0]}` | {key[1]} | {key[2]} | {key[3]} | {key[4]} | "
            f"{_fmt(payload['shares_a'][key])} | {_fmt(payload['shares_b'][key])} |")
    add("")
    add("## 四、口径 B 的判定明细")
    add("")
    for name in H17_THRESHOLDS:
        add(f"### {name}（{nature[name]}）")
        add("")
        add("| trace | ρ | policy | 判据量（B） | hit |")
        add("| --- | --- | --- | --- | --- |")
        for item in payload["verdicts_b"][name]["detail"]:
            quantities = [f"{key}={_fmt(value)}" for key, value in item.items()
                          if key not in ("trace", "utilization", "policy", "hit")]
            add(f"| `{item['trace']}` | {item['utilization']} | {item['policy']} | "
                f"{'；'.join(quantities)} | {item['hit']} |")
        add("")
    add("## 五、口径 C（绝对口径，只报告方向，不参与判定）")
    add("")
    add("`tiered_<arm>` = 该臂 tiered 运行的 `mean_response_s/fifo` 逐种子均值；比值越小越好。")
    add("")
    add("| trace | ρ | policy | σ | tiered_default | tiered_b1024 | tiered_analytic | "
        "b1024 优于 default 的种子 | analytic 优于 b1024 的种子 |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for row in payload["absolute"]:
        add(f"| `{row['trace']}` | {row['utilization']} | {row['policy']} | {row['sigma']} | "
            f"{row['tiered_default']:.4f} | {row['tiered_b1024']:.4f} | {row['tiered_analytic']:.4f} | "
            f"{row['b1024_beats_default_seeds']}/{row['seeds']} | "
            f"{row['analytic_beats_b1024_seeds']}/{row['seeds']} |")
    add("")
    add("## 六、局限")
    add("")
    for item in payload["limits"]:
        add(f"- {item}")
    return "\n".join(lines) + "\n"


def main() -> int:
    runs = load_runs()
    ratios = ratio_table(runs)
    table_a = shares(ratios, None)
    table_b = shares(ratios, COMMON_BASELINE_ARM)

    check_a = check_archived(table_a)
    print(f"[sens] archived check: cells={check_a['cells_compared']} "
          f"max_abs_diff={check_a['max_abs_diff']:.3e} passed={check_a['passed']}")
    if not check_a["passed"]:
        raise SystemExit("[sens] 口径 A 与已归档结果不一致，中止（未写出任何结果）")

    check_b = check_e15(table_b)
    print(f"[sens] e15 check: cells={check_b['cells_compared']} "
          f"max_abs_diff={check_b['max_abs_diff']:.3e} passed={check_b['passed']}")
    if not check_b["passed"]:
        raise SystemExit("[sens] 口径 B 未能复现 E15 的口径，中止（未写出任何结果）")

    verdicts_a = verdicts(table_a)
    verdicts_b = verdicts(table_b)
    for name in H17_THRESHOLDS:
        left, right = verdicts_a[name], verdicts_b[name]
        print(f"[sens] {name}: A={left['hits']}/{left['cells']} "
              f"passed={left['passed']} | B={right['hits']}/{right['cells']} "
              f"passed={right['passed']} | threshold={left['threshold']}")

    payload = {
        "check_archived": check_a,
        "check_e15": check_b,
        "verdicts_a": verdicts_a,
        "verdicts_b": verdicts_b,
        "shares_a": {"|".join(str(item) for item in key): value for key, value in table_a.items()},
        "shares_b": {"|".join(str(item) for item in key): value for key, value in table_b.items()},
        "absolute": absolute_rows(ratios),
        "limits": [
            "本节只做口径重算，不新增任何仿真；所有运行的原始行来自已归档的 runs.csv。",
            "口径 B 与 E14/E15/E18 一致；口径 A 是 E16/E16b/E17 的原始实现。两者都如实保留。",
            "口径 C 不使用 flat 基线，因此没有 share 概念，只用于确认跨臂方向，不参与假设判定。",
            "门槛 12/16 与 8/16 未因结果修改；若某假设在口径 B 下翻转，按翻转如实报告。",
            "σ=0 时 analytic 臂的 tiered 与 oracle 逐位相同，任何基线下 share 都等于 1，"
            "因此 H17.2 在两种口径下完全相同。",
        ],
    }
    # 渲染需要可排序的键结构，另存一份列表形式
    render_payload = dict(payload)
    render_payload["shares_a"] = table_a
    render_payload["shares_b"] = table_b
    (OUT_DIR / "sensitivity_baseline.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (OUT_DIR / "sensitivity_baseline.md").write_text(render(render_payload), encoding="utf-8")
    print(f"[sens] wrote {OUT_DIR / 'sensitivity_baseline.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
