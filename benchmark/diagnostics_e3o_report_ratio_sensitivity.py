"""E3o：报告 §5.31 / §5.34 中 `N0/S1 = 0.8771` 的剔除敏感性（预注册见 PREREG_v2.md §E3o）。

**只读事后分析，不发起任何运行，不修改任何既有归档；不删除任何归档运行。**
范围：`v2_continuous_long_heavy`、种子 0–2、12 个条件；未配对条件均值口径与 §E3h-post2 的 H-R4 表一致。
产物写到 `docs-4v4/results-v2/aging-report-ratio-sensitivity/`。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .diagnostics_e3l_arrival_fidelity import SESSIONS, SCENARIO_LONG_HEAVY, _fmt
from .diagnostics_e3n_model_vs_reference_sensitivity import (
    TARGET_LABEL, _flagged, _read_model, _read_reference, _unpaired_means,
)

OUT_ROOT = Path("docs-4v4/results-v2/aging-report-ratio-sensitivity")
THRESH_RATIO = 0.95
RECORDED_E3H_POST2 = {"S1": 0.8771, "S2": 0.8774}
RECORDED_OTHERS_RANGE = (0.957, 0.981)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT_ROOT)
    args = parser.parse_args(argv)
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    references = {session: _read_reference(path, session) for session, path in SESSIONS}
    model_records = _read_model()
    labels = sorted({record["label"] for record in references["S3"]})

    def _ratios(drop: bool, ref: str) -> Dict[str, Optional[float]]:
        model = _unpaired_means([r for r in model_records if not (drop and _flagged(r))])
        other = _unpaired_means([r for r in references[ref] if not (drop and _flagged(r))])
        return {label: (None if label not in model or label not in other or not other[label]
                        else model[label] / other[label])
                for label in labels}

    quantity_1 = {ref: {"before": _ratios(False, ref), "after": _ratios(True, ref)}
                  for ref in ("S1", "S2", "S3")}

    def _others_range(values: Dict[str, Optional[float]]) -> Dict[str, Optional[float]]:
        others = [value for label, value in values.items()
                  if label != TARGET_LABEL and value is not None]
        return {"min": round(min(others), 6) if others else None,
                "max": round(max(others), 6) if others else None,
                "n": len(others)}

    quantity_2 = {
        "before": _others_range(quantity_1["S1"]["before"]),
        "after": _others_range(quantity_1["S1"]["after"]),
        "recorded_e3h_post2": {"min": RECORDED_OTHERS_RANGE[0], "max": RECORDED_OTHERS_RANGE[1]},
    }

    quantity_3 = {ref: {label: (None if quantity_1[ref]["before"][label] is None
                                or quantity_1[ref]["after"][label] is None
                                else round(quantity_1[ref]["after"][label]
                                           - quantity_1[ref]["before"][label], 6))
                        for label in labels}
                  for ref in ("S1", "S2", "S3")}

    after_s1 = quantity_1["S1"]["after"][TARGET_LABEL]
    h_o1 = bool(after_s1 is not None and after_s1 >= THRESH_RATIO)

    payload = {
        "scope": SCENARIO_LONG_HEAVY,
        "labels": labels,
        "target_label": TARGET_LABEL,
        "threshold": THRESH_RATIO,
        "recorded_e3h_post2": RECORDED_E3H_POST2,
        "quantity_1_ratios": quantity_1,
        "quantity_2_others_range": quantity_2,
        "quantity_3_change_exploratory": quantity_3,
        "hypotheses": {
            "H-O1": {"type": "验证性", "threshold": THRESH_RATIO,
                     "ratio4_after_S1": None if after_s1 is None else round(after_s1, 6),
                     "passed": h_o1},
            "H-O2": {"type": "探索性", "note": "量 2 与量 3；只记录，不判定"},
        },
        "unchanged": "不改判 §E3h-post2 的 H-R1 / H-R2；H-R4 原始数字保留；不删除任何归档运行。",
    }
    (out_root / "report_ratio_sensitivity.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# E3o：报告 §5.31 / §5.34 中 `N0/S1 = 0.8771` 的剔除敏感性（预注册、只读）")
    lines.append("")
    lines.append("口径与判据见 `PREREG_v2.md` §E3o（写于本节任何计算之前；"
                 "**披露**：本节动机来自 §E3n 的 H-N2 成立，不是盲设计）；"
                 "脚本 `benchmark/diagnostics_e3o_report_ratio_sensitivity.py`。")
    lines.append("**只读事后分析，不发起任何运行，不修改任何既有归档；不删除任何归档运行。**")
    lines.append("**不改判 §E3h-post2 的 H-R1 / H-R2；H-R4 的原始数字（0.8771 / 0.8774、"
                 "其余 11 个条件 0.957–0.981）原样保留，只追加剔除后的数字与限定语。**")
    lines.append("")
    lines.append("## 一、量 1：`N0/参照` 的未配对比值（剔除前后）")
    lines.append("")
    lines.append("| 条件 | N0/S1 前 | N0/S1 后 | N0/S2 前 | N0/S2 后 | N0/S3 前 | N0/S3 后 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for label in labels:
        cells = [quantity_1[ref][state][label] for ref in ("S1", "S2", "S3")
                 for state in ("before", "after")]
        lines.append(f"| {label} | " + " | ".join(_fmt(value) for value in cells) + " |")
    lines.append("")
    lines.append(f"- §E3h-post2 记录值核对：`ratio_4` 的 `N0/S1` 前 = "
                 f"{_fmt(quantity_1['S1']['before'][TARGET_LABEL])}（记录 0.8771）、"
                 f"`N0/S2` 前 = {_fmt(quantity_1['S2']['before'][TARGET_LABEL])}（记录 0.8774）。")
    lines.append("")
    lines.append("## 二、量 2：其余 11 个条件上 `N0/S1` 的范围")
    lines.append("")
    lines.append("| 口径 | 最小值 | 最大值 | 条件数 |")
    lines.append("| --- | --- | --- | --- |")
    for title, info in (("剔除前", quantity_2["before"]), ("剔除后", quantity_2["after"]),
                        ("§E3h-post2 记录", quantity_2["recorded_e3h_post2"])):
        n = info.get("n", "11")
        lines.append(f"| {title} | {_fmt(info['min'])} | {_fmt(info['max'])} | {n} |")
    lines.append("")
    lines.append("## 三、判据")
    lines.append("")
    lines.append(f"- **H-O1（验证性）**：剔除后 `ratio_4` 的 `N0/S1` ≥ {THRESH_RATIO} → "
                 f"**{'成立（「模型自身约 12% 的偏差」在剔除后不成立，报告必须改写）' if h_o1 else '不成立（偏差在剔除后仍然存在）'}**；"
                 f"剔除后 {_fmt(after_s1)}。")
    lines.append("- **H-O2（探索性）**：量 2 与量 3；只记录，不判定。")
    lines.append("")
    lines.append("## 四、量 3：比值变化（探索性，剔除后 − 剔除前）")
    lines.append("")
    lines.append("| 条件 | Δ(N0/S1) | Δ(N0/S2) | Δ(N0/S3) |")
    lines.append("| --- | --- | --- | --- |")
    for label in labels:
        lines.append(f"| {label} | {_fmt(quantity_3['S1'][label])} | {_fmt(quantity_3['S2'][label])} | "
                     f"{_fmt(quantity_3['S3'][label])} |")
    lines.append("")
    lines.append("## 五、复现命令")
    lines.append("")
    lines.append("```bash")
    lines.append("PYTHONUTF8=1 python -m benchmark.diagnostics_e3o_report_ratio_sensitivity 2>&1 | \\")
    lines.append("  tee docs-4v4/results-v2/diagnostics_e3o_report_ratio_sensitivity_run.log")
    lines.append("```")
    lines.append("")
    lines.append("## 六、局限")
    lines.append("")
    lines.append("- 剔除只用于敏感性；不删除任何归档运行，也不改判 H-R1 / H-R2。")
    lines.append("- 模型 N0 只有种子 0–2，且不含到达列，不受剔除规则约束。")
    lines.append("")
    (out_root / "report_ratio_sensitivity.md").write_text("\n".join(lines) + "\n",
                                                          encoding="utf-8")

    print(f"[e3o] ratio_4 N0/S1 before={quantity_1['S1']['before'][TARGET_LABEL]} "
          f"after={after_s1} H-O1={h_o1}")
    print(f"[e3o] ratio_4 N0/S2 before={quantity_1['S2']['before'][TARGET_LABEL]} "
          f"after={quantity_1['S2']['after'][TARGET_LABEL]}")
    print(f"[e3o] others range before={quantity_2['before']} after={quantity_2['after']}")
    print(f"[e3o] wrote {out_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
