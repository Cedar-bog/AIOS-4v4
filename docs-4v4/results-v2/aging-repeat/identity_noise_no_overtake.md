# E3b 补充诊断（修正版）：剔除作废越位列后的恒等对噪声下限

**事后修正，未预注册**；脚本 `benchmark/diagnostics_identity_noise_no_overtake.py`。
只读 E3 归档，不发起任何运行，不修改 `identity_noise.{json,md}`。

修正原因：补充诊断 F 确认 E3 / E3b 归档的以下三列由有缺陷的派发重建（口径 R）产生，已整体作废：

- `overtake_pairs`（已剔除）
- `overtaken_requests`（已剔除）
- `max_overtaken`（已剔除）

指标数 23 → **20**；恒等比较值 460 → **400**。

## 一、逐（场景, 比较, 种子）

| 场景 | 比较 | 种子 | 决策恒等 | 不同列/总列 | 超出噪声带 | 最大 |Δ| (指标) | response_mean Δ | queue_max Δ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | ratio_0 vs hrrn | 0 | 是 | 15/20 | 1 | -282.000 (queue_max) | 52.983 | -282.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 1 | 是 | 15/20 | 12 | -1374.000 (queue_max) | -757.822 | -1374.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 2 | 是 | 15/20 | 5 | -953.000 (queue_max) | -393.400 | -953.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 3 | 是 | 15/20 | 14 | 5953.000 (queue_max) | 1668.606 | 5953.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 4 | 是 | 15/20 | 5 | -766.000 (queue_p95) | -445.339 | -641.0 |
| v2_continuous_overload | ratio_inf vs shortest | 0 | 是 | 15/20 | 0 | -751.000 (response_p95) | -248.839 | -703.0 |
| v2_continuous_overload | ratio_inf vs shortest | 1 | 是 | 15/20 | 4 | -1015.000 (total_completion_ms) | -458.356 | -547.0 |
| v2_continuous_overload | ratio_inf vs shortest | 2 | 是 | 14/20 | 0 | -343.000 (response_p95) | 18.572 | 62.0 |
| v2_continuous_overload | ratio_inf vs shortest | 3 | 是 | 15/20 | 5 | 1234.000 (total_completion_ms) | 352.678 | 875.0 |
| v2_continuous_overload | ratio_inf vs shortest | 4 | 是 | 15/20 | 1 | -813.000 (long_p99_queue_wait_ms) | -271.383 | -735.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 0 | 否 | 15/20 | 4 | -656.000 (queue_max) | 107.866 | -656.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 1 | 是 | 15/20 | 7 | -1250.000 (total_completion_ms) | -578.611 | -797.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 2 | 是 | 15/20 | 0 | -202.000 (response_p95) | -5.406 | -32.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 3 | 是 | 12/20 | 0 | -110.000 (response_p95) | -13.911 | 0.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 4 | 是 | 15/20 | 2 | -781.000 (long_p99_queue_wait_ms) | -297.028 | -718.0 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 0 | 是 | 13/20 | 0 | -47.000 (response_p99) | -3.272 | 0.0 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 1 | 是 | 15/20 | 2 | 953.000 (response_p99) | 351.139 | 813.0 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 2 | 是 | 15/20 | 0 | 172.000 (queue_max) | 18.811 | 172.0 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 0 | 是 | 14/20 | 0 | 391.000 (response_p95) | 40.550 | -48.0 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 1 | 是 | 15/20 | 0 | -16.000 (queue_p95) | -2.722 | -1.0 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 2 | 是 | 15/20 | 0 | -234.000 (response_p95) | -4.844 | 31.0 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 0 | 否 | 15/20 | 0 | 281.000 (response_p95) | 31.789 | -204.0 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 1 | 否 | 15/20 | 0 | -266.000 (queue_p95) | -22.150 | -219.0 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 2 | 否 | 15/20 | 0 | -125.000 (queue_p95) | -22.822 | 16.0 |

- 决策恒等的比较 20 / 24 个；其中「不同列 = 0」的比较 0 个。
- 每比较「不同列数」取值范围 12–15（仅决策恒等的比较：12–15）。

## 二、I(m) 与 N(m)（剔除越位列后）

| 指标 | I(m) | 中位 |Δ| | 超出 N(m) 的比较数 | 取最大值处 | N(m) | I(m) > N(m) |
| --- | --- | --- | --- | --- | --- | --- |
| response_mean | 1668.6060 | 271.3830 | 6 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 359.7660 | 是 |
| response_p50 | 781.0000 | 188.0000 | 6 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed1 | 313.0000 | 是 |
| response_p95 | 5734.0000 | 515.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1015.0000 | 是 |
| response_p99 | 5906.0000 | 250.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1062.0000 | 是 |
| queue_mean | 1412.7450 | 263.4890 | 8 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 313.5220 | 是 |
| queue_p95 | 5922.0000 | 439.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1016.0000 | 是 |
| queue_max | 5953.0000 | 641.0000 | 4 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 813.0000 | 是 |
| long_p99_queue_wait_ms | 5953.0000 | 641.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 984.0000 | 是 |
| jain_slowdown | 0.2994 | 0.0356 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 0.0758 | 是 |
| jain_response | 0.2896 | 0.0111 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 0.0889 | 是 |
| goodput_rps | 16.4350 | 1.7300 | 4 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 5.1640 | 是 |
| total_completion_ms | 5594.0000 | 437.0000 | 4 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1109.0000 | 是 |
| peak_concurrency | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| pred_mae | 321.9860 | 16.2410 | 9 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 18.1660 | 是 |
| pred_bias | 174.4770 | 2.5260 | 3 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 7.1910 | 是 |
| pred_spearman | 0.0875 | 0.0151 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed4 | 0.0488 | 是 |
| delivered | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| requests | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| notify_missing | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| notify_duplicate | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |

- 决策恒等的比较值共 400 个，其中 **58 个**（14.5%）超出 E3b-2 噪声带；`I(m) > N(m)` 的指标 **15 / 20** 个。

