"""只读诊断：剔除三个已作废越位列后，重算 E3b-D3 噪声带重判。

**事后修正，口径与判据见 `PREREG_v2.md` 的「补充诊断 G」一节（在看到任何重算结果之前写定）。**
补充诊断 F 判定 E3 / E3b 归档的 `overtake_pairs` / `overtaken_requests` / `max_overtaken` 三列
由有缺陷的派发重建产生，已整体作废；而 `aging-repeat/rejudge.{json,md}` 的 H3.1 / H3.4
「超出噪声带」计数用 23 个指标，这三列既进分母也进分子，H3.5 整节就是这三列。

本脚本：
- 只读 E3 归档与 E3b-2 噪声带，不发起任何运行；
- 不修改 `rejudge.{json,md}`（原归档保持原样，便于对照）；
- 先用**全部 23 个指标**重算一遍并与 `rejudge.json` 逐位比对（脚本自身正确性的自检）；
- 再用剔除三列后的指标重算 H3.1 / H3.4；H3.3 / H3.2 按定义不含作废列，同样重算作为自检；
- H3.5 整节作废，不再重算。
产物写到 `docs-4v4/results-v2/aging-repeat/rejudge_no_overtake.{json,md}`。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .experiments_aging_noise_rejudge import (
    H31_PAIRS,
    H33_METRICS,
    H34_PAIRS,
    load_bands,
    pair_rejudge,
    interval_rejudge,
    verdict_rejudge,
)
from .experiments_aging_verdicts import (
    AGING_LABELS,
    RATIO_LABELS,
    SCENARIOS,
    index_runs,
    load_raw,
    metric_columns,
    seeds_of,
)

ROOT = Path(__file__).resolve().parents[1]
AGING = ROOT / "docs-4v4" / "results-v2" / "aging"
REPEAT = ROOT / "docs-4v4" / "results-v2" / "aging-repeat"

VOIDED_METRICS = ("overtake_pairs", "overtaken_requests", "max_overtaken")

_PAIR_KEYS = ("scenario", "left", "right", "seeds", "metrics", "values_compared",
              "resolvable", "unresolvable", "verdict", "worst")


def _pair_view(item: Dict[str, Any]) -> Dict[str, Any]:
    return {key: item[key] for key in _PAIR_KEYS}


def _pairs(
    runs: Dict[Tuple[str, str, int], Dict[str, str]],
    seeds_by_scenario: Dict[str, List[int]],
    pairs: Sequence[Tuple[str, str]],
    metrics: Sequence[str],
    bands: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    return [
        pair_rejudge(runs, scenario, left, right, seeds_by_scenario[scenario], metrics, bands)
        for scenario in SCENARIOS
        for left, right in pairs
    ]


def main() -> int:
    rows = load_raw()
    runs = index_runs(rows)
    bands, repeat_metrics = load_bands()
    raw_metrics = metric_columns(rows)
    metrics = [name for name in repeat_metrics if name in raw_metrics]
    kept = [name for name in metrics if name not in VOIDED_METRICS]
    dropped = [name for name in metrics if name in VOIDED_METRICS]
    if not kept:
        raise SystemExit("[rejudge-2] 剔除越位列后没有剩余指标")

    archived = json.loads((REPEAT / "rejudge.json").read_text(encoding="utf-8"))
    original = json.loads((AGING / "verdicts.json").read_text(encoding="utf-8"))
    seeds_by_scenario = {scenario: seeds_of(rows, scenario) for scenario in SCENARIOS}

    # 自检：用全部指标重算，必须与归档逐位一致。
    full_h31 = _pairs(runs, seeds_by_scenario, H31_PAIRS, metrics, bands)
    full_h34 = _pairs(runs, seeds_by_scenario, H34_PAIRS, metrics, bands)
    self_check: Dict[str, Any] = {
        "metrics_match": archived["metrics"] == metrics,
        "H3.1_match": [_pair_view(item) for item in full_h31]
        == [_pair_view(item) for item in archived["H3.1"]],
        "H3.4_match": [_pair_view(item) for item in full_h34]
        == [_pair_view(item) for item in archived["H3.4"]],
    }

    h33: Dict[str, List[Dict[str, Any]]] = {}
    for scenario in SCENARIOS:
        for column, expect_decrease in H33_METRICS:
            h33[f"{scenario}/{column}"] = interval_rejudge(
                runs, scenario, RATIO_LABELS, column, seeds_by_scenario[scenario],
                expect_decrease, bands.get(column, {"abs": 0.0})["abs"])
    self_check["H3.3_match"] = h33 == archived["H3.3"]

    original_verdicts = {(row["scenario"], row["label"]): row["verdict"]
                         for row in original["verdicts"]}
    h32 = [verdict_rejudge(runs, scenario, label, seeds_by_scenario[scenario], bands,
                           original_verdicts[(scenario, label)])
           for scenario in SCENARIOS
           for label in AGING_LABELS + RATIO_LABELS + ("shortest", "hrrn")]
    self_check["H3.2_match"] = h32 == archived["H3.2"]
    self_check["all_match"] = all(
        value for key, value in self_check.items() if key.endswith("_match")
    )

    kept_h31 = _pairs(runs, seeds_by_scenario, H31_PAIRS, kept, bands)
    kept_h34 = _pairs(runs, seeds_by_scenario, H34_PAIRS, kept, bands)
    voided_h31 = _pairs(runs, seeds_by_scenario, H31_PAIRS, dropped, bands)
    voided_h34 = _pairs(runs, seeds_by_scenario, H34_PAIRS, dropped, bands)

    def _compare(before: Sequence[Dict[str, Any]],
                 after: Sequence[Dict[str, Any]],
                 voided: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        rows_out: List[Dict[str, Any]] = []
        for old, new, void in zip(before, after, voided):
            rows_out.append({
                "scenario": new["scenario"],
                "left": new["left"],
                "right": new["right"],
                "seeds": new["seeds"],
                "before_metrics": old["metrics"],
                "after_metrics": new["metrics"],
                "before_values": old["values_compared"],
                "after_values": new["values_compared"],
                "before_resolvable": old["resolvable"],
                "after_resolvable": new["resolvable"],
                "voided_values": void["values_compared"],
                "voided_resolvable": void["resolvable"],
                "before_verdict": old["verdict"],
                "after_verdict": new["verdict"],
                "verdict_changed": old["verdict"] != new["verdict"],
                "before_worst": old["worst"],
                "after_worst": new["worst"],
            })
        return rows_out

    h31_compare = _compare(full_h31, kept_h31, voided_h31)
    h34_compare = _compare(full_h34, kept_h34, voided_h34)

    payload = {
        "voided_metrics": list(VOIDED_METRICS),
        "metrics_before": metrics,
        "metrics_after": kept,
        "self_check": self_check,
        "H3.1": kept_h31,
        "H3.4": kept_h34,
        "H3.1_compare": h31_compare,
        "H3.4_compare": h34_compare,
        "H3.3": h33,
        "H3.2": h32,
        "H3.5": "作废（三列即作废列，不再重算）",
        "original_passed": {
            name: original[name]["passed"] for name in ("H3.1", "H3.2", "H3.3", "H3.4", "H3.5")
        },
    }
    REPEAT.mkdir(parents=True, exist_ok=True)
    (REPEAT / "rejudge_no_overtake.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    def _fmt(value: Optional[float], digits: int = 4) -> str:
        if value is None:
            return "—"
        if value == float("inf"):
            return "inf"
        return f"{value:.{digits}f}"

    lines: List[str] = []
    lines.append("# E3b-D3 补充诊断（修正版）：剔除作废越位列后的噪声带重判")
    lines.append("")
    lines.append("**事后修正**；口径与判据见 `PREREG_v2.md` 的「补充诊断 G」（在看到任何重算结果之前写定）。")
    lines.append("脚本 `benchmark/diagnostics_rejudge_no_overtake.py`；只读 E3 归档与 E3b-2 噪声带，"
                 "不发起任何运行，不修改 `rejudge.{json,md}`。")
    lines.append("")
    lines.append("剔除的三列（补充诊断 F 判定作废）：")
    lines.append("")
    for name in VOIDED_METRICS:
        present = "已剔除" if name in dropped else "本就不在指标集内"
        lines.append(f"- `{name}`（{present}）")
    lines.append("")
    lines.append(f"指标数 {len(metrics)} → **{len(kept)}**。")
    lines.append("")
    lines.append("## 零、自检（用全部 23 个指标重算，与 `rejudge.json` 逐位比对）")
    lines.append("")
    lines.append("| 项 | 与归档逐位一致 |")
    lines.append("| --- | --- |")
    lines.append(f"| 指标列表 | {'是' if self_check['metrics_match'] else '否'} |")
    lines.append(f"| H3.1 | {'是' if self_check['H3.1_match'] else '否'} |")
    lines.append(f"| H3.4 | {'是' if self_check['H3.4_match'] else '否'} |")
    lines.append(f"| H3.3 | {'是' if self_check['H3.3_match'] else '否'} |")
    lines.append(f"| H3.2 | {'是' if self_check['H3.2_match'] else '否'} |")
    lines.append("")
    if not self_check["all_match"]:
        lines.append("**自检未通过：本诊断自身作废，需先排查脚本。**")
        lines.append("")
        (REPEAT / "rejudge_no_overtake.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("[rejudge-2] SELF-CHECK FAILED", self_check)
        return 2
    lines.append("- 自检全部通过：脚本与归档口径一致，差异只来自剔除三列。")
    lines.append("")

    for title, table, hypothesis in (
        ("一、H3.1（`aging_5.0` vs `shortest`）", h31_compare, "H3.1"),
        ("二、H3.4（`ratio_0` vs `hrrn`、`ratio_inf` vs `shortest`）", h34_compare, "H3.4"),
    ):
        lines.append(f"## {title}")
        lines.append("")
        lines.append("| 场景 | 比较 | 种子 | 指标 前→后 | 比较值 前→后 | 超出噪声带 前→后 | "
                     "其中来自作废列 | 判定 前→后 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for item in table:
            lines.append(
                f"| {item['scenario']} | {item['left']} vs {item['right']} | {item['seeds']} | "
                f"{item['before_metrics']} → {item['after_metrics']} | "
                f"{item['before_values']} → {item['after_values']} | "
                f"{item['before_resolvable']} → {item['after_resolvable']} | "
                f"{item['voided_resolvable']} / {item['voided_values']} | "
                f"{item['before_verdict']} → {item['after_verdict']} |"
            )
        lines.append("")
        changed = [item for item in table if item["verdict_changed"]]
        lines.append(f"- 判定类别变化的比较 {len(changed)} / {len(table)} 个。")
        for item in table:
            after_worst = item["after_worst"]
            if after_worst is not None:
                lines.append(
                    f"- `{item['scenario']}` / {item['left']} vs {item['right']} 剔除后最大相对噪声带比："
                    f"seed{after_worst['seed']} `{after_worst['column']}` "
                    f"Δ={_fmt(after_worst['delta'])}、N={_fmt(after_worst['band'])}。"
                )
        lines.append(f"- {hypothesis} 原判据："
                     f"{'通过' if original[hypothesis]['passed'] else '未通过'}（与噪声带无关，原样保留）。")
        lines.append("")

    lines.append("## 三、H3.3（ratio k 单调性）与 H3.2（逐条件判据）")
    lines.append("")
    lines.append("两节的指标按定义不含作废列，重算结果与归档**逐位一致**（见自检表），"
                 "因此不需要修正。")
    lines.append("")

    lines.append("## 四、H3.5（超车单调性）")
    lines.append("")
    lines.append("整节作废：其三个指标（`overtake_pairs` / `overtaken_requests` / `max_overtaken`）"
                 "即作废列，本诊断不再重算。")
    lines.append("")

    lines.append("## 五、判据结论")
    lines.append("")
    total_before = sum(item["before_resolvable"] for item in h31_compare + h34_compare)
    total_after = sum(item["after_resolvable"] for item in h31_compare + h34_compare)
    total_voided = sum(item["voided_resolvable"] for item in h31_compare + h34_compare)
    changed_total = sum(1 for item in h31_compare + h34_compare if item["verdict_changed"])
    lines.append(f"- H3.1 + H3.4 合计「超出噪声带」计数 {total_before} → **{total_after}**；"
                 f"其中来自作废列的 {total_voided} 个。")
    lines.append(f"- 判定类别变化的比较 **{changed_total}** 个"
                 f"（判据：> 0 则必须在报告附录 C 新增一行）。")
    lines.append("- 计数与判定以剔除后为准；剔除前数值同时保留，便于对照。")
    lines.append("")

    (REPEAT / "rejudge_no_overtake.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[rejudge-2] metrics {len(metrics)} -> {len(kept)} (dropped {dropped})")
    print(f"[rejudge-2] self-check all_match={self_check['all_match']}")
    for item in h31_compare:
        print(f"[rejudge-2] H3.1 {item['scenario']} {item['left']} vs {item['right']}: "
              f"resolvable {item['before_resolvable']}/{item['before_values']} -> "
              f"{item['after_resolvable']}/{item['after_values']} "
              f"(voided {item['voided_resolvable']}/{item['voided_values']}) "
              f"{item['before_verdict']} -> {item['after_verdict']}")
    for item in h34_compare:
        print(f"[rejudge-2] H3.4 {item['scenario']} {item['left']} vs {item['right']}: "
              f"resolvable {item['before_resolvable']}/{item['before_values']} -> "
              f"{item['after_resolvable']}/{item['after_values']} "
              f"(voided {item['voided_resolvable']}/{item['voided_values']}) "
              f"{item['before_verdict']} -> {item['after_verdict']}")
    print(f"[rejudge-2] verdict changes {changed_total}")
    print(f"[rejudge-2] wrote {REPEAT / 'rejudge_no_overtake.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
