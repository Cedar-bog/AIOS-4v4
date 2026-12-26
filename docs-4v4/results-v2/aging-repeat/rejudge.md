# E3b-D3 噪声带重判（只读；2026-12-23）

脚本 `benchmark/experiments_aging_noise_rejudge.py`；口径见 `PREREG_v2.md` §E3b「判据操作化」（在 E3b-2 出结果前写定）。原判据结果保留在 `docs-4v4/results-v2/aging/verdicts.md`，本文件不覆盖。

## 一、噪声带（仅由 E3b-2 估计）

| 指标 | N(m) 绝对 | N_rel(m) | 取最大值的组 | 零波动组数 / 总组数 |
| --- | --- | --- | --- | --- |
| response_mean | 359.7660 | 0.3021 | seed0/ratio_inf | 0 / 4 |
| response_p50 | 313.0000 | 0.7240 | seed1/ratio_inf | 0 / 4 |
| response_p95 | 1015.0000 | 0.2772 | seed0/ratio_inf | 0 / 4 |
| response_p99 | 1062.0000 | 0.2221 | seed0/ratio_inf | 0 / 4 |
| queue_mean | 313.5220 | 0.3346 | seed0/ratio_inf | 0 / 4 |
| queue_p95 | 1016.0000 | 0.3146 | seed0/ratio_inf | 0 / 4 |
| queue_max | 813.0000 | 0.1717 | seed0/ratio_inf | 0 / 4 |
| long_p99_queue_wait_ms | 984.0000 | 0.2228 | seed0/ratio_inf | 0 / 4 |
| jain_slowdown | 0.0758 | 0.2663 | seed1/ratio_inf | 0 / 4 |
| jain_response | 0.0889 | 0.2098 | seed1/ratio_inf | 0 / 4 |
| goodput_rps | 5.1640 | 0.1798 | seed0/ratio_inf | 0 / 4 |
| total_completion_ms | 1109.0000 | 0.1760 | seed0/ratio_inf | 0 / 4 |
| peak_concurrency | 0.0000 | 0.0000 | None | 4 / 4 |
| pred_mae | 18.1660 | 0.1557 | seed1/shortest | 0 / 4 |
| pred_bias | 7.1910 | 2.1740 | seed1/ratio_inf | 0 / 4 |
| pred_spearman | 0.0488 | 0.1787 | seed0/shortest | 0 / 4 |
| overtake_pairs | 637.0000 | 0.1507 | seed1/ratio_inf | 0 / 4 |
| overtaken_requests | 14.0000 | 0.1321 | seed1/ratio_inf | 0 / 4 |
| max_overtaken | 24.0000 | 0.1589 | seed1/ratio_inf | 0 / 4 |
| delivered | 0.0000 | 0.0000 | None | 4 / 4 |
| requests | 0.0000 | 0.0000 | None | 4 / 4 |
| notify_missing | 0.0000 | 0.0000 | None | 4 / 4 |
| notify_duplicate | 0.0000 | 0.0000 | None | 4 / 4 |

- 参与重判的指标 23 个；E3b-2 覆盖指标 23 个。

## 二、H3.1 重判（`aging_5.0` vs `shortest`）

| 场景 | 比较 | 种子 | 指标 | 比较值 | 超出噪声带 | 判定 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | aging_5.0 vs shortest | 5 | 23 | 115 | 15 | 存在超出噪声带的差异 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 3 | 23 | 69 | 0 | 噪声带内等价 |

- `v2_continuous_overload` 最大相对噪声带比：seed0 `pred_bias` Δ=-22.4580、N=7.1910。
- `v2_continuous_long_heavy` 最大相对噪声带比：seed1 `pred_spearman` Δ=0.0208、N=0.0488。
- H3.1 原判据（逐位相等 + 最大排队 < 5000 ms）：未通过；「最大排队」子条件与噪声带无关，原样保留：主场景最大排队 7750.0 ms。

## 三、H3.4 重判（`ratio_0` vs `hrrn`、`ratio_inf` vs `shortest`）

| 场景 | 比较 | 种子 | 指标 | 比较值 | 超出噪声带 | 判定 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | ratio_0 vs hrrn | 5 | 23 | 115 | 42 | 存在超出噪声带的差异 |
| v2_continuous_overload | ratio_inf vs shortest | 5 | 23 | 115 | 14 | 存在超出噪声带的差异 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 23 | 69 | 3 | 存在超出噪声带的差异 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 23 | 69 | 0 | 噪声带内等价 |

- H3.4 原判据（逐位相等）：未通过。

## 四、H3.3 重判（ratio k 单调性）

| 场景 | 指标 | 区间 | 可分辨·预期 | 可分辨·反向 | 不可分辨 | 均值差 | N(m) | 重判 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | response_mean | ratio_0 → ratio_0.5 | 1 | 0 | 4 | -254.976 | 359.7660 | 方向一致 |
| v2_continuous_overload | response_mean | ratio_0.5 → ratio_1 | 1 | 0 | 4 | -157.150 | 359.7660 | 方向一致 |
| v2_continuous_overload | response_mean | ratio_1 → ratio_2 | 0 | 0 | 5 | 19.573 | 359.7660 | 不可判定 |
| v2_continuous_overload | response_mean | ratio_2 → ratio_4 | 0 | 0 | 5 | 9.396 | 359.7660 | 不可判定 |
| v2_continuous_overload | response_mean | ratio_4 → ratio_inf | 0 | 0 | 5 | -56.412 | 359.7660 | 不可判定 |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_0 → ratio_0.5 | 0 | 1 | 4 | -1028.000 | 984.0000 | 不可判定 |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_0.5 → ratio_1 | 0 | 1 | 4 | -337.600 | 984.0000 | 不可判定 |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_1 → ratio_2 | 0 | 0 | 5 | 174.600 | 984.0000 | 不可判定 |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_2 → ratio_4 | 0 | 0 | 5 | 125.600 | 984.0000 | 不可判定 |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_4 → ratio_inf | 4 | 0 | 1 | 1734.000 | 984.0000 | 方向一致 |
| v2_continuous_long_heavy | response_mean | ratio_0 → ratio_0.5 | 1 | 0 | 2 | -140.711 | 359.7660 | 方向一致 |
| v2_continuous_long_heavy | response_mean | ratio_0.5 → ratio_1 | 0 | 0 | 3 | -3.133 | 359.7660 | 不可判定 |
| v2_continuous_long_heavy | response_mean | ratio_1 → ratio_2 | 0 | 0 | 3 | 4.770 | 359.7660 | 不可判定 |
| v2_continuous_long_heavy | response_mean | ratio_2 → ratio_4 | 0 | 0 | 3 | -25.308 | 359.7660 | 不可判定 |
| v2_continuous_long_heavy | response_mean | ratio_4 → ratio_inf | 0 | 0 | 3 | -35.728 | 359.7660 | 不可判定 |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_0 → ratio_0.5 | 0 | 0 | 3 | -364.667 | 984.0000 | 不可判定 |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_0.5 → ratio_1 | 0 | 0 | 3 | -15.667 | 984.0000 | 不可判定 |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_1 → ratio_2 | 0 | 0 | 3 | -21.000 | 984.0000 | 不可判定 |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_2 → ratio_4 | 0 | 0 | 3 | 88.667 | 984.0000 | 不可判定 |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_4 → ratio_inf | 3 | 0 | 0 | 2567.667 | 984.0000 | 方向一致 |

- H3.3 原判据：未通过。

## 五、H3.5 重判（超车单调性）

| 场景 | 指标 | 区间 | 可分辨·预期 | 可分辨·反向 | 不可分辨 | 均值差 | N(m) | 重判 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | overtake_pairs | ratio_0 → ratio_0.5 | 0 | 1 | 4 | -219.800 | 637.0000 | 不可判定 |
| v2_continuous_overload | overtake_pairs | ratio_0.5 → ratio_1 | 0 | 0 | 5 | -100.600 | 637.0000 | 不可判定 |
| v2_continuous_overload | overtake_pairs | ratio_1 → ratio_2 | 0 | 0 | 5 | 224.200 | 637.0000 | 不可判定 |
| v2_continuous_overload | overtake_pairs | ratio_2 → ratio_4 | 1 | 0 | 4 | 295.800 | 637.0000 | 方向一致 |
| v2_continuous_overload | overtake_pairs | ratio_4 → ratio_inf | 5 | 0 | 0 | 1819.800 | 637.0000 | 方向一致 |
| v2_continuous_overload | overtaken_requests | ratio_0 → ratio_0.5 | 0 | 0 | 5 | -0.200 | 14.0000 | 不可判定 |
| v2_continuous_overload | overtaken_requests | ratio_0.5 → ratio_1 | 0 | 0 | 5 | -2.000 | 14.0000 | 不可判定 |
| v2_continuous_overload | overtaken_requests | ratio_1 → ratio_2 | 0 | 0 | 5 | -2.200 | 14.0000 | 不可判定 |
| v2_continuous_overload | overtaken_requests | ratio_2 → ratio_4 | 0 | 0 | 5 | 0.000 | 14.0000 | 不可判定 |
| v2_continuous_overload | overtaken_requests | ratio_4 → ratio_inf | 0 | 2 | 3 | -11.000 | 14.0000 | 不可判定 |
| v2_continuous_overload | max_overtaken | ratio_0 → ratio_0.5 | 0 | 1 | 4 | -4.800 | 24.0000 | 不可判定 |
| v2_continuous_overload | max_overtaken | ratio_0.5 → ratio_1 | 0 | 0 | 5 | -3.800 | 24.0000 | 不可判定 |
| v2_continuous_overload | max_overtaken | ratio_1 → ratio_2 | 0 | 0 | 5 | 1.600 | 24.0000 | 不可判定 |
| v2_continuous_overload | max_overtaken | ratio_2 → ratio_4 | 1 | 0 | 4 | 8.000 | 24.0000 | 方向一致 |
| v2_continuous_overload | max_overtaken | ratio_4 → ratio_inf | 5 | 0 | 0 | 88.600 | 24.0000 | 方向一致 |
| v2_continuous_long_heavy | overtake_pairs | ratio_0 → ratio_0.5 | 0 | 0 | 3 | -126.333 | 637.0000 | 不可判定 |
| v2_continuous_long_heavy | overtake_pairs | ratio_0.5 → ratio_1 | 0 | 0 | 3 | 46.000 | 637.0000 | 不可判定 |
| v2_continuous_long_heavy | overtake_pairs | ratio_1 → ratio_2 | 0 | 0 | 3 | 104.000 | 637.0000 | 不可判定 |
| v2_continuous_long_heavy | overtake_pairs | ratio_2 → ratio_4 | 1 | 0 | 2 | 522.000 | 637.0000 | 方向一致 |
| v2_continuous_long_heavy | overtake_pairs | ratio_4 → ratio_inf | 3 | 0 | 0 | 1392.000 | 637.0000 | 方向一致 |
| v2_continuous_long_heavy | overtaken_requests | ratio_0 → ratio_0.5 | 0 | 0 | 3 | -3.000 | 14.0000 | 不可判定 |
| v2_continuous_long_heavy | overtaken_requests | ratio_0.5 → ratio_1 | 0 | 0 | 3 | 3.000 | 14.0000 | 不可判定 |
| v2_continuous_long_heavy | overtaken_requests | ratio_1 → ratio_2 | 0 | 0 | 3 | 4.333 | 14.0000 | 不可判定 |
| v2_continuous_long_heavy | overtaken_requests | ratio_2 → ratio_4 | 0 | 1 | 2 | -11.333 | 14.0000 | 不可判定 |
| v2_continuous_long_heavy | overtaken_requests | ratio_4 → ratio_inf | 0 | 3 | 0 | -17.333 | 14.0000 | 不可判定 |
| v2_continuous_long_heavy | max_overtaken | ratio_0 → ratio_0.5 | 0 | 0 | 3 | -4.333 | 24.0000 | 不可判定 |
| v2_continuous_long_heavy | max_overtaken | ratio_0.5 → ratio_1 | 0 | 0 | 3 | 0.333 | 24.0000 | 不可判定 |
| v2_continuous_long_heavy | max_overtaken | ratio_1 → ratio_2 | 0 | 0 | 3 | 1.667 | 24.0000 | 不可判定 |
| v2_continuous_long_heavy | max_overtaken | ratio_2 → ratio_4 | 0 | 0 | 3 | 11.667 | 24.0000 | 不可判定 |
| v2_continuous_long_heavy | max_overtaken | ratio_4 → ratio_inf | 3 | 0 | 0 | 89.000 | 24.0000 | 方向一致 |

- H3.5 原判据：未通过。

## 六、H3.2 重判（逐条件、逐判据指标）

| 场景 | 条件 | 原判据 | mean 可分辨(支持/违反/不可分辨) | p95 | long_p99 | jain | 重判 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | aging_0.25 | strict_win_over_fifo | 1/0/4 | 1/0/4 | 1/0/4 | 0/0/5 | 不可判定 |
| v2_continuous_overload | aging_1.0 | strict_win_over_fifo | 2/0/3 | 1/0/4 | 2/0/3 | 0/2/3 | strict_win_over_fifo |
| v2_continuous_overload | aging_5.0 | mean_oriented_conditional_win | 2/0/3 | 3/0/2 | 3/1/1 | 0/5/0 | 方向冲突 |
| v2_continuous_overload | ratio_0 | no_clean_win | 2/1/2 | 0/1/4 | 0/1/4 | 0/2/3 | 方向冲突 |
| v2_continuous_overload | ratio_0.5 | mean_oriented_conditional_win | 2/0/3 | 1/0/4 | 1/0/4 | 0/1/4 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_1 | strict_win_over_fifo | 3/0/2 | 0/0/5 | 0/0/5 | 0/0/5 | 不可判定 |
| v2_continuous_overload | ratio_2 | strict_win_over_fifo | 3/0/2 | 0/0/5 | 0/0/5 | 0/1/4 | 不可判定 |
| v2_continuous_overload | ratio_4 | mean_oriented_conditional_win | 3/0/2 | 1/0/4 | 1/0/4 | 0/2/3 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_inf | mean_oriented_conditional_win | 3/0/2 | 1/1/3 | 3/1/1 | 0/4/1 | 方向冲突 |
| v2_continuous_overload | shortest | mean_oriented_conditional_win | 3/0/2 | 5/0/0 | 4/1/0 | 0/4/1 | 方向冲突 |
| v2_continuous_overload | hrrn | mean_oriented_conditional_win | 0/0/5 | 1/0/4 | 3/0/2 | 0/0/5 | 不可判定 |
| v2_continuous_long_heavy | aging_0.25 | strict_win_over_fifo | 1/0/2 | 0/0/3 | 0/0/3 | 0/0/3 | 不可判定 |
| v2_continuous_long_heavy | aging_1.0 | mean_oriented_conditional_win | 1/0/2 | 0/0/3 | 0/0/3 | 0/1/2 | 不可判定 |
| v2_continuous_long_heavy | aging_5.0 | mean_oriented_conditional_win | 1/0/2 | 1/1/1 | 1/2/0 | 0/3/0 | 方向冲突 |
| v2_continuous_long_heavy | ratio_0 | no_clean_win | 1/0/2 | 0/0/3 | 0/1/2 | 0/0/3 | 不可判定 |
| v2_continuous_long_heavy | ratio_0.5 | mean_oriented_conditional_win | 1/0/2 | 0/0/3 | 0/0/3 | 0/0/3 | 不可判定 |
| v2_continuous_long_heavy | ratio_1 | mean_oriented_conditional_win | 1/0/2 | 0/0/3 | 0/0/3 | 0/0/3 | 不可判定 |
| v2_continuous_long_heavy | ratio_2 | mean_oriented_conditional_win | 1/0/2 | 0/0/3 | 0/0/3 | 0/0/3 | 不可判定 |
| v2_continuous_long_heavy | ratio_4 | mean_oriented_conditional_win | 1/0/2 | 0/0/3 | 0/0/3 | 0/2/1 | 不可判定 |
| v2_continuous_long_heavy | ratio_inf | mean_oriented_conditional_win | 1/0/2 | 1/1/1 | 1/2/0 | 0/3/0 | 方向冲突 |
| v2_continuous_long_heavy | shortest | mean_oriented_conditional_win | 1/0/2 | 1/1/1 | 1/2/0 | 0/3/0 | 方向冲突 |
| v2_continuous_long_heavy | hrrn | mean_oriented_conditional_win | 1/0/2 | 0/0/3 | 0/0/3 | 0/0/3 | 不可判定 |

- H3.2 原判据：未通过。

## 七、汇总（原判据与重判并列）

| 假设 | 原判据 | 噪声带重判 |
| --- | --- | --- |
| H3.1 | 未通过 | 存在超出噪声带的差异 |
| H3.2 | 未通过 | 不可判定 12 个条件、方向冲突 7 个条件 |
| H3.3 | 未通过 | 方向一致 5、不可判定 15 |
| H3.4 | 未通过 | 存在超出噪声带的差异 |
| H3.5 | 未通过 | 方向一致 7、不可判定 23 |

