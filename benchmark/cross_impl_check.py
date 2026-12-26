"""E13 口径对齐复算的核对（离线、只读已有输出，不发起任何网络调用、不重放）。

E11/E12 与 E5/E6/E7 用了两套重放口径（容量：源容量 vs C=1；标定：同 root 留一实现 vs
`real_replay.calibration_for`）。本模块只读四组重跑的输出与 E5/E6/E7 的 `replay_runs.csv`，
回答 `docs-4v4/results-v2/PREREG_v2.md` 的 E13 节写下的四个假设：

  H13.1  E5 口径下，E11 的 identity 格 / E12 的 γ=1 格与参考格，与 E5/E6/E7 逐位相同；
  H13.2  口径换成 E5 口径后，H11.1/H11.2/H11.3/H11.5 与 H12.1/H12.3 的判定不变；
  H13.3  加入第 19 个实现不改变上述判定；
  H13.4  口径与实现集合对 E12 各 γ 严格胜出计数的影响（探索性，只报告）。

输出（默认 `docs-4v4/results-v2/cross-impl/`）：
  cross_impl_cells.csv    H13.1 的逐单元比对
  cross_impl_groups.csv   各组的判定与 γ 计数
  cross_impl_summary.json 全部结果
  cross_impl_report.md    可读摘要
"""

import argparse
import csv
import json
from pathlib import Path
from statistics import fmean
from typing import Any, Dict, List, Optional, Sequence, Tuple

RESULTS = Path("docs-4v4/results-v2")
DEFAULT_OUT = RESULTS / "cross-impl"
REPLAY_DIRS = {
    "real": RESULTS / "real-replay",
    "real-v3": RESULTS / "real-replay-v3",
    "real-v7": RESULTS / "real-replay-v7",
}
# (基线估计器, E11 策略标签) -> E5/E6/E7 重放里的策略标签
CELL_TO_REPLAY = {
    ("sliding", "shortest"): "shortest_sliding",
    ("sliding", "hrrn"): "hrrn_sliding",
    ("sliding", "aging_1"): "aging_1",
    ("calibrated", "shortest"): "shortest_calibrated",
    ("calibrated", "hrrn"): "hrrn_calibrated",
    ("calibrated", "ratio_1"): "ratio_1",
    ("calibrated", "ratio_4"): "ratio_4",
    ("oracle", "shortest"): "oracle_shortest",
}
COMPARE_FIELDS = ["response_mean", "response_p95", "response_p99", "queue_mean"]
E11_VERDICTS = ["H11.1", "H11.2", "H11.3", "H11.5"]
E12_VERDICTS = ["H12.1", "H12.3"]


def _read_csv(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _load_replays() -> Dict[Tuple[str, str, str], Dict[str, str]]:
    """(root, 实现, 策略标签) -> 重放行。"""
    index: Dict[Tuple[str, str, str], Dict[str, str]] = {}
    for root, directory in REPLAY_DIRS.items():
        path = directory / "replay_runs.csv"
        if not path.exists():
            continue
        for row in _read_csv(path):
            index[(root, row["realization"], row["policy"])] = row
    return index


def _e11_cells(directory: Path) -> List[Dict[str, Any]]:
    cells: List[Dict[str, Any]] = []
    for row in _read_csv(directory / "scale_runs.csv"):
        if row["transform"] != "identity":
            continue
        label = CELL_TO_REPLAY.get((row["base_predictor"], row["policy"]))
        if label is None:
            continue
        cells.append({
            "source": "E11 identity",
            "realization": row["realization"],
            "root": row["root"],
            "base_predictor": row["base_predictor"],
            "policy": row["policy"],
            "replay_policy": label,
            "capacity": row["capacity"],
            **{field: row[field] for field in COMPARE_FIELDS},
            "overtake_pairs": row["overtake_pairs"],
        })
    return cells


def _e12_cells(directory: Path) -> List[Dict[str, Any]]:
    cells: List[Dict[str, Any]] = []
    for row in _read_csv(directory / "gamma_runs.csv"):
        if float(row["gamma"]) != 1.0:
            continue
        label = CELL_TO_REPLAY.get((row["base_predictor"], "hrrn"))
        if label is None:
            continue
        cells.append({
            "source": "E12 gamma=1.0",
            "realization": row["realization"],
            "root": row["root"],
            "base_predictor": row["base_predictor"],
            "policy": "hrrn",
            "replay_policy": label,
            "capacity": row["capacity"],
            **{field: row[field] for field in COMPARE_FIELDS},
            "overtake_pairs": "",
        })
    for row in _read_csv(directory / "gamma_reference.csv"):
        if row["policy"] == "fifo":
            label = "fifo"
        else:
            label = CELL_TO_REPLAY.get((row["base_predictor"], "shortest"))
        if label is None:
            continue
        cells.append({
            "source": f"E12 reference {row['policy']}",
            "realization": row["realization"],
            "root": row["root"],
            "base_predictor": row["base_predictor"],
            "policy": row["policy"],
            "replay_policy": label,
            "capacity": row["capacity"],
            **{field: row[field] for field in COMPARE_FIELDS},
            "overtake_pairs": "",
        })
    return cells


def compare_with_replay(e11_dir: Path, e12_dir: Path) -> Dict[str, Any]:
    replays = _load_replays()
    rows: List[Dict[str, Any]] = []
    for cell in _e11_cells(e11_dir) + _e12_cells(e12_dir):
        relative = cell["realization"].split("/", 1)[1]
        replay = replays.get((cell["root"], relative, cell["replay_policy"]))
        record = {key: cell[key] for key in (
            "source", "realization", "base_predictor", "policy", "replay_policy", "capacity",
        )}
        if replay is None:
            rows.append({**record, "status": "重放侧缺失"})
            continue
        deltas = {
            field: round(float(cell[field]) - float(replay[field]), 6)
            for field in COMPARE_FIELDS
        }
        same_overtake = (
            cell["overtake_pairs"] == "" or cell["overtake_pairs"] == replay["overtake_pairs"]
        )
        identical = all(value == 0.0 for value in deltas.values()) and same_overtake
        rows.append({
            **record,
            "replay_capacity": replay["capacity"],
            **{f"{field}_e11e12": cell[field] for field in COMPARE_FIELDS},
            **{f"{field}_replay": replay[field] for field in COMPARE_FIELDS},
            **{f"delta_{field}": deltas[field] for field in COMPARE_FIELDS},
            "overtake_pairs_e11e12": cell["overtake_pairs"],
            "overtake_pairs_replay": replay["overtake_pairs"],
            "status": "一致" if identical else "不一致",
        })
    compared = [row for row in rows if row["status"] != "重放侧缺失"]
    mismatched = [row for row in compared if row["status"] == "不一致"]
    return {
        "rows": rows,
        "n_cells": len(rows),
        "n_compared": len(compared),
        "n_missing": len(rows) - len(compared),
        "n_mismatch": len(mismatched),
        "max_abs_delta_response_mean": max(
            (abs(row["delta_response_mean"]) for row in compared), default=0.0
        ),
        "mismatched": mismatched,
    }


def _join_runs(
    left: List[Dict[str, str]], right: List[Dict[str, str]], keys: Sequence[str]
) -> Tuple[List[Tuple[Dict[str, str], Dict[str, str]]], int, int]:
    index = {tuple(row[key] for key in keys): row for row in right}
    joined: List[Tuple[Dict[str, str], Dict[str, str]]] = []
    for row in left:
        other = index.get(tuple(row[key] for key in keys))
        if other is not None:
            joined.append((row, other))
    return joined, len(left) - len(joined), len(right) - len(joined)


def compare_dirs(kind: str, left_dir: Path, right_dir: Path) -> Dict[str, Any]:
    """同一实现集合下两组输出的逐格差（用于口径效应与实现集合效应）。"""
    if kind == "e11":
        keys = ["realization", "base_predictor", "policy", "transform"]
        left = _read_csv(left_dir / "scale_runs.csv")
        right = _read_csv(right_dir / "scale_runs.csv")
    else:
        keys = ["realization", "base_predictor", "gamma"]
        left = _read_csv(left_dir / "gamma_runs.csv")
        right = _read_csv(right_dir / "gamma_runs.csv")
    joined, only_left, only_right = _join_runs(left, right, keys)
    deltas = [
        round(float(a["response_mean"]) - float(b["response_mean"]), 3) for a, b in joined
    ]
    changed = [value for value in deltas if value != 0.0]
    by_root: Dict[str, List[float]] = {}
    for (a, _), delta in zip(joined, deltas):
        by_root.setdefault(a["root"], []).append(abs(delta))
    return {
        "kind": kind,
        "left": left_dir.as_posix(),
        "right": right_dir.as_posix(),
        "n_left": len(left),
        "n_right": len(right),
        "n_joined": len(joined),
        "n_only_left": only_left,
        "n_only_right": only_right,
        "n_changed": len(changed),
        "max_abs_delta_ms": max((abs(value) for value in deltas), default=0.0),
        "mean_abs_delta_ms": round(fmean(abs(value) for value in deltas), 4) if deltas else 0.0,
        "by_root": {
            root: {
                "n": len(values),
                "n_changed": sum(1 for value in values if value > 0),
                "max_abs_delta_ms": max(values),
                "mean_abs_delta_ms": round(fmean(values), 4),
            }
            for root, values in sorted(by_root.items())
        },
    }


def _verdicts(directory: Path, kind: str) -> Dict[str, Any]:
    name = "scale_summary.json" if kind == "e11" else "gamma_summary.json"
    path = directory / name
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    summary = payload.get("summary", {})
    keys = E11_VERDICTS if kind == "e11" else E12_VERDICTS
    out: Dict[str, Any] = {
        "dir": directory.as_posix(),
        "n_realizations": summary.get("n_realizations"),
        "n_runs": summary.get("n_runs"),
        "calibration": payload.get("calibration", {}).get("mode"),
        "capacity": payload.get("capacity"),
    }
    for key in keys:
        out[key] = summary.get(key, {}).get("passed")
    if kind == "e11":
        out["determinism_ok"] = summary.get("determinism_ok")
        out["H11.4_n_improved"] = summary.get("H11.4", {}).get("n_improved")
    else:
        by_gamma = summary.get("H12.2", {}).get("by_gamma", {})
        out["strict_wins_by_gamma"] = {
            gamma: value.get("n_strict_win") for gamma, value in by_gamma.items()
        }
        out["total_strict_wins"] = summary.get("H12.2", {}).get("total_strict_wins")
        out["best_gamma"] = summary.get("H12.2", {}).get("best_gamma")
        out["H12.4_n_pareto"] = summary.get("H12.4", {}).get("n_pareto")
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--e11-dir", type=Path, default=RESULTS / "rank-scale-e5")
    parser.add_argument("--e12-dir", type=Path, default=RESULTS / "hrrn-gamma-e5")
    parser.add_argument("--e11-original", type=Path, default=RESULTS / "rank-scale")
    parser.add_argument("--e12-original", type=Path, default=RESULTS / "hrrn-gamma")
    args = parser.parse_args(argv)

    groups = {
        "A 原口径 18": RESULTS / "rank-scale-18",
        "B 原口径 19": RESULTS / "rank-scale-19",
        "C E5 口径 18": RESULTS / "rank-scale-e5-18",
        "D E5 口径 19": RESULTS / "rank-scale-e5",
    }
    groups12 = {
        "A 原口径 18": RESULTS / "hrrn-gamma-18",
        "B 原口径 19": RESULTS / "hrrn-gamma-19",
        "C E5 口径 18": RESULTS / "hrrn-gamma-e5-18",
        "D E5 口径 19": RESULTS / "hrrn-gamma-e5",
    }

    h13_1 = compare_with_replay(args.e11_dir, args.e12_dir)
    regression = {
        "e11": compare_dirs("e11", groups["A 原口径 18"], args.e11_original),
        "e12": compare_dirs("e12", groups12["A 原口径 18"], args.e12_original),
    }
    effects = {
        "口径效应 18 (A vs C) E11": compare_dirs("e11", groups["A 原口径 18"], groups["C E5 口径 18"]),
        "口径效应 18 (A vs C) E12": compare_dirs("e12", groups12["A 原口径 18"], groups12["C E5 口径 18"]),
        "口径效应 19 (B vs D) E11": compare_dirs("e11", groups["B 原口径 19"], groups["D E5 口径 19"]),
        "口径效应 19 (B vs D) E12": compare_dirs("e12", groups12["B 原口径 19"], groups12["D E5 口径 19"]),
        "实现集合效应 (A vs B) E11": compare_dirs("e11", groups["A 原口径 18"], groups["B 原口径 19"]),
        "实现集合效应 (A vs B) E12": compare_dirs("e12", groups12["A 原口径 18"], groups12["B 原口径 19"]),
        "实现集合效应 (C vs D) E11": compare_dirs("e11", groups["C E5 口径 18"], groups["D E5 口径 19"]),
        "实现集合效应 (C vs D) E12": compare_dirs("e12", groups12["C E5 口径 18"], groups12["D E5 口径 19"]),
    }
    verdict_table = [
        {"group": name, "kind": "E11", **_verdicts(directory, "e11")}
        for name, directory in groups.items()
    ] + [
        {"group": name, "kind": "E12", **_verdicts(directory, "e12")}
        for name, directory in groups12.items()
    ]

    h13_2 = {
        key: [row.get(key) for row in verdict_table if row["kind"] == kind]
        for kind, keys in (("E11", E11_VERDICTS), ("E12", E12_VERDICTS))
        for key in keys
    }
    h13_2_passed = all(len(set(values)) == 1 for values in h13_2.values())

    args.out.mkdir(parents=True, exist_ok=True)
    if h13_1["rows"]:
        fieldnames = list(h13_1["rows"][0].keys())
        with (args.out / "cross_impl_cells.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(h13_1["rows"])
    if verdict_table:
        fieldnames = sorted({key for row in verdict_table for key in row})
        with (args.out / "cross_impl_groups.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(verdict_table)

    payload = {
        "h13_1": {key: value for key, value in h13_1.items() if key != "rows"},
        "regression": regression,
        "effects": effects,
        "verdicts": verdict_table,
        "h13_2_values": h13_2,
        "h13_2_passed": h13_2_passed,
    }
    (args.out / "cross_impl_summary.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (args.out / "cross_impl_report.md").write_text(render(payload), encoding="utf-8")
    print(
        f"[cross-impl] H13.1 不一致 {h13_1['n_mismatch']}/{h13_1['n_compared']}；"
        f"H13.2 判定不变 = {h13_2_passed} -> {args.out}"
    )
    return 0


def render(payload: Dict[str, Any]) -> str:
    h1 = payload["h13_1"]
    lines = [
        "# E13 口径对齐复算的核对",
        "",
        "由 `python -m benchmark.cross_impl_check` 生成。只读四组重跑输出与 E5/E6/E7 的",
        "`replay_runs.csv`，不重放、不发起网络调用。",
        "",
        "## H13.1 E5 口径下 E11/E12 与 E5/E6/E7 逐位相同（验证性）",
        "",
        f"- 比对单元 {h1['n_cells']}，其中重放侧缺失 {h1['n_missing']}，实际比对 {h1['n_compared']}。",
        f"- 不一致 {h1['n_mismatch']}；`response_mean` 最大绝对差 {h1['max_abs_delta_response_mean']} ms。",
        f"- 判定：**{'通过' if h1['n_mismatch'] == 0 and h1['n_compared'] > 0 else '不通过'}**。",
        "",
    ]
    if h1["mismatched"]:
        lines += [
            "| 来源 | 实现 | 估计器 | 策略 | 重放标签 | Δ响应均值 | ΔP95 | ΔP99 | Δ排队均值 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for row in h1["mismatched"][:40]:
            lines.append(
                f"| {row['source']} | {row['realization']} | {row['base_predictor']} | "
                f"{row['policy']} | {row['replay_policy']} | {row['delta_response_mean']} | "
                f"{row['delta_response_p95']} | {row['delta_response_p99']} | "
                f"{row['delta_queue_mean']} |"
            )
        lines.append("")

    lines += ["## 回归校验：原口径 18 实现重跑 vs 既有输出", ""]
    for key, value in payload["regression"].items():
        lines.append(
            f"- {key.upper()}：左 {value['n_left']} 行、右 {value['n_right']} 行，"
            f"配对 {value['n_joined']}，仅左 {value['n_only_left']}、仅右 {value['n_only_right']}，"
            f"`response_mean` 改变 {value['n_changed']} 格，最大差 {value['max_abs_delta_ms']} ms。"
        )
    lines += [
        "",
        "## H13.2 / H13.3 各组判定",
        "",
        "| 组 | 口径 | 容量 | 实现数 | 判定 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in payload["verdicts"]:
        keys = E11_VERDICTS if row["kind"] == "E11" else E12_VERDICTS
        verdicts = "，".join(f"{key}={row.get(key)}" for key in keys)
        lines.append(
            f"| {row['group']} / {row['kind']} | {row.get('calibration')} | {row.get('capacity')} | "
            f"{row.get('n_realizations')} | {verdicts} |"
        )
    lines += [
        "",
        f"- 六个判定在四组之间是否完全一致：**{payload['h13_2_passed']}**。",
        "",
        "## H13.4 各 γ 的严格胜出计数（探索性）",
        "",
        "| 组 | 合计 | best_gamma | 各 γ 严格胜出 |",
        "| --- | --- | --- | --- |",
    ]
    for row in payload["verdicts"]:
        if row["kind"] != "E12":
            continue
        lines.append(
            f"| {row['group']} | {row.get('total_strict_wins')} | {row.get('best_gamma')} | "
            f"{json.dumps(row.get('strict_wins_by_gamma'), ensure_ascii=False)} |"
        )
    lines += [
        "",
        "## 口径效应与实现集合效应（逐格 `response_mean` 差）",
        "",
        "| 比较 | 配对格 | 改变格 | 最大差 ms | 平均差 ms |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, value in payload["effects"].items():
        lines.append(
            f"| {name} | {value['n_joined']} | {value['n_changed']} | "
            f"{value['max_abs_delta_ms']} | {value['mean_abs_delta_ms']} |"
        )
    lines += ["", "### 分 root 的口径效应", ""]
    for name in ("口径效应 18 (A vs C) E11", "口径效应 19 (B vs D) E12"):
        value = payload["effects"].get(name)
        if not value:
            continue
        lines += [f"**{name}**", "", "| root | 格数 | 改变格 | 最大差 ms | 平均差 ms |", "| --- | --- | --- | --- | --- |"]
        for root, item in value["by_root"].items():
            lines.append(
                f"| {root} | {item['n']} | {item['n_changed']} | "
                f"{item['max_abs_delta_ms']} | {item['mean_abs_delta_ms']} |"
            )
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
