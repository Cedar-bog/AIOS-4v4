"""只读诊断：越位列污染的全归档清点 + E3b-2 自身聚合的重算。

**事后修正，口径与判据见 `PREREG_v2.md` 的「补充诊断 I」（在看到任何重算结果之前写定）。**

补充诊断 F 只覆盖 44 个带 `events.jsonl` 的归档运行；A / G / H 只重算了三处聚合。本脚本：

- 清点仓库内所有出现 `overtake_pairs` / `overtaken_requests` / `max_overtaken` 的文件，
  逐个按**产生该归档的脚本代码**判定来源（不靠列名猜测），并判定能否用口径 T 重算；
- 用与 `benchmark/experiments_aging_repeat.py` 完全相同的口径重算 `aging-repeat/summary.json`
  的 `repeat_summary`，唯一差别是 `columns` 剔除三列；
- 先用全部 24 列重算并与归档逐位比对（自检），不通过则本诊断自身作废；
- 不修改任何归档，不发起任何运行。

产物写到 `docs-4v4/results-v2/dispatch-reconstruction/overtake_contamination_sweep.{json,md}`。
"""

from __future__ import annotations

import csv
import json
from fnmatch import fnmatch
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .experiments_aging import RUN_COLUMNS
from .experiments_aging_repeat import LABELS, SEEDS, _numeric_columns

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs-4v4" / "results-v2"
REPEAT = RESULTS / "aging-repeat"
OUT_DIR = RESULTS / "dispatch-reconstruction"

VOIDED = ("overtake_pairs", "overtaken_requests", "max_overtaken")
KEY_METRICS = ("response_mean", "response_p95", "queue_mean", "queue_max",
               "long_p99_queue_wait_ms", "jain_slowdown", "goodput_rps", "pred_mae")

# 口径判定一律来自产生脚本的代码；`marker` 必须在产生脚本里出现，否则该条判定不成立。
SRC_R_E3 = "口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms）"
SRC_R_MEASURED = "口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms）"
SRC_REPLAY = "离线重放：real_replay.overtaking（到达即入队，构造上自洽）"
SRC_AUDIT = "审计产物（本轮或既有诊断自身）"
SRC_TEXT = "文本引用（报告 / 预注册 / 审计记录）"
SRC_LOG = "运行日志（打印口径 R 数值）"
SRC_CODE = "产生脚本源码（非数据）"

# (路径模式, 产生脚本, 来源判定, 口径 T 可重算, marker)
SPECS: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("docs-4v4/results-v2/aging/raw_runs.csv", "benchmark/experiments_aging.py", SRC_R_E3,
     "否：E3 的 job 目录已删除，归档内无 events.jsonl", "def _overtaking"),
    ("docs-4v4/results-v2/aging/aging_summary.csv", "benchmark/experiments_aging.py", SRC_R_E3,
     "否：同上", "SUMMARY_METRICS"),
    ("docs-4v4/results-v2/aging/aging_paired.csv", "benchmark/experiments_aging.py", SRC_R_E3,
     "否：同上", "PAIRED_METRICS"),
    ("docs-4v4/results-v2/aging/verdicts.json",
     "benchmark/experiments_aging_verdicts.py", SRC_R_E3,
     "否：读 raw_runs.csv 的口径 R 列", "overtake_pairs"),
    ("docs-4v4/results-v2/aging/verdicts.md",
     "benchmark/experiments_aging_verdicts.py", SRC_R_E3,
     "否：读 raw_runs.csv 的口径 R 列", "overtake_pairs"),
    ("docs-4v4/results-v2/aging/identity_diff_no_overtake.*",
     "benchmark/diagnostics_identity_diff_no_overtake.py", SRC_AUDIT,
     "不适用", "VOIDED_METRICS"),
    ("docs-4v4/results-v2/aging-repeat/raw_runs.csv",
     "benchmark/experiments_aging.py", SRC_R_E3,
     "否：E3b-2 的 job 目录已删除（列由 `_run_job` 产生，`run_repeats` 写出）",
     "def _overtaking"),
    ("docs-4v4/results-v2/aging-repeat/summary.json",
     "benchmark/experiments_aging_repeat.py", SRC_R_E3,
     "否：同上（本诊断重算对象）", "def summarize"),
    ("docs-4v4/results-v2/aging-repeat/summary.md",
     "benchmark/experiments_aging_repeat.py", SRC_R_E3,
     "否：同上（本诊断重算对象）", "key_metrics"),
    ("docs-4v4/results-v2/aging-repeat/attempt1_label_major/raw_runs.csv",
     "benchmark/experiments_aging.py", SRC_R_E3,
     "否：失败尝试归档（label-major 顺序），仅作审计留痕", "def _overtaking"),
    ("docs-4v4/results-v2/aging-repeat/attempt1_label_major/run.log",
     "benchmark/experiments_aging_repeat.py", SRC_LOG,
     "否：失败尝试归档的日志文本", "overtake_pairs="),
    ("docs-4v4/results-v2/aging-repeat/identity_noise.json",
     "benchmark/experiments_aging_identity_noise.py", SRC_R_E3,
     "否：噪声带来自 E3b-2 归档", "overtake_pairs"),
    ("docs-4v4/results-v2/aging-repeat/identity_noise.md",
     "benchmark/experiments_aging_identity_noise.py", SRC_R_E3,
     "否：噪声带来自 E3b-2 归档", "overtake_pairs"),
    ("docs-4v4/results-v2/aging-repeat/identity_noise_no_overtake.*",
     "benchmark/diagnostics_identity_noise_no_overtake.py", SRC_AUDIT,
     "不适用", "VOIDED_METRICS"),
    ("docs-4v4/results-v2/aging-repeat/rejudge.json",
     "benchmark/experiments_aging_noise_rejudge.py", SRC_R_E3,
     "否：噪声带来自 E3b-2 归档", "H35_METRICS"),
    ("docs-4v4/results-v2/aging-repeat/rejudge.md",
     "benchmark/experiments_aging_noise_rejudge.py", SRC_R_E3,
     "否：噪声带来自 E3b-2 归档", "H35_METRICS"),
    ("docs-4v4/results-v2/aging-repeat/rejudge_no_overtake.*",
     "benchmark/diagnostics_rejudge_no_overtake.py", SRC_AUDIT,
     "不适用", "VOIDED_METRICS"),
    ("docs-4v4/results-v2/aging-replay/raw_runs.csv",
     "benchmark/experiments_aging_replay.py", SRC_R_E3,
     "否：job 目录已删除；可用确定性重放重新生成（需另行预注册）", "\"overtaking\": _overtaking"),
    ("docs-4v4/results-v2/aging-replay/summary.json",
     "benchmark/experiments_aging_replay.py", SRC_R_E3,
     "否：同上", "def _fidelity_checks"),
    ("docs-4v4/results-v2/aging-replay/summary.md",
     "benchmark/experiments_aging_replay.py", SRC_R_E3,
     "否：同上", "def _fidelity_checks"),
    ("docs-4v4/results-v2/aging-replay/overtake_reference.md",
     "benchmark/diagnostics_overtake_reference.py", SRC_AUDIT,
     "不适用", "overtake"),
    ("docs-4v4/results-v2/aging_run_*.log", "benchmark/experiments_aging.py", SRC_LOG,
     "否：日志文本", "overtake_pairs="),
    ("docs-4v4/results-v2/aging_repeat_run.log",
     "benchmark/experiments_aging_repeat.py", SRC_LOG,
     "否：日志文本", "overtake_pairs="),
    ("docs-4v4/results-v2/real-replay*/replay_fidelity.csv", "benchmark/real_replay.py",
     SRC_R_MEASURED, "是：实测侧可用口径 T 重算（已由补充诊断 F 处置）", "def measured_metrics"),
    ("docs-4v4/results-v2/real-replay*/replay_runs.csv", "benchmark/real_replay.py",
     SRC_REPLAY, "不适用：重放侧构造上自洽", "def overtaking"),
    ("docs-4v4/results-v2/real-replay*/replay_summary.json", "benchmark/real_replay.py",
     SRC_REPLAY, "不适用：重放侧构造上自洽", "def overtaking"),
    ("docs-4v4/results-v2/_scratch_replay_v3_seed0/*", "benchmark/real_replay.py",
     SRC_R_MEASURED, "是：实测侧可用口径 T 重算（已由补充诊断 F 处置）", "def measured_metrics"),
    ("docs-4v4/results-v2/real-v3-rho/rho_sweep_runs.csv", "benchmark/real_rho_sweep.py",
     SRC_REPLAY, "不适用：replay_policy 离线重放", "replay_policy"),
    ("docs-4v4/results-v2/real-replay-mask/mask_runs.csv", "benchmark/real_replay_mask.py",
     SRC_REPLAY, "不适用：replay_policy 离线重放", "replay_policy"),
    ("docs-4v4/results-v2/rank-scale*/scale_runs.csv", "benchmark/experiments_rank_scale.py",
     SRC_REPLAY, "不适用：离线重放", "overtake_pairs"),
    ("docs-4v4/results-v2/cross-impl/cross_impl_cells.csv", "benchmark/cross_impl_check.py",
     SRC_REPLAY, "不适用：两侧均为离线重放", "overtake_pairs_replay"),
    ("docs-4v4/results-v2/dispatch-reconstruction/*",
     "benchmark/diagnostics_dispatch_reconstruction.py", SRC_AUDIT, "不适用", "overtake"),
    ("docs-4v4/results-v2/AUDIT_v2.md", "—", SRC_TEXT, "不适用", ""),
    ("docs-4v4/results-v2/PREREG_v2.md", "—", SRC_TEXT, "不适用", ""),
    ("docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md", "—", SRC_TEXT, "不适用", ""),
    ("README.md", "—", SRC_TEXT, "不适用", ""),
    ("benchmark/*.py", "—", SRC_CODE, "不适用", ""),
)

# 「被引用」的判定方式：在下列散文中检索标记字符串，命中即视为该数字被引用。
PROSE = ("docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md", "docs-4v4/results-v2/AUDIT_v2.md")

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules"}
SKIP_SUFFIXES = {".pyc", ".gz", ".pdf", ".tex"}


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


def _load_raw(path: Path) -> List[Dict[str, Any]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return [{key: _coerce(value) for key, value in row.items()}
                for row in csv.DictReader(fh)]


def _summarize(rows: Sequence[Dict[str, Any]], columns: Sequence[str]) -> Dict[str, Any]:
    """与 `experiments_aging_repeat.summarize` 逐行等价，唯一差别是显式给定 `columns`。"""
    groups: Dict[Tuple[int, str], List[Dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault((int(row["seed"]), row["label"]), []).append(row)

    per_group: List[Dict[str, Any]] = []
    for (seed, label), items in sorted(groups.items()):
        spread: Dict[str, Any] = {}
        identical_columns = 0
        for column in columns:
            values = [float(item[column]) for item in items]
            low, high = min(values), max(values)
            mean = fmean(values)
            spread[column] = {
                "min": low,
                "max": high,
                "range": high - low,
                "rel_range": (high - low) / mean if mean else None,
                "identical": high == low,
            }
            if high == low:
                identical_columns += 1
        per_group.append({
            "seed": seed,
            "label": label,
            "repeats": len(items),
            "columns": len(columns),
            "identical_columns": identical_columns,
            "spread": spread,
        })

    cross: List[Dict[str, Any]] = []
    for seed in SEEDS:
        left = [row for row in rows if int(row["seed"]) == seed and row["label"] == "shortest"]
        right = [row for row in rows if int(row["seed"]) == seed and row["label"] == "ratio_inf"]
        for rep, (a, b) in enumerate(zip(left, right)):
            differing = [column for column in columns if a[column] != b[column]]
            cross.append({
                "seed": seed,
                "rep": rep,
                "differing_columns": len(differing),
                "columns": len(columns),
                "examples": differing[:6],
            })

    sequence = [
        {
            "order": int(row["order"]),
            "seed": int(row["seed"]),
            "label": row["label"],
            "rep": int(row["rep"]),
            "response_mean": float(row["response_mean"]),
            "queue_max": float(row["queue_max"]),
        }
        for row in sorted(rows, key=lambda item: int(item["order"]))
    ]
    drift: List[Dict[str, Any]] = []
    for seed in SEEDS:
        for label in LABELS:
            items = [row for row in sequence
                     if row["seed"] == seed and row["label"] == label]
            if len(items) < 2:
                continue
            drift.append({
                "seed": seed,
                "label": label,
                "first_order": items[0]["order"],
                "last_order": items[-1]["order"],
                "first_response_mean": items[0]["response_mean"],
                "last_response_mean": items[-1]["response_mean"],
                "delta": items[-1]["response_mean"] - items[0]["response_mean"],
            })
    return {"columns": list(columns), "per_group": per_group, "cross_label": cross,
            "sequence": sequence, "drift": drift}


def _bands(summary: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """与 `experiments_aging_noise_rejudge.load_bands` 同口径。"""
    bands: Dict[str, Dict[str, Any]] = {}
    for group in summary["per_group"]:
        for column, spread in group["spread"].items():
            if column == "seed":
                continue
            entry = bands.setdefault(column, {"abs": 0.0, "rel": 0.0, "groups": 0,
                                              "at": None, "zero_groups": 0})
            entry["groups"] += 1
            if spread["range"] == 0.0:
                entry["zero_groups"] += 1
            if spread["range"] > entry["abs"]:
                entry["abs"] = float(spread["range"])
                entry["rel"] = float(spread["rel_range"] or 0.0)
                entry["at"] = f"seed{group['seed']}/{group['label']}"
    return bands


def _scan() -> List[Path]:
    hits: List[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in SKIP_SUFFIXES or path.name.startswith(".v3_tmp"):
            continue
        if any(part.startswith(".v3_tmp") for part in path.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if any(name in text for name in VOIDED):
            hits.append(path)
    return sorted(hits)


def _classify(relative: str) -> Optional[Dict[str, str]]:
    for pattern, producer, source, recompute, marker in SPECS:
        if fnmatch(relative, pattern):
            return {"pattern": pattern, "producer": producer, "source": source,
                    "recompute": recompute, "marker": marker}
    return None


def _marker_ok(entry: Dict[str, str]) -> bool:
    if not entry["marker"] or entry["producer"] == "—":
        return True
    producer = ROOT / entry["producer"]
    if not producer.exists():
        return False
    return entry["marker"] in producer.read_text(encoding="utf-8", errors="ignore")


def _cited_numbers() -> List[Dict[str, Any]]:
    """列出新发现的、已归档且被引用的口径 R 数字（判据第 4 条）。"""
    prose = {name: (ROOT / name).read_text(encoding="utf-8") for name in PROSE}

    def cited(markers: Sequence[str]) -> List[str]:
        hits = []
        for name, text in prose.items():
            if any(marker in text for marker in markers):
                hits.append(name)
        return hits

    replay = json.loads((RESULTS / "aging-replay" / "summary.json").read_text(encoding="utf-8"))
    with (RESULTS / "aging-replay" / "raw_runs.csv").open(encoding="utf-8", newline="") as fh:
        replay_rows = list(csv.DictReader(fh))
    fifo_bad = [row for row in replay_rows
                if row["label"] == "fifo" and float(row["overtake_pairs"]) != 0]
    fifo_variants = sorted({row["variant"] for row in fifo_bad})
    fifo_total = sum(1 for row in replay_rows if row["label"] == "fifo")
    identity_values = sorted({int(item["values_compared"]) for item in replay["identity"]})

    items: List[Dict[str, Any]] = [
        {
            "item": "E3c H3c-8 ①「`fifo` 的 `overtake_pairs != 0`」违反数",
            "archive": "docs-4v4/results-v2/aging-replay/summary.{json,md}",
            "value": replay["fidelity_checks"]["fifo_overtake_violations"],
            "detail": f"{len(fifo_bad)} / {fifo_total} 个 fifo 运行违反，"
                      f"全部落在变体 {', '.join(fifo_variants)}",
            "cited_in": cited(("overtake_pairs == 0", "H3c-8")),
            "disposition": "作废；该数由已作废的口径 R 列产生，H3c-8 ① 的判定须重新审视",
        },
        {
            "item": "E3c H3c-1 / H3c-2 恒等性的比较值分母（含三列）",
            "archive": "docs-4v4/results-v2/aging-replay/identity.md",
            "value": identity_values,
            "detail": "比较列 `NUMERIC_COLUMNS` 共 23 列，含三个已作废列",
            "cited_in": cited(("H3c-1",)),
            "disposition": "作废；三列不再计入分母，重算须另行预注册",
        },
        {
            "item": "E3b-2「24 个数值列只有 6 列完全相同」",
            "archive": "docs-4v4/results-v2/aging-repeat/summary.{json,md}",
            "value": "6 / 24",
            "detail": "剔除三列后为 6 / 21（见本诊断第二节）",
            "cited_in": cited(("24 个数值列",)),
            "disposition": "以剔除后为准，原文数值保留",
        },
        {
            "item": "E3b-2 噪声带 `overtake_pairs` N(m)",
            "archive": "docs-4v4/results-v2/aging-repeat/summary.json",
            "value": 637.0,
            "detail": "由 seed1/ratio_inf 的 run-to-run 极差派生",
            "cited_in": cited(("637.0",)),
            "disposition": "作废；不得再用于任何可分辨性判定",
        },
        {
            "item": "E3b-2 极差表中的三列行（586 / 418 / 637 / 505 等）",
            "archive": "docs-4v4/results-v2/aging-repeat/summary.md",
            "value": "见归档",
            "detail": "归档保留，仅供对照",
            "cited_in": [],
            "disposition": "作废；归档不改",
        },
        {
            "item": "E3b-2 attempt 1（label-major）归档中的三列",
            "archive": "docs-4v4/results-v2/aging-repeat/attempt1_label_major/",
            "value": "见归档",
            "detail": "失败尝试的审计留痕",
            "cited_in": [],
            "disposition": "作废；归档保留",
        },
        {
            "item": "E3 / E3b-2 运行日志中打印的 `overtake_pairs=`",
            "archive": "docs-4v4/results-v2/aging_*.log",
            "value": "见日志",
            "detail": "日志文本，不是聚合",
            "cited_in": [],
            "disposition": "作废；日志保留",
        },
    ]
    return items


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = _load_raw(REPEAT / "raw_runs.csv")
    columns_full = _numeric_columns(rows)
    dropped = [name for name in columns_full if name in VOIDED]
    kept = [name for name in columns_full if name not in VOIDED]

    archived = json.loads((REPEAT / "summary.json").read_text(encoding="utf-8"))
    archived_summary = archived["repeat_summary"]
    full = _summarize(rows, columns_full)
    after = _summarize(rows, kept)

    self_check_columns = archived_summary["columns"] == columns_full
    self_check_identical = json.dumps(full, ensure_ascii=False, sort_keys=True) == json.dumps(
        archived_summary, ensure_ascii=False, sort_keys=True)
    self_check = self_check_columns and self_check_identical

    bands_before = _bands(full)
    bands_after = _bands(after)
    changed_bands = [name for name in bands_after
                     if bands_after[name]["abs"] != bands_before[name]["abs"]]

    inventory: List[Dict[str, Any]] = []
    unclassified: List[str] = []
    marker_failures: List[str] = []
    for path in _scan():
        relative = path.relative_to(ROOT).as_posix()
        entry = _classify(relative)
        if entry is None:
            unclassified.append(relative)
            continue
        ok = _marker_ok(entry)
        if not ok:
            marker_failures.append(relative)
        inventory.append({
            "path": relative,
            "producer": entry["producer"],
            "source": entry["source"],
            "recompute": entry["recompute"],
            "marker_ok": ok,
        })

    groups = []
    for before, now in zip(full["per_group"], after["per_group"]):
        groups.append({
            "seed": before["seed"],
            "label": before["label"],
            "repeats": before["repeats"],
            "columns_before": before["columns"],
            "columns_after": now["columns"],
            "identical_before": before["identical_columns"],
            "identical_after": now["identical_columns"],
            "voided_identical": sum(
                1 for name in VOIDED if name in before["spread"]
                and before["spread"][name]["identical"]),
            "voided_ranges": {name: before["spread"][name]["range"]
                              for name in VOIDED if name in before["spread"]},
        })

    cross = []
    for before, now in zip(full["cross_label"], after["cross_label"]):
        cross.append({
            "seed": before["seed"],
            "rep": before["rep"],
            "columns_before": before["columns"],
            "columns_after": now["columns"],
            "differing_before": before["differing_columns"],
            "differing_after": now["differing_columns"],
        })

    key_spread = []
    for item in after["per_group"]:
        for column in KEY_METRICS:
            spread = item["spread"][column]
            key_spread.append({
                "seed": item["seed"],
                "label": item["label"],
                "metric": column,
                "min": spread["min"],
                "max": spread["max"],
                "range": spread["range"],
                "rel_range": spread["rel_range"],
            })

    still_not_identical = [
        item for item in after["per_group"] if item["identical_columns"] < len(kept)]
    all_identical = len(still_not_identical) == 0
    cited = _cited_numbers()

    payload = {
        "voided_metrics": list(VOIDED),
        "self_check": {
            "columns_match_archive": self_check_columns,
            "recompute_matches_archive": self_check_identical,
            "passed": self_check,
        },
        "repeat_summary": {
            "columns_before": columns_full,
            "columns_after": kept,
            "dropped": dropped,
            "per_group": groups,
            "cross_label": cross,
            "key_spread_after": key_spread,
            "bands_before": bands_before,
            "bands_after": bands_after,
            "bands_changed_after_removal": changed_bands,
            "all_columns_identical_after": all_identical,
        },
        "inventory": inventory,
        "unclassified": unclassified,
        "marker_failures": marker_failures,
        "cited_numbers": cited,
    }
    (OUT_DIR / "overtake_contamination_sweep.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# 补充诊断 I：越位列污染的全归档清点与 E3b-2 自身聚合的重算")
    lines.append("")
    lines.append("**事后修正、只读**；口径与判据见 `PREREG_v2.md` 的「补充诊断 I」"
                 "（在看到任何重算结果之前写定）。")
    lines.append("脚本 `benchmark/diagnostics_overtake_sweep.py`；不修改任何归档，不发起任何运行。")
    lines.append("")
    lines.append("## 零、自检")
    lines.append("")
    lines.append(f"- 用全部 {len(columns_full)} 列重算，`repeat_summary.columns` 与归档一致："
                 f"**{'是' if self_check_columns else '否'}**。")
    lines.append(f"- 用全部 {len(columns_full)} 列重算，`repeat_summary` 与归档逐位一致："
                 f"**{'是' if self_check_identical else '否'}**。")
    if not self_check:
        lines.append("")
        lines.append("**自检未通过：本诊断自身作废，需先排查脚本。**")
        lines.append("")
        (OUT_DIR / "overtake_contamination_sweep.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8")
        print("[sweep] SELF-CHECK FAILED")
        return 2
    lines.append("")
    lines.append("## 一、清点（按产生脚本的代码判定来源）")
    lines.append("")
    lines.append("| 文件 | 产生脚本 | 来源判定 | 口径 T 可重算 |")
    lines.append("| --- | --- | --- | --- |")
    for item in inventory:
        lines.append(f"| `{item['path']}` | `{item['producer']}` | {item['source']} | "
                     f"{item['recompute']} |")
    lines.append("")
    lines.append(f"- 命中文件 {len(inventory)} 个；来源判定的 marker 校验失败 "
                 f"{len(marker_failures)} 个；未归类 {len(unclassified)} 个。")
    if marker_failures:
        for name in marker_failures:
            lines.append(f"  - marker 校验失败：`{name}`")
    if unclassified:
        for name in unclassified:
            lines.append(f"  - **未归类**：`{name}`（不得按列名猜测，须补判定）")
    lines.append("")
    lines.append("## 二、E3b-2 自身聚合的重算（`aging-repeat/summary.json`）")
    lines.append("")
    lines.append(f"数值列 {len(columns_full)} → **{len(kept)}**（剔除 {', '.join(dropped)}）。")
    lines.append("")
    lines.append("### 同条件重复的一致性")
    lines.append("")
    lines.append("| 种子 | 条件 | 重复数 | 列数 前→后 | 完全相同的列 前→后 | 三列中完全相同的 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in groups:
        lines.append(f"| {item['seed']} | {item['label']} | {item['repeats']} | "
                     f"{item['columns_before']} → {item['columns_after']} | "
                     f"{item['identical_before']} → **{item['identical_after']}** | "
                     f"{item['voided_identical']} |")
    lines.append("")
    lines.append("### `shortest` 与 `ratio_inf` 逐次对比")
    lines.append("")
    lines.append("| 种子 | 重复序号 | 列数 前→后 | 不同的列 前→后 |")
    lines.append("| --- | --- | --- | --- |")
    for item in cross:
        lines.append(f"| {item['seed']} | {item['rep']} | "
                     f"{item['columns_before']} → {item['columns_after']} | "
                     f"{item['differing_before']} → **{item['differing_after']}** |")
    lines.append("")
    lines.append("### 作废的三列的 run-to-run 极差（剔除前，仅供对照）")
    lines.append("")
    lines.append("| 种子 | 条件 | 指标 | 极差 |")
    lines.append("| --- | --- | --- | --- |")
    for item in groups:
        for name, value in item["voided_ranges"].items():
            lines.append(f"| {item['seed']} | {item['label']} | `{name}` | {value:.3f} |")
    lines.append("")
    lines.append("### 剔除后的关键指标极差（判据要求：仍须 ≥ 1 列不完全相同）")
    lines.append("")
    lines.append("| 种子 | 条件 | 指标 | min | max | 极差 | 相对极差 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for item in key_spread:
        rel = "—" if item["rel_range"] is None else f"{item['rel_range']:.4f}"
        lines.append(f"| {item['seed']} | {item['label']} | `{item['metric']}` | "
                     f"{item['min']:.3f} | {item['max']:.3f} | {item['range']:.3f} | {rel} |")
    lines.append("")
    lines.append("## 三、噪声带 `N(m)`")
    lines.append("")
    for name in VOIDED:
        entry = bands_before.get(name)
        if entry is None:
            lines.append(f"- `{name}`：本就不在数值列内。")
        else:
            lines.append(f"- `{name}`：`N(m) = {entry['abs']:.3f}`（{entry['at']}）→ **作废**，"
                         f"不得再用于任何可分辨性判定。")
    lines.append(f"- 剔除三列后其余 {len(bands_after)} 个指标的 `N(m)` 发生变化的有 "
                 f"**{len(changed_bands)}** 个。")
    lines.append("")
    lines.append("## 四、判据结论")
    lines.append("")
    lines.append(f"- 「完全相同的列」计数：{groups[0]['identical_before']} / "
                 f"{groups[0]['columns_before']} → **{groups[0]['identical_after']} / "
                 f"{groups[0]['columns_after']}**（四个分组一致）。")
    lines.append(f"- 剔除后仍有数值列在 3 次重复之间不完全相同："
                 f"**{'是' if not all_identical else '否'}**"
                 f"（判据：仍不完全相同 → E3b-2 的定性结论不变；全部相同 → 须重新审视并新增附录 C 一行）。")
    lines.append(f"- 报告与 AUDIT 引用的「{groups[0]['columns_before']} 个数值列只有 "
                 f"{groups[0]['identical_before']} 列完全相同」必须改为剔除后口径"
                 f"（{groups[0]['columns_after']} 列中 {groups[0]['identical_after']} 列），"
                 f"原文数值保留。")
    lines.append("")
    lines.append("## 五、新发现的已归档且被引用的口径 R 数字（判据第 4 条）")
    lines.append("")
    lines.append("| 项 | 归档位置 | 归档值 | 说明 | 被引用于 | 处置 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for item in cited:
        value = item["value"]
        if isinstance(value, list):
            value = " / ".join(str(entry) for entry in value)
        where = "、".join(f"`{name}`" for name in item["cited_in"]) or "仅归档"
        lines.append(f"| {item['item']} | `{item['archive']}` | {value} | {item['detail']} | "
                     f"{where} | {item['disposition']} |")
    lines.append("")
    lines.append("- 本诊断只列出并作废这些数字，**不在本节重算 E3c 的任何聚合**"
                 "（预注册的重算范围只有 E3b-2 自身聚合）。")
    lines.append("- E3c 的 job 目录已删除，归档内没有 `events.jsonl`，因此**不能**在归档上外推口径 T；"
                 "E3c 是确定性模型实验，可用同一份代码重新生成事件流，该重算必须另行预注册。")
    lines.append("")

    (OUT_DIR / "overtake_contamination_sweep.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")

    print(f"[sweep] self-check passed: {self_check}")
    print(f"[sweep] columns {len(columns_full)} -> {len(kept)} (dropped {dropped})")
    for item in groups:
        print(f"[sweep] seed{item['seed']} {item['label']}: identical "
              f"{item['identical_before']}/{item['columns_before']} -> "
              f"{item['identical_after']}/{item['columns_after']}")
    print(f"[sweep] inventory {len(inventory)} files, unclassified {len(unclassified)}, "
          f"marker failures {len(marker_failures)}")
    for name in unclassified:
        print(f"[sweep] UNCLASSIFIED {name}")
    for name in marker_failures:
        print(f"[sweep] MARKER-FAIL {name}")
    print(f"[sweep] wrote {OUT_DIR / 'overtake_contamination_sweep.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
