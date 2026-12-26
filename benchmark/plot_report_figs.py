"""生成精简版报告新增的三张图（真实 API 现场 vs 配对、档位消融、信息阶梯）。

需要 matplotlib（系统 Python 3.13；项目 venv 未安装 matplotlib）。
输出到 docs-4v4/figures-v2/。
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "docs-4v4", "figures-v2")
os.makedirs(OUT, exist_ok=True)


def fig_field_vs_paired():
    conds = ["hrrn_calibrated", "hrrn_sliding", "shortest_calibrated"]
    field = [0.6891, 0.9079, 0.7291]
    paired = [0.851, 0.879, 0.811]
    x = range(len(conds))
    w = 0.36
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    b1 = ax.bar([i - w / 2 for i in x], field, w, label="现场（未配对）", color="#c44e52")
    b2 = ax.bar([i + w / 2 for i in x], paired, w, label="同一实现内配对重放", color="#4c72b0")
    ax.axhline(1.0, color="0.4", ls="--", lw=1)
    ax.text(-0.45, 1.01, "FIFO = 1.0", fontsize=8, color="0.3")
    for bars in (b1, b2):
        for r in bars:
            ax.annotate(f"{r.get_height():.3f}", (r.get_x() + r.get_width() / 2, r.get_height()),
                        textcoords="offset points", xytext=(0, 3), ha="center", fontsize=8)
    ax.set_xticks(list(x))
    ax.set_xticklabels(conds, fontsize=9)
    ax.set_ylabel("平均响应比（相对 FIFO）")
    ax.set_ylim(0.6, 1.08)
    ax.set_title("真实 API v3：现场读数与配对重放（8 份服务实现）", fontsize=10)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "real_field_vs_paired.png"), dpi=160)
    plt.close(fig)


def fig_tier_ablation():
    policies = ["oracle_shortest", "shortest_calibrated", "shortest_sliding", "ratio_4",
                "ratio_2", "ratio_1", "hrrn_calibrated", "hrrn_sliding", "aging_20"]
    v3 = [0.772, 0.811, 0.830, 0.838, 0.847, 0.850, 0.851, 0.879, 0.962]
    v7 = [0.793, 1.069, 1.076, 1.048, 1.015, 1.005, 1.001, 1.000, 1.012]
    x = range(len(policies))
    w = 0.36
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    ax.bar([i - w / 2 for i in x], v3, w, label="v3（有 max_tokens 档位）", color="#4c72b0")
    ax.bar([i + w / 2 for i in x], v7, w, label="v7（档位抹平为常数 1600）", color="#dd8452")
    ax.axhline(1.0, color="0.4", ls="--", lw=1)
    ax.set_xticks(list(x))
    ax.set_xticklabels(policies, rotation=30, ha="right", fontsize=8)
    ax.set_ylabel("配对平均响应比（相对 FIFO）")
    ax.set_ylim(0.7, 1.15)
    ax.set_title("档位信息消融：抹平 max_tokens 后整族策略收益归零", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "tier_ablation.png"), dpi=160)
    plt.close(fig)


def fig_info_ladder():
    names = ["global_mean", "sliding", "calibrated", "noisy σ=1.0", "noisy σ=0.6",
             "noisy σ=0.3", "oracle"]
    rank = [-0.08, 0.20, 0.33, 0.545, 0.735, 0.90, 0.99]
    series = {
        "过载 shortest": [1.0125, 0.9193, 0.8356, 0.6369, 0.5838, 0.5683, 0.5580],
        "过载 hrrn": [0.9959, 0.9240, 0.9132, 0.7563, 0.7370, 0.7979, 0.6704],
        "稳态 shortest": [0.9968, 1.2099, 1.0083, 0.9278, 0.9234, 0.9131, 0.9118],
        "稳态 hrrn": [0.9967, 1.0116, 0.9794, 0.9495, 0.9530, 0.9426, 0.9412],
    }
    styles = {
        "过载 shortest": ("#c44e52", "o"),
        "过载 hrrn": ("#dd8452", "s"),
        "稳态 shortest": ("#4c72b0", "^"),
        "稳态 hrrn": ("#55a868", "D"),
    }
    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    for label, ys in series.items():
        color, marker = styles[label]
        ax.plot(rank, ys, marker=marker, color=color, lw=1.2, ms=5, label=label)
    ax.axhline(1.0, color="0.4", ls="--", lw=1)
    for x, name in zip(rank, names):
        ax.annotate(name, (x, 0.395), fontsize=7, rotation=90, va="bottom", ha="center",
                    color="0.35")
    ax.plot([0.69], [0.851], marker="*", ms=13, color="k", ls="none")
    ax.annotate("真实 API hrrn_calibrated\n（秩相关 0.69，比 0.851）", (0.69, 0.851),
                xytext=(0.47, 1.11), ha="center", va="center", fontsize=7.5,
                arrowprops=dict(arrowstyle="->", lw=0.8, color="0.3"))
    ax.set_xlabel("预测值与实测服务时间的秩相关（Spearman）")
    ax.set_ylabel("平均响应比（相对同种子 FIFO）")
    ax.set_xlim(-0.15, 1.05)
    ax.set_ylim(0.38, 1.26)
    ax.set_title("信息阶梯：收益随秩相关单调，MAE 不决定收益", fontsize=10)
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "info_ladder.png"), dpi=160)
    plt.close(fig)


if __name__ == "__main__":
    fig_field_vs_paired()
    fig_tier_ablation()
    fig_info_ladder()
    print("written to", OUT)
