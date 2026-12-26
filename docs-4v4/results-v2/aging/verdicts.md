# E3 判定（只读已归档结果；2026-12-23）

脚本 `benchmark/experiments_aging_verdicts.py`；判据来自 `PREREG_v2.md` §E3，阈值常量直接导入 `benchmark/aggregate_v2.py`。不新增任何运行。

## 一、复核

- 运行数 96（预期 96）；比较列 26 个（除 key, label, policy, selection_params）。
- 均值比值口径与已归档 `aging_paired.csv` 复核：cells=220、max_abs_diff=4.940e-05、passed=True。

## 二、胜出判定（多种子均值比值）

| 场景 | 条件 | mean 比值 | p95 比值 | long_p99 比值 | jain 差 | 判定 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | aging_0.25 | 0.8862 | 0.8916 | 0.8779 | 0.0069 | strict_win_over_fifo |
| v2_continuous_overload | aging_1.0 | 0.7929 | 0.8673 | 0.8387 | -0.0397 | strict_win_over_fifo |
| v2_continuous_overload | aging_5.0 | 0.6668 | 1.4711 | 1.7214 | -0.2514 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_0 | 0.9539 | 1.3915 | 1.5493 | -0.0864 | no_clean_win |
| v2_continuous_overload | ratio_0.5 | 0.7999 | 1.0323 | 1.1477 | -0.0631 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_1 | 0.7050 | 0.9318 | 1.0158 | -0.0342 | strict_win_over_fifo |
| v2_continuous_overload | ratio_2 | 0.7169 | 0.9792 | 1.0840 | -0.0477 | strict_win_over_fifo |
| v2_continuous_overload | ratio_4 | 0.7225 | 1.0012 | 1.1331 | -0.0861 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_inf | 0.6885 | 1.4676 | 1.8105 | -0.2278 | mean_oriented_conditional_win |
| v2_continuous_overload | shortest | 0.7618 | 1.5820 | 1.8985 | -0.2224 | mean_oriented_conditional_win |
| v2_continuous_overload | hrrn | 0.9388 | 1.1986 | 1.3381 | -0.0407 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | aging_0.25 | 0.9210 | 0.9485 | 0.9428 | -0.0333 | strict_win_over_fifo |
| v2_continuous_long_heavy | aging_1.0 | 0.8539 | 0.9226 | 0.8800 | -0.0681 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | aging_5.0 | 0.7989 | 1.7248 | 2.5501 | -0.2926 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_0 | 0.9704 | 1.0684 | 1.4249 | -0.0289 | no_clean_win |
| v2_continuous_long_heavy | ratio_0.5 | 0.8584 | 0.9765 | 1.2342 | -0.0174 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_1 | 0.8559 | 0.9834 | 1.2260 | -0.0196 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_2 | 0.8597 | 0.9765 | 1.2150 | -0.0211 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_4 | 0.8396 | 1.0494 | 1.2614 | -0.1005 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_inf | 0.8111 | 1.7227 | 2.6045 | -0.3042 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | shortest | 0.8024 | 1.6989 | 2.6129 | -0.2915 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | hrrn | 0.8731 | 0.9883 | 1.2532 | -0.0105 | mean_oriented_conditional_win |

## 三、H3.1（验证性）

- 主场景最大排队时长 7750.0 ms（ratio_0 / seed3），阈值 5000 ms：不满足。
- `aging_5.0` 与 `shortest` 逐位相等：比较 130 个值、不一致 86 处。
- **H3.1 判定：未通过**。
- 只报告（跨负载）：`v2_continuous_long_heavy` 最大排队 5266.0 ms（shortest / seed0）；`aging_5.0` 与 `shortest` 不一致 53 / 78 处。

## 四、H3.2（验证性）

- `v2_continuous_overload/aging_0.25` → strict_win_over_fifo
- `v2_continuous_overload/aging_1.0` → strict_win_over_fifo
- `v2_continuous_overload/aging_5.0` → mean_oriented_conditional_win
- `v2_continuous_long_heavy/aging_0.25` → strict_win_over_fifo
- `v2_continuous_long_heavy/aging_1.0` → mean_oriented_conditional_win
- `v2_continuous_long_heavy/aging_5.0` → mean_oriented_conditional_win
- 主场景 strict_win 的绝对阈值：['aging_0.25', 'aging_1.0']；θ* = aging_0.25；θ* 在跨负载场景的判定 = strict_win_over_fifo。
- **H3.2 判定：未通过**。

## 五、H3.3（验证性）

| 场景 | 指标 | 区间 | 严格预期 | 平局 | 反向 | 均值差 | 方向一致 | 全部严格 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | response_mean | ratio_0 → ratio_0.5 | 3 | 0 | 2 | -254.976 | False | False |
| v2_continuous_overload | response_mean | ratio_0.5 → ratio_1 | 5 | 0 | 0 | -157.150 | True | True |
| v2_continuous_overload | response_mean | ratio_1 → ratio_2 | 2 | 0 | 3 | 19.573 | False | False |
| v2_continuous_overload | response_mean | ratio_2 → ratio_4 | 4 | 0 | 1 | 9.396 | False | False |
| v2_continuous_overload | response_mean | ratio_4 → ratio_inf | 5 | 0 | 0 | -56.412 | True | True |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_0 → ratio_0.5 | 3 | 0 | 2 | -1028.000 | False | False |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_0.5 → ratio_1 | 0 | 0 | 5 | -337.600 | False | False |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_1 → ratio_2 | 5 | 0 | 0 | 174.600 | True | True |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_2 → ratio_4 | 3 | 0 | 2 | 125.600 | False | False |
| v2_continuous_overload | long_p99_queue_wait_ms | ratio_4 → ratio_inf | 5 | 0 | 0 | 1734.000 | True | True |
| v2_continuous_long_heavy | response_mean | ratio_0 → ratio_0.5 | 3 | 0 | 0 | -140.711 | True | True |
| v2_continuous_long_heavy | response_mean | ratio_0.5 → ratio_1 | 3 | 0 | 0 | -3.133 | True | True |
| v2_continuous_long_heavy | response_mean | ratio_1 → ratio_2 | 1 | 0 | 2 | 4.770 | False | False |
| v2_continuous_long_heavy | response_mean | ratio_2 → ratio_4 | 2 | 0 | 1 | -25.308 | False | False |
| v2_continuous_long_heavy | response_mean | ratio_4 → ratio_inf | 2 | 0 | 1 | -35.728 | False | False |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_0 → ratio_0.5 | 1 | 0 | 2 | -364.667 | False | False |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_0.5 → ratio_1 | 0 | 1 | 2 | -15.667 | False | False |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_1 → ratio_2 | 0 | 1 | 2 | -21.000 | False | False |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_2 → ratio_4 | 3 | 0 | 0 | 88.667 | True | True |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | ratio_4 → ratio_inf | 3 | 0 | 0 | 2567.667 | True | True |

- 主场景 response_mean 单调：False；主场景 long_p99 单调：False。
- 主场景 strict_win 的 k：['ratio_1', 'ratio_2']；两个场景同时 strict_win 的 k：无。
- **H3.3 判定：未通过**。

## 六、H3.4（验证性）

- `v2_continuous_overload` `ratio_0` vs `hrrn`：比较 130 个值、不一致 90 处。
- `v2_continuous_overload` `ratio_inf` vs `shortest`：比较 130 个值、不一致 89 处。
- `v2_continuous_long_heavy` `ratio_0` vs `hrrn`：比较 78 个值、不一致 51 处。
- `v2_continuous_long_heavy` `ratio_inf` vs `shortest`：比较 78 个值、不一致 52 处。
- **H3.4 判定：未通过**。

## 七、H3.5（验证性）

| 场景 | 指标 | 区间 | 严格预期 | 平局 | 反向 | 均值差 | 方向一致 | 全部严格 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | overtake_pairs | ratio_0 → ratio_0.5 | 2 | 0 | 3 | -219.800 | False | False |
| v2_continuous_overload | overtake_pairs | ratio_0.5 → ratio_1 | 2 | 0 | 3 | -100.600 | False | False |
| v2_continuous_overload | overtake_pairs | ratio_1 → ratio_2 | 5 | 0 | 0 | 224.200 | True | True |
| v2_continuous_overload | overtake_pairs | ratio_2 → ratio_4 | 4 | 0 | 1 | 295.800 | False | False |
| v2_continuous_overload | overtake_pairs | ratio_4 → ratio_inf | 5 | 0 | 0 | 1819.800 | True | True |
| v2_continuous_overload | overtaken_requests | ratio_0 → ratio_0.5 | 2 | 0 | 3 | -0.200 | False | False |
| v2_continuous_overload | overtaken_requests | ratio_0.5 → ratio_1 | 0 | 1 | 4 | -2.000 | False | False |
| v2_continuous_overload | overtaken_requests | ratio_1 → ratio_2 | 0 | 1 | 4 | -2.200 | False | False |
| v2_continuous_overload | overtaken_requests | ratio_2 → ratio_4 | 1 | 3 | 1 | 0.000 | False | False |
| v2_continuous_overload | overtaken_requests | ratio_4 → ratio_inf | 1 | 0 | 4 | -11.000 | False | False |
| v2_continuous_overload | max_overtaken | ratio_0 → ratio_0.5 | 2 | 2 | 1 | -4.800 | False | False |
| v2_continuous_overload | max_overtaken | ratio_0.5 → ratio_1 | 2 | 1 | 2 | -3.800 | False | False |
| v2_continuous_overload | max_overtaken | ratio_1 → ratio_2 | 3 | 0 | 2 | 1.600 | False | False |
| v2_continuous_overload | max_overtaken | ratio_2 → ratio_4 | 3 | 1 | 1 | 8.000 | False | False |
| v2_continuous_overload | max_overtaken | ratio_4 → ratio_inf | 5 | 0 | 0 | 88.600 | True | True |
| v2_continuous_long_heavy | overtake_pairs | ratio_0 → ratio_0.5 | 1 | 0 | 2 | -126.333 | False | False |
| v2_continuous_long_heavy | overtake_pairs | ratio_0.5 → ratio_1 | 3 | 0 | 0 | 46.000 | True | True |
| v2_continuous_long_heavy | overtake_pairs | ratio_1 → ratio_2 | 3 | 0 | 0 | 104.000 | True | True |
| v2_continuous_long_heavy | overtake_pairs | ratio_2 → ratio_4 | 3 | 0 | 0 | 522.000 | True | True |
| v2_continuous_long_heavy | overtake_pairs | ratio_4 → ratio_inf | 3 | 0 | 0 | 1392.000 | True | True |
| v2_continuous_long_heavy | overtaken_requests | ratio_0 → ratio_0.5 | 2 | 0 | 1 | -3.000 | False | False |
| v2_continuous_long_heavy | overtaken_requests | ratio_0.5 → ratio_1 | 2 | 0 | 1 | 3.000 | False | False |
| v2_continuous_long_heavy | overtaken_requests | ratio_1 → ratio_2 | 2 | 1 | 0 | 4.333 | True | False |
| v2_continuous_long_heavy | overtaken_requests | ratio_2 → ratio_4 | 0 | 0 | 3 | -11.333 | False | False |
| v2_continuous_long_heavy | overtaken_requests | ratio_4 → ratio_inf | 0 | 0 | 3 | -17.333 | False | False |
| v2_continuous_long_heavy | max_overtaken | ratio_0 → ratio_0.5 | 0 | 1 | 2 | -4.333 | False | False |
| v2_continuous_long_heavy | max_overtaken | ratio_0.5 → ratio_1 | 1 | 2 | 0 | 0.333 | True | False |
| v2_continuous_long_heavy | max_overtaken | ratio_1 → ratio_2 | 1 | 0 | 2 | 1.667 | False | False |
| v2_continuous_long_heavy | max_overtaken | ratio_2 → ratio_4 | 3 | 0 | 0 | 11.667 | True | True |
| v2_continuous_long_heavy | max_overtaken | ratio_4 → ratio_inf | 3 | 0 | 0 | 89.000 | True | True |

- **H3.5 判定：未通过**。

## 八、判定汇总

| 假设 | 判定 |
| --- | --- |
| H3.1 | 未通过 |
| H3.2 | 未通过 |
| H3.3 | 未通过 |
| H3.4 | 未通过 |
| H3.5 | 未通过 |

