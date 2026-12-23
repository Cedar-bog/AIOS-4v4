"""补充诊断 J：用口径 T 复核 E3c 保真自检 H3c-8 ①（确定性重放；不改归档）。

**口径与判据见 `PREREG_v2.md` 的「补充诊断 J」（在看到任何重放结果之前写定）。**

E3c 的 `fifo` 越位自检用的是 `experiments_aging._overtaking` 的口径 R 列，而该列已由补充诊断 F
判定作废。E3c 是确定性模型实验（无墙钟、无网络、无随机源），因此可以用同一份代码重新生成事件流
并按口径 T（`enqueue` 的 `ts` 作参考顺序、`exec_start` 的 `ts` 作派发时刻）重算。

本脚本：
- 重放全部 73 个 `fifo` 运行（H3c-8 ① 的完整总体），不抽样；
- 同时给出 T-strict 与 T-tie 两种口径，不事后挑选；
- 记录 `(事件名, bench_request_id)` 序列签名，并与同一 (场景, 种子, 条件, seed_set) 的 R0 运行比较；
- 自检：重放得到的口径 R 三列与 `NUMERIC_COLUMNS` 全部 23 列必须与归档 `raw_runs.csv` 逐位一致；
- 不修改 `aging-replay/` 的任何既有文件，不重跑墙钟实验，不调用任何真实 API。

产物写到 `docs-4v4/results-v2/aging-replay/overtake_fidelity_check.{json,md}`。
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .experiments_aging import CONDITIONS, _extract_row
from .experiments_aging_replay import (
    NUMERIC_COLUMNS,
    OUT_ROOT,
    _run_replay,
    _scenario_cache,
    _variant_parameters,
)

ROOT = Path(__file__).resolve().parents[1]
TMP_ROOT = ROOT / ".v3_tmp_e3c_overtake_fidelity"
VOIDED = ("overtake_pairs", "overtaken_requests", "max_overtaken")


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


def _load_archive() -> List[Dict[str, Any]]:
    with (OUT_ROOT / "raw_runs.csv").open(encoding="utf-8", newline="") as fh:
        return [{key: _coerce(value) for key, value in row.items()}
                for row in csv.DictReader(fh)]


def _read_events(job_dir: Path) -> Tuple[List[Tuple[str, str]], Dict[str, float], Dict[str, float],
                                         Dict[str, int]]:
    signature: List[Tuple[str, str]] = []
    enqueue: Dict[str, float] = {}
    exec_start: Dict[str, float] = {}
    order: Dict[str, int] = {}
    with (job_dir / "events.jsonl").open(encoding="utf-8") as fh:
        for index, line in enumerate(fh):
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            name = record["event"]
            request_id = record["bench_request_id"]
            signature.append((name, request_id))
            order.setdefault(request_id, index)
            if name == "enqueue":
                enqueue.setdefault(request_id, float(record["ts"]))
            elif name == "exec_start":
                exec_start.setdefault(request_id, float(record["ts"]))
    return signature, enqueue, exec_start, order


def _read_arrivals(job_dir: Path) -> Dict[str, float]:
    arrivals: Dict[str, float] = {}
    with (job_dir / "scenario.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if row.get("arrival_offset_ms") is not None:
                arrivals[row["request_id"]] = float(row["arrival_offset_ms"])
    return arrivals


def _count(records: Sequence[Tuple[str, float, float]], strict_reference: bool) -> Dict[str, int]:
    """`records` 已按参考顺序排好；`strict_reference` 为真时要求参考键严格递增。"""
    pairs = 0
    overtaken = 0
    max_overtaken = 0
    for position, (_, ref_i, start_i) in enumerate(records):
        count = 0
        for _, ref_j, start_j in records[position + 1:]:
            if strict_reference and not ref_j > ref_i:
                continue
            if start_j < start_i:
                count += 1
        if count:
            pairs += count
            overtaken += 1
            max_overtaken = max(max_overtaken, count)
    return {"overtake_pairs": pairs, "overtaken_requests": overtaken, "max_overtaken": max_overtaken}


def main() -> int:
    archive = _load_archive()
    population = [row for row in archive if row["label"] == "fifo"]
    if not population:
        raise SystemExit("[e3c-fidelity] 归档里没有 fifo 运行")

    variants = _variant_parameters()
    conditions = {label: (policy, params) for label, policy, params in CONDITIONS}
    cache: Dict[Tuple[str, int], Any] = {}

    runs: List[Dict[str, Any]] = []
    signatures: Dict[Tuple[str, str, int, str, str], List[Tuple[str, str]]] = {}
    mismatches: List[Dict[str, Any]] = []
    column_mismatches: List[Dict[str, Any]] = []

    for archived in population:
        variant = archived["variant"]
        scenario = archived["scenario"]
        seed = int(archived["seed"])
        label = archived["label"]
        seed_set = archived["seed_set"]
        policy, selection_params = conditions[label]

        key = (scenario, seed)
        if key not in cache:
            cache[key] = _scenario_cache(scenario, seed)
        rows, config, calibration = cache[key]

        job_dir = TMP_ROOT / variant / scenario / f"{label}_seed{seed}_{seed_set}"
        result = _run_replay(job_dir, rows, config, policy, selection_params, calibration,
                             variants[variant])
        row = _extract_row(f"{variant}/{scenario}/{label}/seed{seed}", scenario, seed, label,
                           policy, selection_params, result)
        signature, enqueue, exec_start, order = _read_events(job_dir)
        arrivals = _read_arrivals(job_dir)

        if set(enqueue) != set(exec_start):
            raise SystemExit(f"[e3c-fidelity] {variant}/{scenario}/seed{seed} 事件流缺少 enqueue/exec_start")

        strict = sorted(
            ((rid, enqueue[rid], exec_start[rid]) for rid in enqueue),
            key=lambda item: (item[1], order[item[0]]),
        )
        tie = sorted(
            ((rid, enqueue[rid], exec_start[rid]) for rid in enqueue),
            key=lambda item: (item[1], arrivals.get(item[0], 0.0), order[item[0]]),
        )
        t_strict = _count(strict, True)
        t_tie = _count(tie, False)

        replayed_r = {name: row[name] for name in VOIDED}
        for name in NUMERIC_COLUMNS:
            if row[name] != archived[name]:
                column_mismatches.append({"variant": variant, "scenario": scenario, "seed": seed,
                                          "seed_set": seed_set, "column": name,
                                          "archived": archived[name], "replayed": row[name]})
        for name in VOIDED:
            if replayed_r[name] != archived[name]:
                mismatches.append({"variant": variant, "scenario": scenario, "seed": seed,
                                   "seed_set": seed_set, "column": name,
                                   "archived": archived[name], "replayed": replayed_r[name]})

        signatures[(variant, scenario, seed, label, seed_set)] = signature
        runs.append({
            "variant": variant,
            "scenario": scenario,
            "seed": seed,
            "label": label,
            "seed_set": seed_set,
            "events": len(signature),
            "requests": len(enqueue),
            "archived_r": {name: archived[name] for name in VOIDED},
            "replayed_r": {name: replayed_r[name] for name in VOIDED},
            "t_strict": t_strict,
            "t_tie": t_tie,
        })
        shutil.rmtree(job_dir, ignore_errors=True)

    for item in runs:
        reference = signatures.get(("R0", item["scenario"], item["seed"], item["label"],
                                    item["seed_set"]))
        item["r0_reference_available"] = reference is not None
        item["signature_identical_to_r0"] = (
            reference == signatures[(item["variant"], item["scenario"], item["seed"],
                                     item["label"], item["seed_set"])]
            if reference is not None else None
        )

    shutil.rmtree(TMP_ROOT, ignore_errors=True)

    self_check = not mismatches and not column_mismatches
    t_strict_nonzero = [item for item in runs if item["t_strict"]["overtake_pairs"] > 0]
    t_tie_nonzero = [item for item in runs if item["t_tie"]["overtake_pairs"] > 0]
    r_nonzero = [item for item in runs if item["archived_r"]["overtake_pairs"] > 0]
    signature_diff = [item for item in runs
                      if item["signature_identical_to_r0"] is False]

    if not self_check:
        hypothesis = "自检未通过"
    elif not t_strict_nonzero and not t_tie_nonzero:
        hypothesis = "H-J1"
    elif not signature_diff:
        hypothesis = "H-J2"
    else:
        hypothesis = "H-J3"

    payload = {
        "voided_metrics": list(VOIDED),
        "population": len(runs),
        "self_check": {"r_columns_match_archive": self_check,
                       "mismatches": mismatches,
                       "column_mismatches": column_mismatches},
        "runs": runs,
        "summary": {
            "r_nonzero_runs": len(r_nonzero),
            "t_strict_nonzero_runs": len(t_strict_nonzero),
            "t_tie_nonzero_runs": len(t_tie_nonzero),
            "signature_differs_from_r0_runs": len(signature_diff),
            "r_nonzero_variants": sorted({item["variant"] for item in r_nonzero}),
            "hypothesis": hypothesis,
        },
    }
    (OUT_ROOT / "overtake_fidelity_check.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    lines: List[str] = []
    lines.append("# 补充诊断 J：E3c 保真自检 H3c-8 ① 的口径 T 复核")
    lines.append("")
    lines.append("**预注册、确定性重放**；口径与判据见 `PREREG_v2.md` 的「补充诊断 J」"
                 "（在看到任何重放结果之前写定）。")
    lines.append("脚本 `benchmark/diagnostics_e3c_overtake_fidelity.py`；"
                 "不修改 `aging-replay/` 的任何既有文件，不重跑墙钟实验，不调用任何真实 API。")
    lines.append("")
    lines.append("## 零、自检")
    lines.append("")
    lines.append(f"- 重放 {len(runs)} 个 `fifo` 运行，口径 R 三列与归档逐位一致："
                 f"**{'是' if not mismatches else '否'}**。")
    lines.append(f"- 重放 {len(runs)} 个 `fifo` 运行，`NUMERIC_COLUMNS` 全部 "
                 f"{len(NUMERIC_COLUMNS)} 列与归档逐位一致："
                 f"**{'是' if not column_mismatches else '否'}**。")
    if not self_check:
        for item in (mismatches + column_mismatches)[:10]:
            lines.append(f"  - `{item['variant']}/{item['scenario']}/seed{item['seed']}"
                         f"/{item['seed_set']}` `{item['column']}`：归档 {item['archived']}，"
                         f"重放 {item['replayed']}")
        lines.append("")
        lines.append("**自检未通过：本诊断自身作废，需先排查脚本。**")
        lines.append("")
        (OUT_ROOT / "overtake_fidelity_check.md").write_text("\n".join(lines) + "\n",
                                                            encoding="utf-8")
        print("[e3c-fidelity] SELF-CHECK FAILED")
        return 2
    lines.append("")
    lines.append("## 一、按变体汇总")
    lines.append("")
    lines.append("| 变体 | fifo 运行数 | 口径 R 越位 > 0 | T-strict 越位 > 0 | T-tie 越位 > 0 | "
                 "事件序列与 R0 不同 |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    by_variant: Dict[str, List[Dict[str, Any]]] = {}
    for item in runs:
        by_variant.setdefault(item["variant"], []).append(item)
    for variant in sorted(by_variant):
        items = by_variant[variant]
        lines.append(
            f"| {variant} | {len(items)} | "
            f"{sum(1 for item in items if item['archived_r']['overtake_pairs'] > 0)} | "
            f"{sum(1 for item in items if item['t_strict']['overtake_pairs'] > 0)} | "
            f"{sum(1 for item in items if item['t_tie']['overtake_pairs'] > 0)} | "
            f"{sum(1 for item in items if item['signature_identical_to_r0'] is False)} |"
        )
    lines.append("")
    lines.append("## 二、口径 R 判为违反的运行（逐条）")
    lines.append("")
    lines.append("| 变体 | 场景 | 种子 | seed_set | 口径 R `overtake_pairs` | T-strict | T-tie | "
                 "事件序列与 R0 相同 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for item in r_nonzero:
        same = item["signature_identical_to_r0"]
        same_text = "—" if same is None else ("是" if same else "**否**")
        lines.append(f"| {item['variant']} | {item['scenario']} | {item['seed']} | "
                     f"{item['seed_set']} | {item['archived_r']['overtake_pairs']} | "
                     f"{item['t_strict']['overtake_pairs']} | {item['t_tie']['overtake_pairs']} | "
                     f"{same_text} |")
    lines.append("")
    lines.append("## 三、口径 T 判为违反的运行（若有）")
    lines.append("")
    t_any = {id(item): item for item in t_strict_nonzero + t_tie_nonzero}
    if not t_any:
        lines.append("- 无：T-strict 与 T-tie 在全部运行上都是 0。")
    else:
        lines.append("| 变体 | 场景 | 种子 | seed_set | T-strict | T-tie | 事件序列与 R0 相同 |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- |")
        for item in t_any.values():
            same = item["signature_identical_to_r0"]
            same_text = "—" if same is None else ("是" if same else "**否**")
            lines.append(f"| {item['variant']} | {item['scenario']} | {item['seed']} | "
                         f"{item['seed_set']} | {item['t_strict']['overtake_pairs']} | "
                         f"{item['t_tie']['overtake_pairs']} | {same_text} |")
    lines.append("")
    lines.append("## 四、判据结论")
    lines.append("")
    lines.append(f"- 口径 R 判为违反：{len(r_nonzero)} / {len(runs)}；"
                 f"T-strict：{len(t_strict_nonzero)} / {len(runs)}；"
                 f"T-tie：{len(t_tie_nonzero)} / {len(runs)}。")
    lines.append(f"- 事件序列与 R0 不同的运行：{len(signature_diff)} / {len(runs)}。")
    lines.append(f"- 成立的假设：**{hypothesis}**。")
    if hypothesis == "H-J1":
        lines.append("- H3c-8 ① 的违反全部是口径 R 的伪影；该检查作废，"
                     "R3 / R3b / R3c-post 的作废理由必须改写，并按补充诊断 K 做敏感性复核。")
    elif hypothesis == "H-J2":
        lines.append("- H3c-8 ① 在事件 ts 量化下不可判定；三个变体的处置必须改写，"
                     "并按补充诊断 K 做敏感性复核。")
    elif hypothesis == "H-J3":
        lines.append("- 存在真实保真缺陷，作废维持；报告引用的违反数必须改用口径 T 的数值。")
    lines.append("- 口径 R 的三列在 E3c 归档中一律作废；`aging-replay/` 的既有文件未修改。")
    lines.append("")

    (OUT_ROOT / "overtake_fidelity_check.md").write_text("\n".join(lines) + "\n",
                                                        encoding="utf-8")

    print(f"[e3c-fidelity] population {len(runs)} fifo runs, self-check {self_check}")
    print(f"[e3c-fidelity] R nonzero {len(r_nonzero)}, T-strict nonzero {len(t_strict_nonzero)}, "
          f"T-tie nonzero {len(t_tie_nonzero)}, signature differs {len(signature_diff)}")
    print(f"[e3c-fidelity] hypothesis {hypothesis}")
    print(f"[e3c-fidelity] wrote {OUT_ROOT / 'overtake_fidelity_check.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
