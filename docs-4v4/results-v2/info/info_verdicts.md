# E2 判定：策略 × 信息质量矩阵

运行数 300，场景 2，种子 10；交付数不一致 0，通知缺失 0，通知重复 0。

## 服务时间保真度扫描（污染检查）

全部 300 次运行的"实测平均服务时间 / 计划平均服务时间"：中位数 1.004，P95 1.0095，最大 1.8131。
阈值 1.05（约为中位偏差的 12 倍、P95 的 5 倍），单请求停顿判据为实测/计划 > 1.5。

| 运行 | 请求数 | 计划均值 | 实测均值 | 比值 | 请求比中位数 | 最大请求比 | 停顿请求数 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload/hrrn/noisy_0.3/seed8 | 180 | 235.8 | 427.6 | 1.8131 | 1.005 | 43.68 | 8 |
| v2_continuous_steady/hrrn/sliding/seed5 | 180 | 226.7 | 240.8 | 1.0623 | 1.004 | 4.40 | 8 |
| v2_continuous_steady/shortest/sliding/seed6 | 180 | 252.5 | 319.6 | 1.2657 | 1.005 | 27.42 | 6 |

失真运行 3 次。停顿以成批并发请求同时被拖长 2~4.5 s 的形式出现（同一批请求的实测服务时间几乎相同），是进程级停顿而不是策略效应。预注册只允许在事件缺失或通知次数异常时重跑，因此这些运行不重跑：主判定保留全部运行，敏感性判定剔除这些运行后重算。

## 主判定（全部运行）

使用运行数 300。

### 信息质量（自变量）

| 场景 | 策略 | 估计器 | n | MAE (ms) | 平均服务 (ms) | MAE/服务 | 秩相关 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 10 | 137.5 | 234.4 | 0.587 | -0.082 |
| v2_continuous_steady | shortest | sliding | 10 | 146.5 | 241.4 | 0.607 | 0.199 |
| v2_continuous_steady | shortest | calibrated | 10 | 122.2 | 234.3 | 0.521 | 0.330 |
| v2_continuous_steady | shortest | noisy σ=1.0 | 10 | 272.9 | 234.2 | 1.165 | 0.561 |
| v2_continuous_steady | shortest | noisy σ=0.6 | 10 | 124.5 | 234.4 | 0.531 | 0.716 |
| v2_continuous_steady | shortest | noisy σ=0.3 | 10 | 57.5 | 234.4 | 0.245 | 0.903 |
| v2_continuous_steady | shortest | oracle | 10 | 5.3 | 234.4 | 0.023 | 0.996 |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 10 | 137.5 | 234.2 | 0.587 | -0.087 |
| v2_continuous_steady | hrrn | sliding | 10 | 135.5 | 235.5 | 0.575 | 0.207 |
| v2_continuous_steady | hrrn | calibrated | 10 | 121.4 | 234.6 | 0.517 | 0.335 |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 10 | 275.8 | 234.5 | 1.176 | 0.548 |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 10 | 124.9 | 234.5 | 0.533 | 0.732 |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 10 | 59.2 | 234.7 | 0.252 | 0.899 |
| v2_continuous_steady | hrrn | oracle | 10 | 5.3 | 234.7 | 0.022 | 0.996 |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 10 | 140.7 | 234.7 | 0.600 | -0.066 |
| v2_continuous_overload | shortest | sliding | 10 | 140.4 | 234.7 | 0.598 | 0.200 |
| v2_continuous_overload | shortest | calibrated | 10 | 121.3 | 234.7 | 0.517 | 0.326 |
| v2_continuous_overload | shortest | noisy σ=1.0 | 10 | 245.4 | 234.1 | 1.048 | 0.533 |
| v2_continuous_overload | shortest | noisy σ=0.6 | 10 | 129.4 | 234.4 | 0.552 | 0.719 |
| v2_continuous_overload | shortest | noisy σ=0.3 | 10 | 56.5 | 234.5 | 0.241 | 0.902 |
| v2_continuous_overload | shortest | oracle | 10 | 6.1 | 235.4 | 0.026 | 0.993 |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 10 | 140.3 | 234.3 | 0.599 | -0.092 |
| v2_continuous_overload | hrrn | sliding | 10 | 135.6 | 234.5 | 0.578 | 0.203 |
| v2_continuous_overload | hrrn | calibrated | 10 | 121.0 | 234.3 | 0.516 | 0.342 |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 10 | 275.4 | 234.4 | 1.175 | 0.536 |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 10 | 124.9 | 234.7 | 0.532 | 0.748 |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 10 | 78.3 | 253.6 | 0.309 | 0.897 |
| v2_continuous_overload | hrrn | oracle | 10 | 5.3 | 234.3 | 0.022 | 0.996 |

### H2.1 calibrated 的 MAE 低于 sliding，但仍高于 0.4×平均服务时间

| 场景 | 策略 | n | MAE 差 (calibrated − sliding) | 95% CI | calibrated MAE | 0.4×服务 | 低于 sliding | 高于 0.4×服务 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | 10 | -24.306 | [-48.279, -0.334] | 122.2 | 93.7 | 是 | 是 |
| v2_continuous_steady | hrrn | 10 | -14.130 | [-18.378, -9.882] | 121.4 | 93.9 | 是 | 是 |
| v2_continuous_overload | shortest | 10 | -19.020 | [-23.600, -14.440] | 121.3 | 93.9 | 是 | 是 |
| v2_continuous_overload | hrrn | 10 | -14.563 | [-18.474, -10.651] | 121.0 | 93.7 | 是 | 是 |

合并 40 对：-18.005 [-23.382, -12.628] ms。
**判定：通过**

### 相对 FIFO 的平均响应改善（信息阶梯）

| 场景 | 策略 | 估计器 | n | 改善 (ms) | 95% CI | 均值比 | 显著改善 | 显著劣化 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 10 | 1.00 | [-3.61, 5.61] | 0.9968 | 否 | 否 |
| v2_continuous_steady | shortest | sliding | 10 | -65.39 | [-210.76, 79.98] | 1.2099 | 否 | 否 |
| v2_continuous_steady | shortest | calibrated | 10 | -2.58 | [-38.42, 33.26] | 1.0083 | 否 | 否 |
| v2_continuous_steady | shortest | noisy σ=1.0 | 10 | 22.48 | [4.75, 40.21] | 0.9278 | 是 | 否 |
| v2_continuous_steady | shortest | noisy σ=0.6 | 10 | 23.85 | [6.37, 41.33] | 0.9234 | 是 | 否 |
| v2_continuous_steady | shortest | noisy σ=0.3 | 10 | 27.06 | [7.89, 46.22] | 0.9131 | 是 | 否 |
| v2_continuous_steady | shortest | oracle | 10 | 27.49 | [7.37, 47.61] | 0.9118 | 是 | 否 |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 10 | 1.02 | [-4.18, 6.22] | 0.9967 | 否 | 否 |
| v2_continuous_steady | hrrn | sliding | 10 | -3.60 | [-26.23, 19.03] | 1.0116 | 否 | 否 |
| v2_continuous_steady | hrrn | calibrated | 10 | 6.42 | [-2.66, 15.50] | 0.9794 | 否 | 否 |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 10 | 15.74 | [3.82, 27.67] | 0.9495 | 是 | 否 |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 10 | 14.63 | [3.79, 25.46] | 0.9530 | 是 | 否 |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 10 | 17.88 | [3.64, 32.12] | 0.9426 | 是 | 否 |
| v2_continuous_steady | hrrn | oracle | 10 | 18.31 | [3.05, 33.56] | 0.9412 | 是 | 否 |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 10 | -14.27 | [-46.07, 17.54] | 1.0125 | 否 | 否 |
| v2_continuous_overload | shortest | sliding | 10 | 92.39 | [-27.55, 212.32] | 0.9193 | 否 | 否 |
| v2_continuous_overload | shortest | calibrated | 10 | 188.25 | [105.90, 270.61] | 0.8356 | 是 | 否 |
| v2_continuous_overload | shortest | noisy σ=1.0 | 10 | 415.78 | [339.34, 492.21] | 0.6369 | 是 | 否 |
| v2_continuous_overload | shortest | noisy σ=0.6 | 10 | 476.58 | [399.79, 553.37] | 0.5838 | 是 | 否 |
| v2_continuous_overload | shortest | noisy σ=0.3 | 10 | 494.40 | [418.91, 569.89] | 0.5683 | 是 | 否 |
| v2_continuous_overload | shortest | oracle | 10 | 506.15 | [405.31, 606.99] | 0.5580 | 是 | 否 |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 10 | 4.65 | [-1.54, 10.84] | 0.9959 | 否 | 否 |
| v2_continuous_overload | hrrn | sliding | 10 | 87.06 | [56.04, 118.09] | 0.9240 | 是 | 否 |
| v2_continuous_overload | hrrn | calibrated | 10 | 99.41 | [70.19, 128.63] | 0.9132 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 10 | 279.13 | [204.85, 353.40] | 0.7563 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 10 | 301.14 | [225.56, 376.71] | 0.7370 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 10 | 231.40 | [-3.95, 466.75] | 0.7979 | 否 | 否 |
| v2_continuous_overload | hrrn | oracle | 10 | 377.50 | [302.44, 452.55] | 0.6704 | 是 | 否 |

### 尾部代价与劣化种子（探索性诊断）

劣化种子判据：平均响应比同种子 FIFO 高出 5% 以上。

| 场景 | 策略 | 估计器 | 长请求 P99 排队比（均值） | 长请求 P99 排队比（最大） | 劣化种子 | 劣化明细 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 0.992 | 1.09 | 0/10 | — |
| v2_continuous_steady | shortest | sliding | 3.328 | 6.85 | 2/10 | seed6 +630 ms（+163%，长 P99 ×6.85）；seed8 +122 ms（+43%，长 P99 ×4.47） |
| v2_continuous_steady | shortest | calibrated | 3.319 | 5.15 | 1/10 | seed4 +137 ms（+45%，长 P99 ×2.43） |
| v2_continuous_steady | shortest | noisy σ=1.0 | 2.177 | 3.29 | 0/10 | — |
| v2_continuous_steady | shortest | noisy σ=0.6 | 2.299 | 3.26 | 0/10 | — |
| v2_continuous_steady | shortest | noisy σ=0.3 | 2.493 | 3.74 | 0/10 | — |
| v2_continuous_steady | shortest | oracle | 2.449 | 4.39 | 0/10 | — |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 1.006 | 1.14 | 0/10 | — |
| v2_continuous_steady | hrrn | sliding | 1.563 | 3.44 | 1/10 | seed5 +89 ms（+36%，长 P99 ×3.44） |
| v2_continuous_steady | hrrn | calibrated | 1.177 | 1.45 | 0/10 | — |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 1.525 | 1.89 | 0/10 | — |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 1.385 | 1.86 | 0/10 | — |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 1.492 | 2.00 | 0/10 | — |
| v2_continuous_steady | hrrn | oracle | 1.419 | 1.89 | 0/10 | — |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 1.012 | 1.07 | 1/10 | seed0 +138 ms（+11%，长 P99 ×1.07） |
| v2_continuous_overload | shortest | sliding | 2.231 | 2.81 | 1/10 | seed4 +313 ms（+27%，长 P99 ×2.55） |
| v2_continuous_overload | shortest | calibrated | 2.345 | 2.97 | 0/10 | — |
| v2_continuous_overload | shortest | noisy σ=1.0 | 2.185 | 2.90 | 0/10 | — |
| v2_continuous_overload | shortest | noisy σ=0.6 | 2.217 | 2.88 | 0/10 | — |
| v2_continuous_overload | shortest | noisy σ=0.3 | 2.244 | 2.76 | 0/10 | — |
| v2_continuous_overload | shortest | oracle | 2.222 | 2.69 | 0/10 | — |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 0.999 | 1.02 | 0/10 | — |
| v2_continuous_overload | hrrn | sliding | 1.539 | 2.02 | 0/10 | — |
| v2_continuous_overload | hrrn | calibrated | 1.277 | 1.63 | 0/10 | — |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 1.633 | 2.13 | 0/10 | — |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 1.647 | 2.13 | 0/10 | — |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 1.906 | 4.04 | 1/10 | seed8 +667 ms（+58%，长 P99 ×4.04） |
| v2_continuous_overload | hrrn | oracle | 1.779 | 2.22 | 0/10 | — |

### H2.2 改善随信息质量单调上升

| 场景 | 策略 | 低信息 | 高信息 | n | 差 (高 − 低) ms | 95% CI | 方向 | 显著 | 显著反向 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean | sliding | 10 | -66.39 | [-215.57, 82.80] | 反向 | 否 | 否 |
| v2_continuous_steady | shortest | sliding | calibrated | 10 | 62.81 | [-93.18, 218.80] | 符合 | 否 | 否 |
| v2_continuous_steady | shortest | calibrated | noisy_1.0 | 10 | 25.07 | [-8.42, 58.55] | 符合 | 否 | 否 |
| v2_continuous_steady | shortest | noisy_1.0 | noisy_0.3 | 10 | 4.57 | [0.16, 8.99] | 符合 | 是 | 否 |
| v2_continuous_steady | shortest | noisy_0.3 | oracle | 10 | 0.43 | [-1.72, 2.58] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | global_mean | sliding | 10 | -4.63 | [-27.17, 17.92] | 反向 | 否 | 否 |
| v2_continuous_steady | hrrn | sliding | calibrated | 10 | 10.02 | [-10.69, 30.73] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | calibrated | noisy_1.0 | 10 | 9.33 | [3.79, 14.86] | 符合 | 是 | 否 |
| v2_continuous_steady | hrrn | noisy_1.0 | noisy_0.3 | 10 | 2.14 | [-0.98, 5.25] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | noisy_0.3 | oracle | 10 | 0.42 | [-1.82, 2.67] | 符合 | 否 | 否 |
| v2_continuous_overload | shortest | global_mean | sliding | 10 | 106.66 | [-29.79, 243.10] | 符合 | 否 | 否 |
| v2_continuous_overload | shortest | sliding | calibrated | 10 | 95.86 | [-54.52, 246.25] | 符合 | 否 | 否 |
| v2_continuous_overload | shortest | calibrated | noisy_1.0 | 10 | 227.52 | [154.32, 300.73] | 符合 | 是 | 否 |
| v2_continuous_overload | shortest | noisy_1.0 | noisy_0.3 | 10 | 78.62 | [59.91, 97.34] | 符合 | 是 | 否 |
| v2_continuous_overload | shortest | noisy_0.3 | oracle | 10 | 11.75 | [-31.77, 55.28] | 符合 | 否 | 否 |
| v2_continuous_overload | hrrn | global_mean | sliding | 10 | 82.42 | [55.44, 109.39] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | sliding | calibrated | 10 | 12.35 | [3.92, 20.78] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | calibrated | noisy_1.0 | 10 | 179.71 | [125.12, 234.31] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy_1.0 | noisy_0.3 | 10 | -47.72 | [-290.40, 194.95] | 反向 | 否 | 否 |
| v2_continuous_overload | hrrn | noisy_0.3 | oracle | 10 | 146.09 | [-98.70, 390.89] | 符合 | 否 | 否 |

20 组相邻比较中，7 组显著符合预期方向，0 组显著反向。
**判定（无显著反向）：通过**

### H2.3 达到特征上限时，收益仍显著小于 oracle

| 场景 | 策略 | n | calibrated 改善 | oracle 改善 | 差 (ms) | 95% CI | 通过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | 10 | -2.58 | 27.49 | 30.07 | [-2.90, 63.03] | 否 |
| v2_continuous_steady | hrrn | 10 | 6.42 | 18.31 | 11.89 | [3.50, 20.27] | 是 |
| v2_continuous_overload | shortest | 10 | 188.25 | 506.15 | 317.90 | [219.36, 416.44] | 是 |
| v2_continuous_overload | hrrn | 10 | 99.41 | 377.50 | 278.08 | [222.28, 333.89] | 是 |

**判定：不通过**

### H2.4 任何估计器下都没有 strict_win_over_fifo

| 场景 | 策略 | 估计器 | n | 均值比 | P95 比 | 长请求 P99 比 | Jain | Jain 参考 | 判定 | 逐种子严格胜出 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 10 | 0.9968 | 1.0024 | 1.0055 | 0.8126 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | shortest | sliding | 10 | 1.2099 | 1.4729 | 3.6241 | 0.6416 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | shortest | calibrated | 10 | 1.0083 | 1.2128 | 3.6587 | 0.6765 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | shortest | noisy σ=1.0 | 10 | 0.9278 | 1.0725 | 2.2265 | 0.8887 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | shortest | noisy σ=0.6 | 10 | 0.9234 | 1.0868 | 2.4308 | 0.9084 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | shortest | noisy σ=0.3 | 10 | 0.9131 | 1.0985 | 2.5162 | 0.9268 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | shortest | oracle | 10 | 0.9118 | 1.1548 | 2.4486 | 0.9303 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 10 | 0.9967 | 1.0022 | 1.0167 | 0.8111 | 0.8154 | no_clean_win | 1/10 |
| v2_continuous_steady | hrrn | sliding | 10 | 1.0116 | 1.0303 | 1.4660 | 0.7977 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | hrrn | calibrated | 10 | 0.9794 | 1.0279 | 1.1930 | 0.8261 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 10 | 0.9495 | 1.0490 | 1.5554 | 0.8927 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 10 | 0.9530 | 1.0211 | 1.4544 | 0.8964 | 0.8154 | no_clean_win | 1/10 |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 10 | 0.9426 | 1.0540 | 1.5333 | 0.9189 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | hrrn | oracle | 10 | 0.9412 | 1.0493 | 1.4933 | 0.9225 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 10 | 1.0125 | 1.0069 | 1.0145 | 0.5801 | 0.5852 | no_clean_win | 0/10 |
| v2_continuous_overload | shortest | sliding | 10 | 0.9193 | 1.7180 | 2.1909 | 0.3413 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | calibrated | 10 | 0.8356 | 1.7701 | 2.3196 | 0.2826 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | noisy σ=1.0 | 10 | 0.6369 | 1.3625 | 2.1376 | 0.6885 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | noisy σ=0.6 | 10 | 0.5838 | 1.4007 | 2.1767 | 0.6979 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | noisy σ=0.3 | 10 | 0.5683 | 1.4782 | 2.2166 | 0.6677 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | oracle | 10 | 0.5580 | 1.4696 | 2.1843 | 0.6552 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 10 | 0.9959 | 0.9946 | 0.9991 | 0.5797 | 0.5852 | no_clean_win | 0/10 |
| v2_continuous_overload | hrrn | sliding | 10 | 0.9240 | 1.1746 | 1.5440 | 0.5452 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | calibrated | 10 | 0.9132 | 1.1180 | 1.2712 | 0.5530 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 10 | 0.7563 | 1.1171 | 1.6350 | 0.7438 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 10 | 0.7370 | 1.1156 | 1.6351 | 0.8023 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 10 | 0.7979 | 1.3104 | 1.9088 | 0.7904 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | oracle | 10 | 0.6704 | 1.1389 | 1.7686 | 0.8774 | 0.5852 | mean_oriented_conditional_win | 0/10 |

严格胜出组合数：0。
**判定：通过**

## 敏感性判定（剔除失真运行）

使用运行数 297。

### 信息质量（自变量）

| 场景 | 策略 | 估计器 | n | MAE (ms) | 平均服务 (ms) | MAE/服务 | 秩相关 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 10 | 137.5 | 234.4 | 0.587 | -0.082 |
| v2_continuous_steady | shortest | sliding | 9 | 135.4 | 232.7 | 0.582 | 0.204 |
| v2_continuous_steady | shortest | calibrated | 10 | 122.2 | 234.3 | 0.521 | 0.330 |
| v2_continuous_steady | shortest | noisy σ=1.0 | 10 | 272.9 | 234.2 | 1.165 | 0.561 |
| v2_continuous_steady | shortest | noisy σ=0.6 | 10 | 124.5 | 234.4 | 0.531 | 0.716 |
| v2_continuous_steady | shortest | noisy σ=0.3 | 10 | 57.5 | 234.4 | 0.245 | 0.903 |
| v2_continuous_steady | shortest | oracle | 10 | 5.3 | 234.4 | 0.023 | 0.996 |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 10 | 137.5 | 234.2 | 0.587 | -0.087 |
| v2_continuous_steady | hrrn | sliding | 9 | 134.9 | 234.9 | 0.574 | 0.210 |
| v2_continuous_steady | hrrn | calibrated | 10 | 121.4 | 234.6 | 0.517 | 0.335 |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 10 | 275.8 | 234.5 | 1.176 | 0.548 |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 10 | 124.9 | 234.5 | 0.533 | 0.732 |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 10 | 59.2 | 234.7 | 0.252 | 0.899 |
| v2_continuous_steady | hrrn | oracle | 10 | 5.3 | 234.7 | 0.022 | 0.996 |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 10 | 140.7 | 234.7 | 0.600 | -0.066 |
| v2_continuous_overload | shortest | sliding | 10 | 140.4 | 234.7 | 0.598 | 0.200 |
| v2_continuous_overload | shortest | calibrated | 10 | 121.3 | 234.7 | 0.517 | 0.326 |
| v2_continuous_overload | shortest | noisy σ=1.0 | 10 | 245.4 | 234.1 | 1.048 | 0.533 |
| v2_continuous_overload | shortest | noisy σ=0.6 | 10 | 129.4 | 234.4 | 0.552 | 0.719 |
| v2_continuous_overload | shortest | noisy σ=0.3 | 10 | 56.5 | 234.5 | 0.241 | 0.902 |
| v2_continuous_overload | shortest | oracle | 10 | 6.1 | 235.4 | 0.026 | 0.993 |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 10 | 140.3 | 234.3 | 0.599 | -0.092 |
| v2_continuous_overload | hrrn | sliding | 10 | 135.6 | 234.5 | 0.578 | 0.203 |
| v2_continuous_overload | hrrn | calibrated | 10 | 121.0 | 234.3 | 0.516 | 0.342 |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 10 | 275.4 | 234.4 | 1.175 | 0.536 |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 10 | 124.9 | 234.7 | 0.532 | 0.748 |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 9 | 59.1 | 234.3 | 0.252 | 0.902 |
| v2_continuous_overload | hrrn | oracle | 10 | 5.3 | 234.3 | 0.022 | 0.996 |

### H2.1 calibrated 的 MAE 低于 sliding，但仍高于 0.4×平均服务时间

| 场景 | 策略 | n | MAE 差 (calibrated − sliding) | 95% CI | calibrated MAE | 0.4×服务 | 低于 sliding | 高于 0.4×服务 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | 9 | -14.035 | [-20.771, -7.300] | 121.4 | 92.9 | 是 | 是 |
| v2_continuous_steady | hrrn | 9 | -12.754 | [-16.047, -9.460] | 122.1 | 94.2 | 是 | 是 |
| v2_continuous_overload | shortest | 10 | -19.020 | [-23.600, -14.440] | 121.3 | 93.9 | 是 | 是 |
| v2_continuous_overload | hrrn | 10 | -14.563 | [-18.474, -10.651] | 121.0 | 93.7 | 是 | 是 |

合并 38 对：-15.182 [-17.283, -13.081] ms。
**判定：通过**

### 相对 FIFO 的平均响应改善（信息阶梯）

| 场景 | 策略 | 估计器 | n | 改善 (ms) | 95% CI | 均值比 | 显著改善 | 显著劣化 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 10 | 1.00 | [-3.61, 5.61] | 0.9968 | 否 | 否 |
| v2_continuous_steady | shortest | sliding | 9 | -2.63 | [-38.24, 32.99] | 1.0087 | 否 | 否 |
| v2_continuous_steady | shortest | calibrated | 10 | -2.58 | [-38.42, 33.26] | 1.0083 | 否 | 否 |
| v2_continuous_steady | shortest | noisy σ=1.0 | 10 | 22.48 | [4.75, 40.21] | 0.9278 | 是 | 否 |
| v2_continuous_steady | shortest | noisy σ=0.6 | 10 | 23.85 | [6.37, 41.33] | 0.9234 | 是 | 否 |
| v2_continuous_steady | shortest | noisy σ=0.3 | 10 | 27.06 | [7.89, 46.22] | 0.9131 | 是 | 否 |
| v2_continuous_steady | shortest | oracle | 10 | 27.49 | [7.37, 47.61] | 0.9118 | 是 | 否 |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 10 | 1.02 | [-4.18, 6.22] | 0.9967 | 否 | 否 |
| v2_continuous_steady | hrrn | sliding | 9 | 5.90 | [-2.14, 13.94] | 0.9815 | 否 | 否 |
| v2_continuous_steady | hrrn | calibrated | 10 | 6.42 | [-2.66, 15.50] | 0.9794 | 否 | 否 |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 10 | 15.74 | [3.82, 27.67] | 0.9495 | 是 | 否 |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 10 | 14.63 | [3.79, 25.46] | 0.9530 | 是 | 否 |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 10 | 17.88 | [3.64, 32.12] | 0.9426 | 是 | 否 |
| v2_continuous_steady | hrrn | oracle | 10 | 18.31 | [3.05, 33.56] | 0.9412 | 是 | 否 |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 10 | -14.27 | [-46.07, 17.54] | 1.0125 | 否 | 否 |
| v2_continuous_overload | shortest | sliding | 10 | 92.39 | [-27.55, 212.32] | 0.9193 | 否 | 否 |
| v2_continuous_overload | shortest | calibrated | 10 | 188.25 | [105.90, 270.61] | 0.8356 | 是 | 否 |
| v2_continuous_overload | shortest | noisy σ=1.0 | 10 | 415.78 | [339.34, 492.21] | 0.6369 | 是 | 否 |
| v2_continuous_overload | shortest | noisy σ=0.6 | 10 | 476.58 | [399.79, 553.37] | 0.5838 | 是 | 否 |
| v2_continuous_overload | shortest | noisy σ=0.3 | 10 | 494.40 | [418.91, 569.89] | 0.5683 | 是 | 否 |
| v2_continuous_overload | shortest | oracle | 10 | 506.15 | [405.31, 606.99] | 0.5580 | 是 | 否 |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 10 | 4.65 | [-1.54, 10.84] | 0.9959 | 否 | 否 |
| v2_continuous_overload | hrrn | sliding | 10 | 87.06 | [56.04, 118.09] | 0.9240 | 是 | 否 |
| v2_continuous_overload | hrrn | calibrated | 10 | 99.41 | [70.19, 128.63] | 0.9132 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 10 | 279.13 | [204.85, 353.40] | 0.7563 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 10 | 301.14 | [225.56, 376.71] | 0.7370 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 9 | 331.24 | [255.72, 406.76] | 0.7103 | 是 | 否 |
| v2_continuous_overload | hrrn | oracle | 10 | 377.50 | [302.44, 452.55] | 0.6704 | 是 | 否 |

### 尾部代价与劣化种子（探索性诊断）

劣化种子判据：平均响应比同种子 FIFO 高出 5% 以上。

| 场景 | 策略 | 估计器 | 长请求 P99 排队比（均值） | 长请求 P99 排队比（最大） | 劣化种子 | 劣化明细 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 0.992 | 1.09 | 0/10 | — |
| v2_continuous_steady | shortest | sliding | 2.937 | 4.47 | 1/9 | seed8 +122 ms（+43%，长 P99 ×4.47） |
| v2_continuous_steady | shortest | calibrated | 3.319 | 5.15 | 1/10 | seed4 +137 ms（+45%，长 P99 ×2.43） |
| v2_continuous_steady | shortest | noisy σ=1.0 | 2.177 | 3.29 | 0/10 | — |
| v2_continuous_steady | shortest | noisy σ=0.6 | 2.299 | 3.26 | 0/10 | — |
| v2_continuous_steady | shortest | noisy σ=0.3 | 2.493 | 3.74 | 0/10 | — |
| v2_continuous_steady | shortest | oracle | 2.449 | 4.39 | 0/10 | — |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 1.006 | 1.14 | 0/10 | — |
| v2_continuous_steady | hrrn | sliding | 1.354 | 1.80 | 0/9 | — |
| v2_continuous_steady | hrrn | calibrated | 1.177 | 1.45 | 0/10 | — |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 1.525 | 1.89 | 0/10 | — |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 1.385 | 1.86 | 0/10 | — |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 1.492 | 2.00 | 0/10 | — |
| v2_continuous_steady | hrrn | oracle | 1.419 | 1.89 | 0/10 | — |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 1.012 | 1.07 | 1/10 | seed0 +138 ms（+11%，长 P99 ×1.07） |
| v2_continuous_overload | shortest | sliding | 2.231 | 2.81 | 1/10 | seed4 +313 ms（+27%，长 P99 ×2.55） |
| v2_continuous_overload | shortest | calibrated | 2.345 | 2.97 | 0/10 | — |
| v2_continuous_overload | shortest | noisy σ=1.0 | 2.185 | 2.90 | 0/10 | — |
| v2_continuous_overload | shortest | noisy σ=0.6 | 2.217 | 2.88 | 0/10 | — |
| v2_continuous_overload | shortest | noisy σ=0.3 | 2.244 | 2.76 | 0/10 | — |
| v2_continuous_overload | shortest | oracle | 2.222 | 2.69 | 0/10 | — |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 0.999 | 1.02 | 0/10 | — |
| v2_continuous_overload | hrrn | sliding | 1.539 | 2.02 | 0/10 | — |
| v2_continuous_overload | hrrn | calibrated | 1.277 | 1.63 | 0/10 | — |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 1.633 | 2.13 | 0/10 | — |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 1.647 | 2.13 | 0/10 | — |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 1.668 | 2.24 | 0/9 | — |
| v2_continuous_overload | hrrn | oracle | 1.779 | 2.22 | 0/10 | — |

### H2.2 改善随信息质量单调上升

| 场景 | 策略 | 低信息 | 高信息 | n | 差 (高 − 低) ms | 95% CI | 方向 | 显著 | 显著反向 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean | sliding | 9 | -1.96 | [-38.33, 34.40] | 反向 | 否 | 否 |
| v2_continuous_steady | shortest | sliding | calibrated | 9 | -3.28 | [-54.08, 47.53] | 反向 | 否 | 否 |
| v2_continuous_steady | shortest | calibrated | noisy_1.0 | 10 | 25.07 | [-8.42, 58.55] | 符合 | 否 | 否 |
| v2_continuous_steady | shortest | noisy_1.0 | noisy_0.3 | 10 | 4.57 | [0.16, 8.99] | 符合 | 是 | 否 |
| v2_continuous_steady | shortest | noisy_0.3 | oracle | 10 | 0.43 | [-1.72, 2.58] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | global_mean | sliding | 9 | 4.83 | [-3.28, 12.94] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | sliding | calibrated | 9 | 1.02 | [-3.22, 5.25] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | calibrated | noisy_1.0 | 10 | 9.33 | [3.79, 14.86] | 符合 | 是 | 否 |
| v2_continuous_steady | hrrn | noisy_1.0 | noisy_0.3 | 10 | 2.14 | [-0.98, 5.25] | 符合 | 否 | 否 |
| v2_continuous_steady | hrrn | noisy_0.3 | oracle | 10 | 0.42 | [-1.82, 2.67] | 符合 | 否 | 否 |
| v2_continuous_overload | shortest | global_mean | sliding | 10 | 106.66 | [-29.79, 243.10] | 符合 | 否 | 否 |
| v2_continuous_overload | shortest | sliding | calibrated | 10 | 95.86 | [-54.52, 246.25] | 符合 | 否 | 否 |
| v2_continuous_overload | shortest | calibrated | noisy_1.0 | 10 | 227.52 | [154.32, 300.73] | 符合 | 是 | 否 |
| v2_continuous_overload | shortest | noisy_1.0 | noisy_0.3 | 10 | 78.62 | [59.91, 97.34] | 符合 | 是 | 否 |
| v2_continuous_overload | shortest | noisy_0.3 | oracle | 10 | 11.75 | [-31.77, 55.28] | 符合 | 否 | 否 |
| v2_continuous_overload | hrrn | global_mean | sliding | 10 | 82.42 | [55.44, 109.39] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | sliding | calibrated | 10 | 12.35 | [3.92, 20.78] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | calibrated | noisy_1.0 | 10 | 179.71 | [125.12, 234.31] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy_1.0 | noisy_0.3 | 9 | 59.46 | [47.62, 71.30] | 符合 | 是 | 否 |
| v2_continuous_overload | hrrn | noisy_0.3 | oracle | 9 | 37.97 | [26.52, 49.41] | 符合 | 是 | 否 |

20 组相邻比较中，9 组显著符合预期方向，0 组显著反向。
**判定（无显著反向）：通过**

### H2.3 达到特征上限时，收益仍显著小于 oracle

| 场景 | 策略 | n | calibrated 改善 | oracle 改善 | 差 (ms) | 95% CI | 通过 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | 10 | -2.58 | 27.49 | 30.07 | [-2.90, 63.03] | 否 |
| v2_continuous_steady | hrrn | 10 | 6.42 | 18.31 | 11.89 | [3.50, 20.27] | 是 |
| v2_continuous_overload | shortest | 10 | 188.25 | 506.15 | 317.90 | [219.36, 416.44] | 是 |
| v2_continuous_overload | hrrn | 10 | 99.41 | 377.50 | 278.08 | [222.28, 333.89] | 是 |

**判定：不通过**

### H2.4 任何估计器下都没有 strict_win_over_fifo

| 场景 | 策略 | 估计器 | n | 均值比 | P95 比 | 长请求 P99 比 | Jain | Jain 参考 | 判定 | 逐种子严格胜出 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | shortest | global_mean（预注册的 constant） | 10 | 0.9968 | 1.0024 | 1.0055 | 0.8126 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | shortest | sliding | 9 | 1.0087 | 1.1771 | 3.0395 | 0.6695 | 0.8290 | no_clean_win | 0/9 |
| v2_continuous_steady | shortest | calibrated | 10 | 1.0083 | 1.2128 | 3.6587 | 0.6765 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | shortest | noisy σ=1.0 | 10 | 0.9278 | 1.0725 | 2.2265 | 0.8887 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | shortest | noisy σ=0.6 | 10 | 0.9234 | 1.0868 | 2.4308 | 0.9084 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | shortest | noisy σ=0.3 | 10 | 0.9131 | 1.0985 | 2.5162 | 0.9268 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | shortest | oracle | 10 | 0.9118 | 1.1548 | 2.4486 | 0.9303 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | hrrn | global_mean（预注册的 constant） | 10 | 0.9967 | 1.0022 | 1.0167 | 0.8111 | 0.8154 | no_clean_win | 1/10 |
| v2_continuous_steady | hrrn | sliding | 9 | 0.9815 | 1.0102 | 1.3594 | 0.8124 | 0.8014 | no_clean_win | 0/9 |
| v2_continuous_steady | hrrn | calibrated | 10 | 0.9794 | 1.0279 | 1.1930 | 0.8261 | 0.8154 | no_clean_win | 0/10 |
| v2_continuous_steady | hrrn | noisy σ=1.0 | 10 | 0.9495 | 1.0490 | 1.5554 | 0.8927 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | hrrn | noisy σ=0.6 | 10 | 0.9530 | 1.0211 | 1.4544 | 0.8964 | 0.8154 | no_clean_win | 1/10 |
| v2_continuous_steady | hrrn | noisy σ=0.3 | 10 | 0.9426 | 1.0540 | 1.5333 | 0.9189 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_steady | hrrn | oracle | 10 | 0.9412 | 1.0493 | 1.4933 | 0.9225 | 0.8154 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | global_mean（预注册的 constant） | 10 | 1.0125 | 1.0069 | 1.0145 | 0.5801 | 0.5852 | no_clean_win | 0/10 |
| v2_continuous_overload | shortest | sliding | 10 | 0.9193 | 1.7180 | 2.1909 | 0.3413 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | calibrated | 10 | 0.8356 | 1.7701 | 2.3196 | 0.2826 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | noisy σ=1.0 | 10 | 0.6369 | 1.3625 | 2.1376 | 0.6885 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | noisy σ=0.6 | 10 | 0.5838 | 1.4007 | 2.1767 | 0.6979 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | noisy σ=0.3 | 10 | 0.5683 | 1.4782 | 2.2166 | 0.6677 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | shortest | oracle | 10 | 0.5580 | 1.4696 | 2.1843 | 0.6552 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | global_mean（预注册的 constant） | 10 | 0.9959 | 0.9946 | 0.9991 | 0.5797 | 0.5852 | no_clean_win | 0/10 |
| v2_continuous_overload | hrrn | sliding | 10 | 0.9240 | 1.1746 | 1.5440 | 0.5452 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | calibrated | 10 | 0.9132 | 1.1180 | 1.2712 | 0.5530 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | noisy σ=1.0 | 10 | 0.7563 | 1.1171 | 1.6350 | 0.7438 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | noisy σ=0.6 | 10 | 0.7370 | 1.1156 | 1.6351 | 0.8023 | 0.5852 | mean_oriented_conditional_win | 0/10 |
| v2_continuous_overload | hrrn | noisy σ=0.3 | 9 | 0.7103 | 1.1322 | 1.6575 | 0.8429 | 0.5841 | mean_oriented_conditional_win | 0/9 |
| v2_continuous_overload | hrrn | oracle | 10 | 0.6704 | 1.1389 | 1.7686 | 0.8774 | 0.5852 | mean_oriented_conditional_win | 0/10 |

严格胜出组合数：0。
**判定：通过**

## 主判定与敏感性判定的差异

| 假设 | 主判定 | 敏感性判定 |
| --- | --- | --- |
| H2.1 | 通过 | 通过 |
| H2.2 | 通过 | 通过 |
| H2.3 | 不通过 | 不通过 |
| H2.4 | 通过 | 通过 |

