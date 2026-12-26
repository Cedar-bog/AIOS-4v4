# E6 档位信息消融（离线）

- 真实运行目录：`docs-4v4\results-v2\real`；重放容量 C=1；标定方式 `loocv`
- 服务实现：['steady_mechanism/batched', 'steady_mechanism/bounded_fifo', 'overload_policies/bounded_fifo', 'overload_policies/bounded_hrrn', 'overload_policies/bounded_aging_shortest']
- `masked` 把交给估计器的 `max_new_tokens` 替换成众数档位 {'steady_mechanism/batched': 1600, 'steady_mechanism/bounded_fifo': 1600, 'overload_policies/bounded_fifo': 1600, 'overload_policies/bounded_hrrn': 1600, 'overload_policies/bounded_aging_shortest': 1600}；到达时刻、实测服务时间、选择规则、标定系数均不变

## 预测误差（hrrn_calibrated）

| 实现 | 信息水平 | 预测 MAE | 服务均值 | MAE/服务均值 |
| --- | --- | --- | --- | --- |
| steady_mechanism/batched | full | 1186.55 | 8178.275 | 0.1451 |
| steady_mechanism/batched | masked | 3026.265 | 8178.275 | 0.37 |
| steady_mechanism/bounded_fifo | full | 708.217 | 8141.75 | 0.087 |
| steady_mechanism/bounded_fifo | masked | 2696.233 | 8141.75 | 0.3312 |
| overload_policies/bounded_fifo | full | 1250.132 | 8017.975 | 0.1559 |
| overload_policies/bounded_fifo | masked | 2798.093 | 8017.975 | 0.349 |
| overload_policies/bounded_hrrn | full | 1163.732 | 8020.675 | 0.1451 |
| overload_policies/bounded_hrrn | masked | 2932.419 | 8020.675 | 0.3656 |
| overload_policies/bounded_aging_shortest | full | 916.767 | 8005.075 | 0.1145 |
| overload_policies/bounded_aging_shortest | masked | 2735.067 | 8005.075 | 0.3417 |

## 配对效应的跨实现离散度（按信息水平）

| 信息水平 | 策略 | 实现数 | 均值比均值 | 均值比范围 | 严格胜出 | 均值达标 | P95 达标 | 长 P99 达标 | Jain 达标 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| full | shortest_sliding | 5 | 0.945 | 0.868 ~ 1.002 | 0 | 3 | 0 | 0 | 4 |
| full | hrrn_sliding | 5 | 0.953 | 0.947 ~ 0.957 | 1 | 1 | 5 | 5 | 5 |
| full | shortest_calibrated | 5 | 0.863 | 0.815 ~ 0.891 | 0 | 5 | 0 | 0 | 5 |
| full | hrrn_calibrated | 5 | 0.911 | 0.891 ~ 0.921 | 5 | 5 | 5 | 5 | 5 |
| full | ratio_2 | 5 | 0.901 | 0.886 ~ 0.924 | 5 | 5 | 5 | 5 | 5 |
| full | oracle_shortest | 5 | 0.818 | 0.787 ~ 0.84 | 0 | 5 | 0 | 0 | 5 |
| masked | shortest_sliding | 5 | 0.99 | 0.935 ~ 1.034 | 0 | 2 | 0 | 0 | 3 |
| masked | hrrn_sliding | 5 | 1.009 | 1.005 ~ 1.012 | 0 | 0 | 5 | 5 | 5 |
| masked | shortest_calibrated | 5 | 0.947 | 0.856 ~ 1.002 | 0 | 2 | 0 | 0 | 2 |
| masked | hrrn_calibrated | 5 | 1.0 | 0.999 ~ 1.0 | 0 | 0 | 5 | 5 | 5 |
| masked | ratio_2 | 5 | 0.982 | 0.966 ~ 0.994 | 0 | 0 | 5 | 5 | 5 |
| masked | oracle_shortest | 5 | 0.818 | 0.787 ~ 0.84 | 0 | 5 | 0 | 0 | 5 |

## 屏蔽档位后相对 fifo 的配对结果

| 实现 | 策略 | 响应均值差 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| steady_mechanism/batched | shortest_sliding | 222.775 | 1.0081 | 2.131 | 2.6093 | 0.2915 / 0.2823 | no_clean_win |
| steady_mechanism/batched | hrrn_sliding | 128.15 | 1.0046 | 1.0 | 1.0 | 0.283 / 0.2823 | no_clean_win |
| steady_mechanism/batched | shortest_calibrated | -1945.6 | 0.9295 | 1.213 | 3.251 | 0.336 / 0.2823 | mean_oriented_conditional_win |
| steady_mechanism/batched | hrrn_calibrated | -33.575 | 0.9988 | 1.0 | 1.0 | 0.2818 / 0.2823 | no_clean_win |
| steady_mechanism/batched | ratio_2 | -181.625 | 0.9934 | 1.0 | 1.0 | 0.2511 / 0.2823 | no_clean_win |
| steady_mechanism/batched | oracle_shortest | -5868.125 | 0.7875 | 1.3039 | 2.6785 | 0.498 / 0.2823 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | shortest_sliding | -1909.6 | 0.9354 | 2.2519 | 2.7276 | 0.3325 / 0.2936 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | hrrn_sliding | 366.075 | 1.0124 | 1.0 | 1.0 | 0.2694 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | shortest_calibrated | -1356.95 | 0.9541 | 1.8577 | 3.5348 | 0.1936 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | hrrn_calibrated | 0.0 | 1.0 | 1.0 | 1.0 | 0.2936 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | ratio_2 | -630.4 | 0.9787 | 1.0 | 1.0 | 0.2691 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | oracle_shortest | -5119.475 | 0.8267 | 1.5261 | 3.6357 | 0.4844 / 0.2936 | mean_oriented_conditional_win |
| overload_policies/bounded_fifo | shortest_sliding | 914.475 | 1.034 | 1.1022 | 2.38 | 0.2572 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | hrrn_sliding | 300.775 | 1.0112 | 1.0 | 1.0 | 0.2849 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | shortest_calibrated | 45.575 | 1.0017 | 1.5497 | 3.6636 | 0.166 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | hrrn_calibrated | 0.0 | 1.0 | 1.0 | 1.0 | 0.2857 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | ratio_2 | -160.25 | 0.994 | 1.0 | 1.0 | 0.2665 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | oracle_shortest | -4298.55 | 0.8403 | 1.4124 | 2.3985 | 0.5649 / 0.2857 | mean_oriented_conditional_win |
| overload_policies/bounded_hrrn | shortest_sliding | 745.6 | 1.0281 | 1.1929 | 3.0386 | 0.2803 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | hrrn_sliding | 185.2 | 1.007 | 1.0 | 1.0 | 0.3266 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | shortest_calibrated | -227.85 | 0.9914 | 1.6917 | 3.4952 | 0.179 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | hrrn_calibrated | 0.0 | 1.0 | 1.0 | 1.0 | 0.3306 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | ratio_2 | -594.15 | 0.9776 | 1.0 | 1.0 | 0.3024 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | oracle_shortest | -4601.9 | 0.8263 | 2.1199 | 3.0781 | 0.4994 / 0.3306 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | shortest_sliding | -1565.15 | 0.9441 | 2.2622 | 3.1094 | 0.2571 / 0.364 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | hrrn_sliding | 244.575 | 1.0087 | 1.0 | 1.015 | 0.3515 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | shortest_calibrated | -4037.575 | 0.8559 | 1.4376 | 4.1605 | 0.3195 / 0.364 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | hrrn_calibrated | 11.725 | 1.0004 | 1.0 | 1.015 | 0.364 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | ratio_2 | -963.325 | 0.9656 | 1.0 | 1.015 | 0.3341 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | oracle_shortest | -5332.8 | 0.8097 | 1.4376 | 4.1605 | 0.4808 / 0.364 | mean_oriented_conditional_win |

## H6 判定

- H6.1_masked_mae_ge_0.35x_service_mean: False
- H6.2_masked_ratio_in_band_and_no_strict_win: False
- H6.3_tier_independent_policies_unchanged: False
- H6.4_full_matches_e5: True

### 判定明细（不改阈值，只拆开报告）

- H6.1：屏蔽档位后 `hrrn_calibrated` 的 MAE/服务均值 最小值 = 0.3312，预注册阈值 0.35。
- H6.2：均值比全部落在 [0.97, 1.03] 内 = False；无严格胜出 = True。
- H6.3：按预注册口径比较全部指标时不一致项共 10 个，其中调度结果量不一致 0 个（补充检查：调度结果量逐位相同 = True）。
- H6.4：逐位比对的（实现 × 策略）条目数 35，不一致 0 个。
- H6.3 不一致项：['steady_mechanism/batched/fifo/pred_mae', 'steady_mechanism/batched/fifo/pred_bias', 'steady_mechanism/bounded_fifo/fifo/pred_mae', 'steady_mechanism/bounded_fifo/fifo/pred_bias', 'overload_policies/bounded_fifo/fifo/pred_mae', 'overload_policies/bounded_fifo/fifo/pred_bias', 'overload_policies/bounded_hrrn/fifo/pred_mae', 'overload_policies/bounded_hrrn/fifo/pred_bias', 'overload_policies/bounded_aging_shortest/fifo/pred_mae', 'overload_policies/bounded_aging_shortest/fifo/pred_bias']

