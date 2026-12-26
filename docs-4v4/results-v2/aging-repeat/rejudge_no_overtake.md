# E3b-D3 补充诊断（修正版）：剔除作废越位列后的噪声带重判

**事后修正**；口径与判据见 `PREREG_v2.md` 的「补充诊断 G」（在看到任何重算结果之前写定）。
脚本 `benchmark/diagnostics_rejudge_no_overtake.py`；只读 E3 归档与 E3b-2 噪声带，不发起任何运行，不修改 `rejudge.{json,md}`。

剔除的三列（补充诊断 F 判定作废）：

- `overtake_pairs`（已剔除）
- `overtaken_requests`（已剔除）
- `max_overtaken`（已剔除）

指标数 23 → **20**。

## 零、自检（用全部 23 个指标重算，与 `rejudge.json` 逐位比对）

| 项 | 与归档逐位一致 |
| --- | --- |
| 指标列表 | 是 |
| H3.1 | 是 |
| H3.4 | 是 |
| H3.3 | 是 |
| H3.2 | 是 |

- 自检全部通过：脚本与归档口径一致，差异只来自剔除三列。

## 一、H3.1（`aging_5.0` vs `shortest`）

| 场景 | 比较 | 种子 | 指标 前→后 | 比较值 前→后 | 超出噪声带 前→后 | 其中来自作废列 | 判定 前→后 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | aging_5.0 vs shortest | 5 | 23 → 20 | 115 → 100 | 15 → 13 | 2 / 15 | 存在超出噪声带的差异 → 存在超出噪声带的差异 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 3 | 23 → 20 | 69 → 60 | 0 → 0 | 0 / 9 | 噪声带内等价 → 噪声带内等价 |

- 判定类别变化的比较 0 / 2 个。
- `v2_continuous_overload` / aging_5.0 vs shortest 剔除后最大相对噪声带比：seed0 `pred_bias` Δ=-22.4580、N=7.1910。
- `v2_continuous_long_heavy` / aging_5.0 vs shortest 剔除后最大相对噪声带比：seed1 `pred_spearman` Δ=0.0208、N=0.0488。
- H3.1 原判据：未通过（与噪声带无关，原样保留）。

## 二、H3.4（`ratio_0` vs `hrrn`、`ratio_inf` vs `shortest`）

| 场景 | 比较 | 种子 | 指标 前→后 | 比较值 前→后 | 超出噪声带 前→后 | 其中来自作废列 | 判定 前→后 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | ratio_0 vs hrrn | 5 | 23 → 20 | 115 → 100 | 42 → 37 | 5 / 15 | 存在超出噪声带的差异 → 存在超出噪声带的差异 |
| v2_continuous_overload | ratio_inf vs shortest | 5 | 23 → 20 | 115 → 100 | 14 → 10 | 4 / 15 | 存在超出噪声带的差异 → 存在超出噪声带的差异 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 23 → 20 | 69 → 60 | 3 → 2 | 1 / 9 | 存在超出噪声带的差异 → 存在超出噪声带的差异 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 23 → 20 | 69 → 60 | 0 → 0 | 0 / 9 | 噪声带内等价 → 噪声带内等价 |

- 判定类别变化的比较 0 / 4 个。
- `v2_continuous_overload` / ratio_0 vs hrrn 剔除后最大相对噪声带比：seed3 `pred_bias` Δ=-174.4770、N=7.1910。
- `v2_continuous_overload` / ratio_inf vs shortest 剔除后最大相对噪声带比：seed1 `queue_mean` Δ=-421.1950、N=313.5220。
- `v2_continuous_long_heavy` / ratio_0 vs hrrn 剔除后最大相对噪声带比：seed1 `response_p50` Δ=391.0000、N=313.0000。
- `v2_continuous_long_heavy` / ratio_inf vs shortest 剔除后最大相对噪声带比：seed1 `jain_slowdown` Δ=-0.0471、N=0.0758。
- H3.4 原判据：未通过（与噪声带无关，原样保留）。

## 三、H3.3（ratio k 单调性）与 H3.2（逐条件判据）

两节的指标按定义不含作废列，重算结果与归档**逐位一致**（见自检表），因此不需要修正。

## 四、H3.5（超车单调性）

整节作废：其三个指标（`overtake_pairs` / `overtaken_requests` / `max_overtaken`）即作废列，本诊断不再重算。

## 五、判据结论

- H3.1 + H3.4 合计「超出噪声带」计数 74 → **62**；其中来自作废列的 12 个。
- 判定类别变化的比较 **0** 个（判据：> 0 则必须在报告附录 C 新增一行）。
- 计数与判定以剔除后为准；剔除前数值同时保留，便于对照。

