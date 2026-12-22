"""E12 事后敏感性分析（**运行后追加，非预注册**）。

预注册的 `experiments_hrrn_gamma.py` 在看到结果后不再修改。本脚本只读取它已写出的
`gamma_runs.csv` 与 `gamma_summary.json`，回答三个预注册判定没有覆盖、但读表时必须
交代的问题：

1. 54 个格里有多少格对策略**完全没有信息**（γ=1 与 FIFO 逐请求相同）——把空转的格
   算进胜出分母会虚增证据量。
2. H12.2 里"严格胜出最多的 γ = 0.5"是否站得住：逐格配对比较 γ=0.5 与 γ=1.0，用
   McNemar 精确检验给出双侧 p，并列出每一格违反的是哪一条判据。
3. H12.4 的 13 个"帕累托改进"里有多少是非退化的（均值比差 > 0.005）。

另外给出按基线估计器分层的均值/P95/长尾曲线与均值收益的饱和点，用于解释机制。

输出（默认 `docs-4v4/results-v2/hrrn-gamma/`）：
  gamma_sensitivity.json   全部派生数字
  gamma_sensitivity.md     可读摘要
"""

import argparse
import csv
import json
from collections import defaultdict
from math import comb
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

DEFAULT_DIR = Path("docs-4v4/results-v2/hrrn-gamma")
WIN_MEAN_MAX = 0.95
WIN_P95_MAX = 1.05
WIN_LONG_P99_MAX = 1.20
DEGENERATE_MEAN_DELTA = 0.005
SATURATION_TOLERANCE = 0.005
STRICT = "strict_win_over_fifo"
# E13b（benchmark/degenerate_cells.py）实际诊断过的实现；其余退化格只能标为"未诊断"。
E13B_CAPACITY_REALIZATIONS = {
    "real/steady_mechanism/batched",
    "real/steady_mechanism/bounded_fifo",
}
E13B_FLAT_REALIZATIONS = {"real-v7/seed0/fifo", "real-v7/seed0/hrrn_sliding"}


def _num(value: str) -> Optional[float]:
    return None if value in ("", "None") else float(value)


def load(directory: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    with (directory / "gamma_runs.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        row["gamma"] = float(row["gamma"])
        for key in ("mean_ratio", "p95_ratio", "long_p99_ratio", "jain_delta"):
            row[key] = _num(row[key])
        for key in ("n_start_changed_vs_fifo", "n_start_changed_vs_shortest"):
            row[key] = int(row[key])
    summary = json.loads((directory / "gamma_summary.json").read_text(encoding="utf-8"))
    return rows, summary


def mcnemar_exact_two_sided(only_a: int, only_b: int) -> Optional[float]:
    """配对二分类的精确双侧 p（p=0.5 零假设）。"""
    n = only_a + only_b
    if n == 0:
        return None
    tail = sum(comb(n, k) for k in range(min(only_a, only_b) + 1)) / 2 ** n
    return min(1.0, round(2 * tail, 6))


def which_constraint_binds(row: Dict[str, Any]) -> List[str]:
    broken: List[str] = []
    if row["mean_ratio"] is None or row["mean_ratio"] > WIN_MEAN_MAX:
        broken.append("mean>0.95")
    if row["p95_ratio"] is None or row["p95_ratio"] > WIN_P95_MAX:
        broken.append("p95>1.05")
    if row["long_p99_ratio"] is None or row["long_p99_ratio"] > WIN_LONG_P99_MAX:
        broken.append("long_p99>1.20")
    if row["jain_delta"] is None or row["jain_delta"] < -0.05:
        broken.append("jain<-0.05")
    return broken


def analyze(rows: Sequence[Dict[str, Any]], summary: Dict[str, Any]) -> Dict[str, Any]:
    gammas = sorted({row["gamma"] for row in rows})
    cells: Dict[Tuple[str, str], Dict[float, Dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        cells[(row["realization"], row["base_predictor"])][row["gamma"]] = row

    # 1) 信息量筛选
    degenerate: List[Dict[str, Any]] = []
    informative_keys = set()
    for key, series in sorted(cells.items()):
        changed = series[1.0]["n_start_changed_vs_fifo"]
        if changed == 0:
            degenerate.append(
                {
                    "realization": key[0],
                    "base_predictor": key[1],
                    "mean_ratio_at_1": series[1.0]["mean_ratio"],
                }
            )
        else:
            informative_keys.add(key)

    # 2) 仅信息格上的严格胜出数
    informative_counts = []
    all_counts = []
    for gamma in gammas:
        items = [row for row in rows if row["gamma"] == gamma]
        informative_items = [
            row for row in items if (row["realization"], row["base_predictor"]) in informative_keys
        ]
        for target, source in ((informative_counts, informative_items), (all_counts, items)):
            target.append(
                {
                    "gamma": gamma,
                    "n": len(source),
                    "n_strict_win": sum(1 for row in source if row["verdict"] == STRICT),
                    "n_mean_oriented": sum(
                        1 for row in source if row["verdict"] == "mean_oriented_conditional_win"
                    ),
                }
            )

    # 3) γ=0.5 vs γ=1.0 逐格配对
    only_half: List[Dict[str, Any]] = []
    only_one: List[Dict[str, Any]] = []
    for key, series in sorted(cells.items()):
        half, one = series[0.5], series[1.0]
        half_win = half["verdict"] == STRICT
        one_win = one["verdict"] == STRICT
        if half_win and not one_win:
            only_half.append(
                {
                    "realization": key[0],
                    "base_predictor": key[1],
                    "gamma_0.5": {k: half[k] for k in ("mean_ratio", "p95_ratio", "long_p99_ratio", "jain_delta")},
                    "gamma_1.0": {k: one[k] for k in ("mean_ratio", "p95_ratio", "long_p99_ratio", "jain_delta")},
                    "broken_at_1": which_constraint_binds(one),
                }
            )
        elif one_win and not half_win:
            only_one.append(
                {
                    "realization": key[0],
                    "base_predictor": key[1],
                    "gamma_0.5": {k: half[k] for k in ("mean_ratio", "p95_ratio", "long_p99_ratio", "jain_delta")},
                    "gamma_1.0": {k: one[k] for k in ("mean_ratio", "p95_ratio", "long_p99_ratio", "jain_delta")},
                    "broken_at_0.5": which_constraint_binds(half),
                }
            )
    both = sum(
        1
        for series in cells.values()
        if series[0.5]["verdict"] == STRICT and series[1.0]["verdict"] == STRICT
    )
    neither = len(cells) - both - len(only_half) - len(only_one)

    # 4) 按估计器分层的曲线与饱和点
    by_predictor: Dict[str, Any] = {}
    for mode in sorted({row["base_predictor"] for row in rows}):
        curve = []
        for gamma in gammas:
            items = [row for row in rows if row["base_predictor"] == mode and row["gamma"] == gamma]
            means = [row["mean_ratio"] for row in items if row["mean_ratio"] is not None]
            p95s = [row["p95_ratio"] for row in items if row["p95_ratio"] is not None]
            longs = [row["long_p99_ratio"] for row in items if row["long_p99_ratio"] is not None]
            curve.append(
                {
                    "gamma": gamma,
                    "mean_ratio_mean": round(fmean(means), 4),
                    "p95_ratio_mean": round(fmean(p95s), 4),
                    "long_p99_ratio_mean": round(fmean(longs), 4),
                    "n_long_violating": sum(1 for value in longs if value > WIN_LONG_P99_MAX),
                    "n_p95_violating": sum(1 for value in p95s if value > WIN_P95_MAX),
                    "n_long": len(longs),
                    "n_p95": len(p95s),
                }
            )
        best_mean = min(point["mean_ratio_mean"] for point in curve)
        saturating = [
            point["gamma"]
            for point in curve
            if point["mean_ratio_mean"] <= best_mean + SATURATION_TOLERANCE
        ]
        by_predictor[mode] = {
            "curve": curve,
            "best_mean_ratio_mean": best_mean,
            "saturation_gamma": min(saturating) if saturating else None,
            "long_p99_ratio_mean_at_4": curve[-1]["long_p99_ratio_mean"],
        }

    # 5) H12.4 退化筛选
    pareto = summary["summary"]["H12.4"]["cells"]
    substantive = [
        cell
        for cell in pareto
        if abs(cell["mean_ratio"] - cell["mean_ratio_at_1"]) > DEGENERATE_MEAN_DELTA
    ]
    weak = [cell for cell in pareto if cell not in substantive]
    weak_deltas = [abs(cell["mean_ratio"] - cell["mean_ratio_at_1"]) for cell in weak]

    return {
        "n_cells": len(cells),
        "n_degenerate_at_gamma_1": len(degenerate),
        "degenerate_cells": degenerate,
        "n_informative": len(informative_keys),
        "informative_strict_wins": informative_counts,
        "all_cells_strict_wins": all_counts,
        "paired_0.5_vs_1.0": {
            "both_strict": both,
            "only_gamma_0.5": only_half,
            "only_gamma_1.0": only_one,
            "neither": neither,
            "n_discordant": len(only_half) + len(only_one),
            "mcnemar_exact_two_sided_p": mcnemar_exact_two_sided(len(only_half), len(only_one)),
            "only_gamma_0.5_predictors": sorted({cell["base_predictor"] for cell in only_half}),
        },
        "by_base_predictor": by_predictor,
        "H12.4_sensitivity": {
            "n_reported": len(pareto),
            "n_substantive": len(substantive),
            "substantive": substantive,
            "n_degenerate": len(weak),
            "degenerate_cells": weak,
            "degenerate_mean_delta_range": (
                [round(min(weak_deltas), 6), round(max(weak_deltas), 6)] if weak_deltas else None
            ),
        },
        "thresholds": {
            "win_mean_max": WIN_MEAN_MAX,
            "win_p95_max": WIN_P95_MAX,
            "win_long_p99_max": WIN_LONG_P99_MAX,
            "degenerate_mean_delta": DEGENERATE_MEAN_DELTA,
            "saturation_tolerance": SATURATION_TOLERANCE,
        },
    }


def render(result: Dict[str, Any]) -> str:
    paired = result["paired_0.5_vs_1.0"]
    h4 = result["H12.4_sensitivity"]
    degenerate_keys = sorted(
        {(cell["realization"], cell["base_predictor"]) for cell in result["degenerate_cells"]}
    )
    capacity_keys = [
        key for key in degenerate_keys if key[0] in E13B_CAPACITY_REALIZATIONS
    ]
    flat_keys = [key for key in degenerate_keys if key[0] in E13B_FLAT_REALIZATIONS]
    rest_keys = [
        key for key in degenerate_keys if key not in capacity_keys and key not in flat_keys
    ]
    capacity_clause = (
        f"`real/steady_mechanism/*` 的 {len(capacity_keys)} 个格是**容量口径**造成的：源容量 C=3 下"
        "提供负载 ρ ≈ 0.41，队列从未积累；换成 C=1 后各有 28~32 次带候选的派发、2~9 次重排。"
        if capacity_keys
        else ""
    )
    flat_clause = (
        f"`real-v7/seed0/*` 的 {len(flat_keys)} 个格是**预测值平坦**：提供负载 ρ ≈ 1.1，不缺机会，"
        "但派发内预测极差中位只有 1.04~1.09、等待极差中位 5.0~6.1，最强竞争者比值最高只到 0.92~0.99。"
        if flat_keys
        else ""
    )
    rest_clause = (
        f"另有 {len(rest_keys)} 个格（{'、'.join(sorted({key[0] for key in rest_keys}))}）"
        "不在 E13b 的诊断范围内——E13b 只覆盖 E11/E12 首次运行时的 18 个实现。"
        if rest_keys
        else ""
    )
    lines = [
        "# E12 事后敏感性分析（运行后追加，非预注册）",
        "",
        "本文件由 `python -m benchmark.experiments_hrrn_gamma_post` 生成，只读取 E12 已写出的",
        "`gamma_runs.csv` 与 `gamma_summary.json`。预注册的判定逻辑未做任何修改；这里的每个数字",
        "都是**看到结果之后**才提出的问题，因此全部按探索性处理。",
        "",
        "## S1 有多少格对策略完全没有信息",
        "",
        f"- γ=1 与 FIFO 逐请求相同（起点改变数 = 0）的格：{result['n_degenerate_at_gamma_1']}/{result['n_cells']}。",
        f"- 有信息的格：{result['n_informative']}/{result['n_cells']}。",
        "- **本条归因已被 E13b 更正**（`benchmark/degenerate_cells.py`）：退化格不是同一种机制。",
        "  " + " ".join(
            clause for clause in (capacity_clause, flat_clause, rest_clause) if clause
        ),
        "  本节的数字（证据量 = 有信息的格数）与 S2/S3/S4 的全部结论不受影响。",
        "- 把空转的格算进胜出分母会虚增证据量，这一点不受更正影响。",
        "",
        "| 实现 | 估计器 | γ=1 均值比 |",
        "| --- | --- | --- |",
    ]
    for cell in result["degenerate_cells"]:
        lines.append(f"| {cell['realization']} | {cell['base_predictor']} | {cell['mean_ratio_at_1']} |")

    lines += [
        "",
        "仅在有信息的格上重算严格胜出数：",
        "",
        "| γ | n | 严格胜出 | 仅均值胜出 |",
        "| --- | --- | --- | --- |",
    ]
    for point in result["informative_strict_wins"]:
        lines.append(
            f"| {point['gamma']} | {point['n']} | {point['n_strict_win']} | {point['n_mean_oriented']} |"
        )

    gains = {
        point["gamma"]: point["n_strict_win"] for point in result["informative_strict_wins"]
    }
    lines += [
        "",
        f"结论：分母从 {result['n_cells']} 降到 {result['n_informative']} 之后各 γ 的严格胜出数"
        f"{'完全不变' if gains == {p['gamma']: p['n_strict_win'] for p in result['all_cells_strict_wins']} else '发生变化'}"
        f"（γ=0.5 为 {gains.get(0.5)}，γ=1.0 为 {gains.get(1.0)}），因为空转的格在任何 γ 下都不可能胜出。"
        f"H12.2 的计数不受退化格影响，但**证据量的正确表述是 {result['n_informative']} 格**。",
        "",
        "## S2 “严格胜出最多的 γ = 0.5” 是否站得住",
        "",
        f"- 两种 γ 都严格胜出：{paired['both_strict']} 格；都不胜出：{paired['neither']} 格。",
        f"- 只有 γ=0.5 胜出：{len(paired['only_gamma_0.5'])} 格；只有 γ=1.0 胜出：{len(paired['only_gamma_1.0'])} 格。",
        f"- 不一致格合计 {paired['n_discordant']} 个，McNemar 精确检验双侧 p = {paired['mcnemar_exact_two_sided_p']}。",
        "",
        "只有 γ=0.5 胜出的格（括号内是 γ=1.0 违反的判据）：",
        "",
    ]
    for cell in paired["only_gamma_0.5"]:
        lines.append(
            f"- `{cell['realization']}` / {cell['base_predictor']}：γ=0.5 均值比 {cell['gamma_0.5']['mean_ratio']}、"
            f"P95 比 {cell['gamma_0.5']['p95_ratio']}、长 P99 比 {cell['gamma_0.5']['long_p99_ratio']}；"
            f"γ=1.0 均值比 {cell['gamma_1.0']['mean_ratio']}、P95 比 {cell['gamma_1.0']['p95_ratio']}、"
            f"长 P99 比 {cell['gamma_1.0']['long_p99_ratio']}（违反 {', '.join(cell['broken_at_1'])}）"
        )
    if paired["only_gamma_1.0"]:
        lines += ["", "只有 γ=1.0 胜出的格：", ""]
        for cell in paired["only_gamma_1.0"]:
            lines.append(
                f"- `{cell['realization']}` / {cell['base_predictor']}：γ=0.5 均值比 {cell['gamma_0.5']['mean_ratio']}"
                f"（违反 {', '.join(cell['broken_at_0.5'])}）；γ=1.0 均值比 {cell['gamma_1.0']['mean_ratio']}、"
                f"长 P99 比 {cell['gamma_1.0']['long_p99_ratio']}"
            )

    only_half_predictors = paired["only_gamma_0.5_predictors"]
    predictor_clause = (
        f"**全部**来自 {'/'.join(only_half_predictors)} 估计器"
        if len(only_half_predictors) == 1
        else f"来自 {'/'.join(only_half_predictors) or '（无）'} 估计器"
    )
    reverse_clause = (
        f"反向的那一格是 γ=0.5 的均值比 {paired['only_gamma_1.0'][0]['gamma_0.5']['mean_ratio']} 没达到 {WIN_MEAN_MAX} 门槛。"
        if paired["only_gamma_1.0"]
        else "反向的格不存在。"
    )
    lines += [
        "",
        f"读法：γ=0.5 多出来的胜出{predictor_clause}，机制是标准 HRRN（γ=1）在完美预测下",
        "已经越过预注册的 P95 或长请求 P99 上限；γ=0.5 把判据压回界内。" + reverse_clause,
        f"但 {paired['n_discordant']} 个不一致格给出的双侧 p = {paired['mcnemar_exact_two_sided_p']}，**没有达到 0.05**。",
        "因此可以说的只有：γ 的峰值位置在 0.5–1.0 之间、且由尾部约束决定；**不能**说 γ=0.5 优于 γ=1.0。",
        "",
        "## S3 按估计器分层：均值收益何时饱和、尾部代价涨多快",
        "",
        "| 估计器 | γ | 平均均值比 | 平均 P95 比 | 平均长 P99 比 | 长尾越界格 | P95 越界格 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for mode, block in result["by_base_predictor"].items():
        for point in block["curve"]:
            lines.append(
                f"| {mode} | {point['gamma']} | {point['mean_ratio_mean']} | {point['p95_ratio_mean']} | "
                f"{point['long_p99_ratio_mean']} | {point['n_long_violating']}/{point['n_long']} | "
                f"{point['n_p95_violating']}/{point['n_p95']} |"
            )
    lines += ["", "均值收益的饱和点（平均均值比首次进入最优值 +0.005 以内的 γ）：", ""]
    for mode, block in result["by_base_predictor"].items():
        lines.append(
            f"- {mode}：饱和 γ = {block['saturation_gamma']}（最优平均均值比 {block['best_mean_ratio_mean']}），"
            f"γ=4 时平均长 P99 比 {block['long_p99_ratio_mean_at_4']}。"
        )
    saturating = [
        mode
        for mode, block in result["by_base_predictor"].items()
        if block["saturation_gamma"] is not None and block["saturation_gamma"] <= 1.5
    ]
    improving = [mode for mode in result["by_base_predictor"] if mode not in saturating]
    tail_at_4 = "、".join(
        f"{mode} {block['long_p99_ratio_mean_at_4']}"
        for mode, block in result["by_base_predictor"].items()
        if mode in improving
    )
    lines += [
        "",
        f"读法：{'、'.join(saturating) or '（无）'} 的平均均值比在 γ≥1.5 之后不再明显下降，而平均长 P99 比"
        "继续上升——**对这一族估计器，γ>1 是纯粹的浪费**。",
        f"{'、'.join(improving) or '（无）'} 的均值比在网格上继续下降，但长尾代价涨得最快"
        f"（γ=4 时平均长 P99 比 {tail_at_4}），在预注册判据下同样用不上。",
        "",
        "## S4 H12.4 的帕累托改进里有多少非退化",
        "",
        f"- 预注册口径报告 {h4['n_reported']} 个格。",
        f"- 其中均值比差 > {DEGENERATE_MEAN_DELTA} 的只有 **{h4['n_substantive']}** 个；"
        f"其余 {h4['n_degenerate']} 个的均值比差落在 {h4['degenerate_mean_delta_range']} 之间。",
    ]
    for cell in h4["substantive"]:
        lines.append(
            f"- 非退化：`{cell['realization']}` / {cell['base_predictor']} / γ={cell['gamma']}，"
            f"均值比 {cell['mean_ratio']}（γ=1 为 {cell['mean_ratio_at_1']}），"
            f"长 P99 比 {cell['long_p99_ratio']}（γ=1 为 {cell['long_p99_ratio_at_1']}）。"
        )
    weak_roots = sorted({cell["realization"].split("/", 1)[0] for cell in h4["degenerate_cells"]})
    lines += [
        "",
        f"读法：H12.4 按字面判定是 {h4['n_reported']}/{result['n_cells']}，但其中 {h4['n_degenerate']} 个来自"
        f" {'、'.join(weak_roots) or '（无）'} 批次里几乎空转的实现，均值比差在 1e-4 量级——那是重放噪声，",
        f"不是帕累托改进。**非退化的帕累托改进只有 {h4['n_substantive']} 个格**，不足以支持“存在相对 γ=1 的",
        "普遍改进”这种说法；H12.4 的正确结论是 null。",
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args(argv)

    rows, summary = load(args.dir)
    result = analyze(rows, summary)
    (args.dir / "gamma_sensitivity.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (args.dir / "gamma_sensitivity.md").write_text(render(result), encoding="utf-8")
    print(f"[hrrn-gamma-post] {result['n_informative']}/{result['n_cells']} informative cells -> {args.dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
