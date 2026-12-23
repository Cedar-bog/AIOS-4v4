"""只读诊断：E3c 三个变体处置的敏感性复核（补充诊断 K）。

**口径与判据见 `PREREG_v2.md` 的「补充诊断 K」（在看到任何结果之前写定；仅在 H-J1 或 H-J2
成立时执行）。**

补充诊断 J 判定 H3c-8 ①（`fifo` 的 `overtake_pairs == 0`）的 24 处违反全部是口径 R 的伪影，
因此报告「R3 / R3b / R3c-post 三个变体整体作废、本报告不使用它们的任何指标」的触发条件不再
成立。本脚本量化「排除这三个变体」与「包含这三个变体」两种口径下 E3c 各项聚合的差异：

- 数据来源只有归档 `aging-replay/raw_runs.csv`（876 行），**不重放、不发起任何运行**；
- 用 `experiments_aging_replay` 的 `_identity` / `_monotone` / `_fidelity_checks` 原函数重算，
  行的类型还原方式与补充诊断 I 相同；
- 两种口径：(a) 排除（仅 R0 / R1 / R2）；(b) 包含（全部六个变体）；
- 三列在两种口径下都从比较列中剔除（`NUMERIC_COLUMNS` 23 → 20）；
- 自检：全部 876 行、23 列重算的 `_identity` / `_monotone` 必须与归档 `summary.json` 逐位一致。

产物写到 `docs-4v4/results-v2/aging-replay/variant_sensitivity.{json,md}`（新文件）。
"""

from __future__ import annotations

import csv
import json
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple

from . import experiments_aging_replay as replay
from .experiments_aging_replay import (
    NUMERIC_COLUMNS,
    OUT_ROOT,
    _fidelity_checks,
    _identity,
    _monotone,
)

ROOT = Path(__file__).resolve().parents[1]
VOIDED = ("overtake_pairs", "overtaken_requests", "max_overtaken")
SCOPE_EXCLUDED = ("R0", "R1", "R2")
REMAINING_CHECKS = ("delivered_violations", "peak_concurrency_violations",
                    "notify_violations", "branch_mismatch_runs")


def _coerce(value: Optional[str]) -> Any:
    if value is None or value == "":
        return value
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        return value


def _load_rows() -> List[Dict[str, Any]]:
    with (OUT_ROOT / "raw_runs.csv").open(encoding="utf-8", newline="") as fh:
        return [{key: _coerce(value) for key, value in row.items()}
                for row in csv.DictReader(fh)]


@contextmanager
def _columns(columns: Sequence[str]) -> Iterator[None]:
    """`_identity` 在调用时读取模块级 `NUMERIC_COLUMNS`，这里只临时替换该常量。"""
    original = replay.NUMERIC_COLUMNS
    replay.NUMERIC_COLUMNS = tuple(columns)
    try:
        yield
    finally:
        replay.NUMERIC_COLUMNS = original


def _identity_key(entry: Dict[str, Any]) -> Tuple[str, str, str, str]:
    return (entry["variant"], entry["scenario"], entry["left"], entry["right"])


def _monotone_key(entry: Dict[str, Any]) -> Tuple[str, str, str, str, str]:
    return (entry["variant"], entry["scenario"], entry["column"], entry["left"], entry["right"])


def _diff_shared(left: Sequence[Dict[str, Any]], right: Sequence[Dict[str, Any]],
                 key) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    index_left = {key(item): item for item in left}
    index_right = {key(item): item for item in right}
    shared: List[Dict[str, Any]] = []
    for name in sorted(set(index_left) & set(index_right)):
        a = index_left[name]
        b = index_right[name]
        shared.append({"key": list(name), "excluded": a, "included": b, "identical": a == b})
    only_included = [index_right[name] for name in sorted(set(index_right) - set(index_left))]
    return shared, only_included


def _by_variant(entries: Sequence[Dict[str, Any]], scope: str) -> List[Dict[str, Any]]:
    rows: Dict[str, Dict[str, Any]] = {}
    for entry in entries:
        item = rows.setdefault(entry["variant"], {
            "variant": entry["variant"], "scope": scope, "entries": 0,
            "direction_consistent": 0, "all_strict": 0, "reverse_total": 0,
            "ties_total": 0, "strict_expected_total": 0,
        })
        item["entries"] += 1
        item["direction_consistent"] += 1 if entry["direction_consistent"] else 0
        item["all_strict"] += 1 if entry["all_strict"] else 0
        item["reverse_total"] += int(entry["reverse"])
        item["ties_total"] += int(entry["ties"])
        item["strict_expected_total"] += int(entry["strict_expected"])
    return [rows[name] for name in sorted(rows)]


def main() -> int:
    rows = _load_rows()
    kept = [name for name in NUMERIC_COLUMNS if name not in VOIDED]
    if len(kept) != len(NUMERIC_COLUMNS) - len(VOIDED):
        raise SystemExit("[e3c-sensitivity] 三列未全部落在 NUMERIC_COLUMNS 内")

    archived = json.loads((OUT_ROOT / "summary.json").read_text(encoding="utf-8"))

    full_identity = _identity(rows)
    full_monotone = _monotone(rows)
    full_checks = _fidelity_checks(rows)
    identity_matches = full_identity == archived["identity"]
    monotone_matches = full_monotone == archived["monotone"]
    checks_matches = full_checks == archived["fidelity_checks"]
    self_check = identity_matches and monotone_matches

    rows_excluded = [row for row in rows if row["variant"] in SCOPE_EXCLUDED]
    with _columns(kept):
        identity_excluded = _identity(rows_excluded)
        identity_included = _identity(rows)
        monotone_excluded = _monotone(rows_excluded)
        monotone_included = _monotone(rows)
    checks_excluded = _fidelity_checks(rows_excluded)
    checks_included = _fidelity_checks(rows)

    identity_shared, identity_only = _diff_shared(identity_excluded, identity_included,
                                                  _identity_key)
    monotone_shared, monotone_only = _diff_shared(monotone_excluded, monotone_included,
                                                  _monotone_key)
    identity_diff = [item for item in identity_shared if not item["identical"]]
    monotone_diff = [item for item in monotone_shared if not item["identical"]]

    h_k1 = not identity_diff
    h_k2 = not monotone_diff
    h_k3 = all(int(checks_excluded[name]) == 0 and int(checks_included[name]) == 0
               for name in REMAINING_CHECKS)

    payload = {
        "voided_columns": list(VOIDED),
        "columns_full": list(NUMERIC_COLUMNS),
        "columns_kept": kept,
        "rows_total": len(rows),
        "rows_excluded_scope": len(rows_excluded),
        "self_check": {
            "identity_matches_archive": identity_matches,
            "monotone_matches_archive": monotone_matches,
            "fidelity_checks_matches_archive": checks_matches,
            "fidelity_checks_note": "附加自检（不在预注册判据内）；归档的 "
                                    "`fifo_overtake_violations` 是口径 R 数值，已作废。",
        },
        "identity": {
            "full_23": full_identity,
            "excluded_20": identity_excluded,
            "included_20": identity_included,
            "shared_entries": len(identity_shared),
            "shared_diff": [item["key"] for item in identity_diff],
            "only_included": identity_only,
        },
        "monotone": {
            "full": full_monotone,
            "excluded": monotone_excluded,
            "included": monotone_included,
            "shared_entries": len(monotone_shared),
            "shared_diff": [item["key"] for item in monotone_diff],
            "only_included": monotone_only,
            "by_variant_excluded": _by_variant(monotone_excluded, "排除"),
            "by_variant_included": _by_variant(monotone_included, "包含"),
        },
        "fidelity": {
            "remaining_checks": list(REMAINING_CHECKS),
            "excluded": checks_excluded,
            "included": checks_included,
        },
        "hypotheses": {"H-K1": h_k1, "H-K2": h_k2, "H-K3": h_k3},
        "notes": [
            "`_crosscheck` 与 `_verdicts` 在源码里硬编码 `variant == \"R0\"`，两种口径下完全相同，"
            "本诊断不重复计算。",
            "口径 R 的 `fifo_overtake_violations` 仅作记录并标注作废，不进入 H-K3。",
        ],
    }
    (OUT_ROOT / "variant_sensitivity.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# 补充诊断 K：E3c 三个变体处置的敏感性复核")
    lines.append("")
    lines.append("**预注册、只读**；口径与判据见 `PREREG_v2.md` 的「补充诊断 K」"
                 "（在看到任何结果之前写定）。触发条件：补充诊断 J 判定 H-J1 成立。")
    lines.append("脚本 `benchmark/diagnostics_e3c_variant_sensitivity.py`；"
                 "数据来源只有归档 `aging-replay/raw_runs.csv`，不重放、不发起任何运行，"
                 "不修改 `aging-replay/` 的任何既有文件。")
    lines.append("")
    lines.append("## 零、自检")
    lines.append("")
    lines.append(f"- 全部 {len(rows)} 行、{len(NUMERIC_COLUMNS)} 列重算的 `_identity` 与归档 "
                 f"`summary.json` 逐位一致：**{'是' if identity_matches else '否'}**。")
    lines.append(f"- 全部 {len(rows)} 行重算的 `_monotone` 与归档 `summary.json` 逐位一致："
                 f"**{'是' if monotone_matches else '否'}**。")
    lines.append(f"- 附加自检（不在预注册判据内）：`_fidelity_checks` 与归档逐位一致："
                 f"**{'是' if checks_matches else '否'}**；归档的 `fifo_overtake_violations` = "
                 f"{full_checks['fifo_overtake_violations']} 是口径 R 数值，已作废。")
    if not self_check:
        lines.append("")
        lines.append("**自检未通过：本诊断自身作废，需先排查脚本。**")
        lines.append("")
        (OUT_ROOT / "variant_sensitivity.md").write_text("\n".join(lines) + "\n",
                                                         encoding="utf-8")
        print("[e3c-sensitivity] SELF-CHECK FAILED")
        return 2

    lines.append("")
    lines.append("## 一、口径")
    lines.append("")
    lines.append(f"- 比较列：`NUMERIC_COLUMNS` {len(NUMERIC_COLUMNS)} → **{len(kept)}**"
                 f"（剔除 `overtake_pairs` / `overtaken_requests` / `max_overtaken`）。")
    lines.append(f"- 口径 (a) **排除**：仅 R0 / R1 / R2，{len(rows_excluded)} 行。")
    lines.append(f"- 口径 (b) **包含**：全部六个变体，{len(rows)} 行。")
    lines.append("- `_crosscheck` 与 `_verdicts` 在源码里硬编码 `variant == \"R0\"`，"
                 "两种口径下完全相同，本诊断不重复计算。")
    lines.append("")
    lines.append("## 二、H-K1：恒等性（`_identity`）")
    lines.append("")
    lines.append(f"共有条目 {len(identity_shared)} 条（R0 / R1 / R2），"
                 f"两种口径下逐条不一致的条目数：**{len(identity_diff)}**。")
    lines.append("")
    lines.append("| 变体 | 场景 | 比较 | 种子 | (a) 比较值 / 不一致 | (b) 比较值 / 不一致 | 相同 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in identity_shared:
        a = item["excluded"]
        b = item["included"]
        lines.append(f"| {a['variant']} | {a['scenario']} | {a['left']} vs {a['right']} | "
                     f"{a['seeds']} | {a['values_compared']} / {a['mismatches']} | "
                     f"{b['values_compared']} / {b['mismatches']} | "
                     f"{'是' if item['identical'] else '**否**'} |")
    lines.append("")
    lines.append(f"仅口径 (b) 有的条目 {len(identity_only)} 条（重新纳入的 R3 / R3b / R3c-post）：")
    lines.append("")
    lines.append("| 变体 | 场景 | 比较 | 种子 | 比较值 | 不一致 | 仍不一致 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in identity_only:
        lines.append(f"| {item['variant']} | {item['scenario']} | {item['left']} vs {item['right']} | "
                     f"{item['seeds']} | {item['values_compared']} | {item['mismatches']} | "
                     f"{'是' if item['mismatches'] > 0 else '否'} |")
    lines.append("")
    lines.append(f"- **H-K1 {'成立' if h_k1 else '不成立'}**"
                 f"（判据：共有条目逐条相同；包含变体只是增加条目）。")
    lines.append("")
    lines.append("## 三、H-K2：单调性（`_monotone`）")
    lines.append("")
    lines.append(f"共有条目 {len(monotone_shared)} 条，两种口径下逐条不一致的条目数："
                 f"**{len(monotone_diff)}**。")
    lines.append("")
    lines.append("| 变体 | 口径 | 条目数 | 方向一致 | 全部严格 | reverse 合计 | ties 合计 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in _by_variant(monotone_excluded, "排除") + _by_variant(monotone_included, "包含"):
        lines.append(f"| {item['variant']} | {item['scope']} | {item['entries']} | "
                     f"{item['direction_consistent']} | {item['all_strict']} | "
                     f"{item['reverse_total']} | {item['ties_total']} |")
    lines.append("")
    if monotone_diff:
        lines.append("共有条目中不一致的条目：")
        lines.append("")
        for item in monotone_diff:
            a = item["excluded"]
            b = item["included"]
            lines.append(f"- `{a['variant']}/{a['scenario']}/{a['column']}/{a['left']}→{a['right']}`："
                         f"(a) strict={a['strict_expected']} ties={a['ties']} "
                         f"reverse={a['reverse']}；(b) strict={b['strict_expected']} "
                         f"ties={b['ties']} reverse={b['reverse']}")
        lines.append("")
    lines.append(f"- **H-K2 {'成立' if h_k2 else '不成立'}**"
                 f"（判据：共有条目逐条相同；包含变体只是增加条目）。")
    lines.append("")
    lines.append("## 四、H-K3：保真自检剩余四项")
    lines.append("")
    lines.append("| 检查 | 口径 (a) 排除 | 口径 (b) 包含 |")
    lines.append("| --- | --- | --- |")
    for name in REMAINING_CHECKS:
        lines.append(f"| `{name}` | {checks_excluded[name]} | {checks_included[name]} |")
    lines.append(f"| 口径 R `fifo_overtake_violations`（已作废，仅记录） | "
                 f"{checks_excluded['fifo_overtake_violations']} | "
                 f"{checks_included['fifo_overtake_violations']} |")
    lines.append("")
    lines.append(f"- **H-K3 {'成立' if h_k3 else '不成立'}**"
                 f"（判据：剔除三列后剩余四项在两种口径下都是 0 违反）。")
    lines.append("")
    lines.append("## 五、判据结论")
    lines.append("")
    lines.append(f"- H-K1：{'成立' if h_k1 else '不成立'}；H-K2：{'成立' if h_k2 else '不成立'}；"
                 f"H-K3：{'成立' if h_k3 else '不成立'}。")
    if not (h_k1 and h_k2 and h_k3):
        lines.append("- 至少一个假设不成立：必须在报告附录 C 新增一行并重新审视对应结论。")
    else:
        lines.append("- 三个假设全部成立：恒等性、单调性与剩余四项保真检查都不受「排除三个变体」"
                     "这一处置影响；两种口径的数字都已在上文给出，不得只报有利的一侧。")
    lines.append("- 无论成立与否，报告 5.21 与附录 B / C 中「本报告不使用它们的任何指标」的处置"
                 "必须改写：其触发条件（H3c-8 ① 未通过）已由补充诊断 J 判定为口径 R 伪影。")
    lines.append("- `aging-replay/` 的既有文件未修改；口径 R 的三列在本归档中一律作废。")
    lines.append("")

    (OUT_ROOT / "variant_sensitivity.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"[e3c-sensitivity] rows {len(rows)} (excluded scope {len(rows_excluded)}), "
          f"columns {len(NUMERIC_COLUMNS)} -> {len(kept)}")
    print(f"[e3c-sensitivity] self-check identity={identity_matches} monotone={monotone_matches} "
          f"fidelity={checks_matches}")
    print(f"[e3c-sensitivity] identity shared {len(identity_shared)} diff {len(identity_diff)}, "
          f"only-included {len(identity_only)}")
    print(f"[e3c-sensitivity] monotone shared {len(monotone_shared)} diff {len(monotone_diff)}, "
          f"only-included {len(monotone_only)}")
    print(f"[e3c-sensitivity] H-K1={h_k1} H-K2={h_k2} H-K3={h_k3}")
    print(f"[e3c-sensitivity] wrote {OUT_ROOT / 'variant_sensitivity.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
