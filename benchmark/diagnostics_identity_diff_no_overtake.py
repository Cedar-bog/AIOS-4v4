"""只读诊断：剔除三个已作废越位列后，重算 E3 原判据的逐位相等不一致计数。

**事后修正，口径与判据见 `PREREG_v2.md` 的「补充诊断 H」一节（在看到任何重算结果之前写定）。**
E3 的 H3.1 / H3.4 用 `experiments_aging_verdicts.identity_diff` 做逐位相等判定，比较对象是
「除四个标识列之外的所有列」（26 列），因此补充诊断 F 判定作废的
`overtake_pairs` / `overtaken_requests` / `max_overtaken` 三列同样进入了分子与分母。

本脚本：
- 只读 E3 归档，不发起任何运行；
- 不修改 `verdicts.{json,md}`（原归档保持原样，便于对照）；
- 先用全列重算并与 `verdicts.json` 逐位比对（自检）；
- 再用剔除三列后的列重算，并给出作废列单独贡献的不一致数。
产物写到 `docs-4v4/results-v2/aging/identity_diff_no_overtake.{json,md}`。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .experiments_aging_verdicts import (
    identity_diff,
    index_runs,
    load_raw,
    metric_columns,
    seeds_of,
)

ROOT = Path(__file__).resolve().parents[1]
AGING = ROOT / "docs-4v4" / "results-v2" / "aging"

VOIDED_METRICS = ("overtake_pairs", "overtaken_requests", "max_overtaken")


def _view(item: Dict[str, Any]) -> Dict[str, Any]:
    return {key: item[key] for key in ("scenario", "left", "right", "seeds",
                                       "values_compared", "mismatches")}


def main() -> int:
    rows = load_raw()
    runs = index_runs(rows)
    columns = metric_columns(rows)
    kept = [name for name in columns if name not in VOIDED_METRICS]
    dropped = [name for name in columns if name in VOIDED_METRICS]
    if not kept:
        raise SystemExit("[identity-diff-2] 剔除越位列后没有剩余列")

    archived = json.loads((AGING / "verdicts.json").read_text(encoding="utf-8"))
    entries: List[Tuple[str, Dict[str, Any]]] = [("H3.1", archived["H3.1"]["identity"]),
                                               ("H3.1 只报告（跨负载）",
                                                archived["H3.1_cross_report_only"]["identity"])]
    entries += [("H3.4", item) for item in archived["H3.4"]["identities"]]

    self_check_ok = archived["metric_columns"] == columns
    comparisons: List[Dict[str, Any]] = []
    for hypothesis, item in entries:
        scenario = item["scenario"]
        left = item["left"]
        right = item["right"]
        seeds = seeds_of(rows, scenario)
        full = identity_diff(runs, scenario, left, right, seeds, columns)
        after = identity_diff(runs, scenario, left, right, seeds, kept)
        voided = identity_diff(runs, scenario, left, right, seeds, dropped)
        if _view(full) != _view(item):
            self_check_ok = False
        comparisons.append({
            "hypothesis": hypothesis,
            "scenario": scenario,
            "left": left,
            "right": right,
            "seeds": len(seeds),
            "before_columns": len(columns),
            "after_columns": len(kept),
            "before_values": full["values_compared"],
            "after_values": after["values_compared"],
            "before_mismatches": full["mismatches"],
            "after_mismatches": after["mismatches"],
            "voided_values": voided["values_compared"],
            "voided_mismatches": voided["mismatches"],
            "still_not_identical": after["mismatches"] > 0,
            "before_examples": full["examples"],
            "after_examples": after["examples"],
        })

    payload = {
        "voided_metrics": list(VOIDED_METRICS),
        "columns_before": columns,
        "columns_after": kept,
        "self_check_matches_archive": self_check_ok,
        "comparisons": comparisons,
    }
    (AGING / "identity_diff_no_overtake.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    lines: List[str] = []
    lines.append("# E3 补充诊断（修正版）：剔除作废越位列后的逐位相等不一致计数")
    lines.append("")
    lines.append("**事后修正**；口径与判据见 `PREREG_v2.md` 的「补充诊断 H」（在看到任何重算结果之前写定）。")
    lines.append("脚本 `benchmark/diagnostics_identity_diff_no_overtake.py`；只读 E3 归档，"
                 "不发起任何运行，不修改 `verdicts.{json,md}`。")
    lines.append("")
    lines.append("剔除的三列（补充诊断 F 判定作废）：")
    lines.append("")
    for name in VOIDED_METRICS:
        present = "已剔除" if name in dropped else "本就不在列内"
        lines.append(f"- `{name}`（{present}）")
    lines.append("")
    lines.append(f"比较列数 {len(columns)} → **{len(kept)}**（含 `scenario` / `seed` / `predictor` "
                 f"等标识性数值列，口径与 `identity_diff` 一致）。")
    lines.append("")
    lines.append("## 零、自检")
    lines.append("")
    lines.append(f"- 用全列重算与 `verdicts.json` 逐位一致："
                 f"**{'是' if self_check_ok else '否'}**。")
    if not self_check_ok:
        lines.append("")
        lines.append("**自检未通过：本诊断自身作废，需先排查脚本。**")
        lines.append("")
        (AGING / "identity_diff_no_overtake.md").write_text("\n".join(lines) + "\n",
                                                          encoding="utf-8")
        print("[identity-diff-2] SELF-CHECK FAILED")
        return 2
    lines.append("")
    lines.append("## 一、逐（假设, 场景, 比较）")
    lines.append("")
    lines.append("| 假设 | 场景 | 比较 | 种子 | 列数 前→后 | 比较值 前→后 | 不一致 前→后 | "
                 "其中作废列 | 剔除后仍不一致 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in comparisons:
        lines.append(
            f"| {item['hypothesis']} | {item['scenario']} | {item['left']} vs {item['right']} | "
            f"{item['seeds']} | {item['before_columns']} → {item['after_columns']} | "
            f"{item['before_values']} → {item['after_values']} | "
            f"{item['before_mismatches']} → {item['after_mismatches']} | "
            f"{item['voided_mismatches']} / {item['voided_values']} | "
            f"{'是' if item['still_not_identical'] else '否'} |"
        )
    lines.append("")
    lines.append("## 二、判据结论")
    lines.append("")
    changed = [item for item in comparisons if not item["still_not_identical"]]
    lines.append(f"- 剔除后「不一致 = 0」的比较 **{len(changed)} / {len(comparisons)}** 个"
                 f"（判据：> 0 则必须在报告附录 C 新增一行并重新审视该假设）。")
    total_before = sum(item["before_mismatches"] for item in comparisons)
    total_after = sum(item["after_mismatches"] for item in comparisons)
    total_voided = sum(item["voided_mismatches"] for item in comparisons)
    lines.append(f"- 合计不一致处 {total_before} → **{total_after}**；其中来自作废列的 {total_voided} 处。")
    lines.append("- 计数以剔除后为准；剔除前数值同时保留，便于对照。")
    lines.append("")

    (AGING / "identity_diff_no_overtake.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[identity-diff-2] columns {len(columns)} -> {len(kept)} (dropped {dropped})")
    print(f"[identity-diff-2] self-check matches archive: {self_check_ok}")
    for item in comparisons:
        print(f"[identity-diff-2] {item['hypothesis']} {item['scenario']} "
              f"{item['left']} vs {item['right']}: mismatches "
              f"{item['before_mismatches']}/{item['before_values']} -> "
              f"{item['after_mismatches']}/{item['after_values']} "
              f"(voided {item['voided_mismatches']}/{item['voided_values']}) "
              f"still_not_identical={item['still_not_identical']}")
    print(f"[identity-diff-2] wrote {AGING / 'identity_diff_no_overtake.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
