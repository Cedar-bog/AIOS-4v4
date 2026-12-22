"""根据 aggregate_v2 的 CSV 生成 v2 图表（使用系统 Python 的 matplotlib）。"""

import argparse
import csv
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _read(path: Path) -> List[Dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _f(row: Dict[str, str], key: str) -> Optional[float]:
    value = row.get(key)
    if value in (None, ""):
        return None
    return float(value)


def plot_mechanism(rows: List[Dict[str, str]], out: Path) -> None:
    configs = ["v2_continuous_steady", "v2_continuous_overload"]
    variants = ["original", "notify", "batched", "bounded_fifo"]
    labels = {"original": "original", "notify": "notify", "batched": "batched", "bounded_fifo": "bounded"}
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    for ax, (metric, ci_key, title) in zip(axes, [
        ("response_ms_mean_avg", "response_ms_mean_ci", "Mean response (ms)"),
        ("response_ms_p95_avg", "response_ms_p95_ci", "P95 response (ms)"),
        ("goodput_rps_avg", "goodput_rps_ci", "Goodput (req/s)"),
    ]):
        width = 0.35
        for offset, config in enumerate(configs):
            values = []
            errors = []
            for variant in variants:
                match = [r for r in rows if r["experiment"] == "mechanism"
                         and r["config"] == config and r["variant"] == variant]
                values.append(_f(match[0], metric) if match else 0.0)
                errors.append(_f(match[0], ci_key) if match else 0.0)
            xs = [index + (offset - 0.5) * width for index in range(len(variants))]
            ax.bar(xs, values, width, yerr=errors, capsize=3,
                   label=config.replace("v2_continuous_", ""))
        ax.set_xticks(range(len(variants)))
        ax.set_xticklabels([labels[v] for v in variants], rotation=15)
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.3)
    axes[0].legend(fontsize=8)
    fig.suptitle("Mechanism ablation on continuous long-tail workload (10 seeds, 95% CI)")
    fig.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_policy_tradeoff(rows: List[Dict[str, str]], out: Path) -> None:
    configs = ["v2_continuous_steady", "v2_continuous_overload"]
    variants = ["fifo", "shortest", "hrrn", "aging_shortest", "mlfq", "oracle_shortest"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for ax, config in zip(axes, configs):
        for variant in variants:
            match = [r for r in rows if r["experiment"] == "policies"
                     and r["config"] == config and r["variant"] == variant]
            if not match:
                continue
            row = match[0]
            mean = _f(row, "response_ms_mean_avg")
            p95 = _f(row, "response_ms_p95_avg")
            ci = _f(row, "response_ms_mean_ci") or 0.0
            if mean is None or p95 is None:
                continue
            ax.errorbar(mean / 1000.0, p95 / 1000.0, xerr=ci / 1000.0, fmt="o", capsize=3)
            ax.annotate(variant, (mean / 1000.0, p95 / 1000.0), fontsize=8,
                        xytext=(4, 3), textcoords="offset points")
        ax.set_xlabel("Mean response (s)")
        ax.set_ylabel("P95 response (s)")
        ax.set_title(config.replace("v2_continuous_", "Synthetic "))
        ax.grid(alpha=0.3)
    fig.suptitle("Selection policy tradeoff at C=8 (10 seeds)")
    fig.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_sensitivity(rows: List[Dict[str, str]], out: Path) -> None:
    configs = ["v2_continuous_short_heavy", "v2_continuous_long_heavy"]
    variants = ["fifo", "shortest", "hrrn", "aging_shortest", "mlfq"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for ax, metric, title in [
        (axes[0], "response_ms_mean_avg", "Mean response (ms)"),
        (axes[1], "long_p99_queue_wait_ms_avg", "Long P99 queue wait (ms)"),
    ]:
        width = 0.35
        for offset, config in enumerate(configs):
            values = []
            errors = []
            ci_key = metric.replace("_avg", "_ci")
            for variant in variants:
                match = [r for r in rows if r["experiment"] == "sensitivity"
                         and r["config"] == config and r["variant"] == variant]
                values.append(_f(match[0], metric) if match else 0.0)
                errors.append(_f(match[0], ci_key) if match else 0.0)
            xs = [i + (offset - 0.5) * width for i in range(len(variants))]
            ax.bar(xs, values, width, yerr=errors, capsize=3,
                   label="short-heavy" if "short" in config else "long-heavy")
        ax.set_xticks(range(len(variants)))
        ax.set_xticklabels(variants, rotation=15)
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.3)
    axes[0].legend(fontsize=8)
    fig.suptitle("Composition sensitivity at rho=1.2, C=8 (5 seeds)")
    fig.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_trace(rows: List[Dict[str, str]], trace_name: str, out: Path) -> None:
    policies = ["shortest", "hrrn", "aging_shortest", "mlfq", "oracle_shortest"]
    subset = [r for r in rows if r["trace"] == trace_name]
    utilizations = sorted({float(r["utilization"]) for r in subset})
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    for ax, metric, title in [
        (axes[0], "mean_response_s_avg", "Mean response / FIFO"),
        (axes[1], "p95_response_s_avg", "P95 response / FIFO"),
    ]:
        batched_ratios: List[float] = []
        for policy in policies:
            xs, ys = [], []
            for util in utilizations:
                ref = [r for r in subset if float(r["utilization"]) == util and r["policy"] == "fifo"]
                cur = [r for r in subset if float(r["utilization"]) == util and r["policy"] == policy]
                if not ref or not cur:
                    continue
                base = _f(ref[0], metric)
                value = _f(cur[0], metric)
                if base and value is not None:
                    xs.append(util)
                    ys.append(value / base)
            if xs:
                ax.plot(xs, ys, marker="o", label=policy)
        for util in utilizations:
            ref = [r for r in subset if float(r["utilization"]) == util and r["policy"] == "fifo"]
            cur = [r for r in subset if float(r["utilization"]) == util and r["policy"] == "batched_fifo"]
            if ref and cur:
                base = _f(ref[0], metric)
                value = _f(cur[0], metric)
                if base and value is not None:
                    batched_ratios.append(value / base)
        if batched_ratios:
            ax.text(
                0.02, 0.97,
                f"batched_fifo / FIFO: {min(batched_ratios):.1f}x-{max(batched_ratios):.1f}x (off scale)",
                transform=ax.transAxes, fontsize=8, va="top",
                bbox={"facecolor": "white", "alpha": 0.7, "edgecolor": "none"},
            )
        ax.axhline(1.0, color="black", linewidth=1, linestyle="--")
        low, high = ax.get_ylim()
        ax.set_ylim(low, high + 0.2 * (high - low))
        ax.set_xlabel("Utilization rho")
        ax.set_title(title)
        ax.grid(alpha=0.3)
    axes[0].legend(fontsize=8, loc="lower left")
    fig.suptitle(f"Azure trace replay: {trace_name} (10 seeds, C=4)")
    fig.tight_layout()
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("docs-4v4/results-v2"))
    parser.add_argument("--out", type=Path, default=Path("docs-4v4/figures-v2"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    mock_path = args.results / "mock_aggregate.csv"
    trace_path = args.results / "trace_aggregate.csv"
    if mock_path.exists():
        mock_rows = _read(mock_path)
        if any(r["experiment"] == "mechanism" for r in mock_rows):
            plot_mechanism(mock_rows, args.out / "mechanism_ablation.png")
        if any(r["experiment"] == "policies" for r in mock_rows):
            plot_policy_tradeoff(mock_rows, args.out / "policy_tradeoff.png")
        if any(r["experiment"] == "sensitivity" for r in mock_rows):
            plot_sensitivity(mock_rows, args.out / "sensitivity.png")
    if trace_path.exists():
        trace_rows = _read(trace_path)
        for trace_name, filename in [
            ("azure_code.csv", "trace_code_tradeoff.png"),
            ("azure_conv.csv", "trace_conv_tradeoff.png"),
        ]:
            if any(r["trace"] == trace_name for r in trace_rows):
                plot_trace(trace_rows, trace_name, args.out / filename)
    print(f"figures written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
