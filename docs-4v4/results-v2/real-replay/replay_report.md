# E5 真实服务时间重放（离线）

- 真实运行目录：`docs-4v4\results-v2\real`；重放容量 C=1；标定方式 `loocv`
- 服务实现：['steady_mechanism/batched', 'steady_mechanism/bounded_fifo', 'overload_policies/bounded_fifo', 'overload_policies/bounded_hrrn', 'overload_policies/bounded_aging_shortest']

## 噪声底噪（同一策略跨服务实现）

`all` 用全部服务实现；`src_capacity=N` 只用实测并发上限同为 N 的实现，
避免把并发上限不同造成的系统性服务时间差异算进纯噪声。

| 口径 | 策略 | 指标 | 实现数 | min | max | 极差 | 极差% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all | fifo | response_mean | 5 | 26495.747 | 29541.772 | 3046.025 | 10.989 |
| all | fifo | response_p95 | 5 | 45000.327 | 57735.454 | 12735.127 | 25.171 |
| all | fifo | queue_mean | 5 | 18475.072 | 21400.022 | 2924.95 | 14.889 |
| all | fifo | long_p99_queue_wait_ms | 5 | 37680.53 | 51271.14 | 13590.61 | 30.863 |
| all | fifo | jain_slowdown | 5 | 0.282 | 0.364 | 0.082 | 26.25 |
| all | hrrn_sliding | response_mean | 5 | 25343.447 | 28150.722 | 2807.275 | 10.628 |
| all | hrrn_sliding | response_p95 | 5 | 45000.327 | 57735.454 | 12735.127 | 25.171 |
| all | hrrn_sliding | queue_mean | 5 | 17322.772 | 20008.972 | 2686.2 | 14.645 |
| all | hrrn_sliding | long_p99_queue_wait_ms | 5 | 37680.53 | 51271.14 | 13590.61 | 30.863 |
| all | hrrn_sliding | jain_slowdown | 5 | 0.427 | 0.479 | 0.052 | 11.611 |
| all | hrrn_calibrated | response_mean | 5 | 23616.472 | 27037.447 | 3420.975 | 13.543 |
| all | hrrn_calibrated | response_p95 | 5 | 45000.327 | 57735.454 | 12735.127 | 25.171 |
| all | hrrn_calibrated | queue_mean | 5 | 15595.797 | 18895.697 | 3299.9 | 19.2 |
| all | hrrn_calibrated | long_p99_queue_wait_ms | 5 | 37680.53 | 51271.14 | 13590.61 | 30.863 |
| all | hrrn_calibrated | jain_slowdown | 5 | 0.594 | 0.652 | 0.059 | 9.505 |
| all | shortest_sliding | response_mean | 5 | 24795.622 | 27288.889 | 2493.267 | 9.535 |
| all | shortest_sliding | response_p95 | 5 | 51649.589 | 123033.691 | 71384.102 | 77.717 |
| all | shortest_sliding | queue_mean | 5 | 16777.647 | 19110.614 | 2332.967 | 12.906 |
| all | shortest_sliding | long_p99_queue_wait_ms | 5 | 104017.565 | 133783.711 | 29766.146 | 24.539 |
| all | shortest_sliding | jain_slowdown | 5 | 0.248 | 0.517 | 0.269 | 72.821 |
| src_capacity=1 | fifo | response_mean | 3 | 26495.747 | 28016.414 | 1520.667 | 5.602 |
| src_capacity=1 | fifo | response_p95 | 3 | 45000.327 | 50246.454 | 5246.127 | 11.049 |
| src_capacity=1 | fifo | queue_mean | 3 | 18475.072 | 20011.339 | 1536.267 | 8.03 |
| src_capacity=1 | fifo | long_p99_queue_wait_ms | 3 | 37680.53 | 43705.657 | 6025.127 | 14.746 |
| src_capacity=1 | fifo | jain_slowdown | 3 | 0.286 | 0.364 | 0.078 | 23.962 |
| src_capacity=1 | hrrn_sliding | response_mean | 3 | 25343.447 | 26722.239 | 1378.792 | 5.333 |
| src_capacity=1 | hrrn_sliding | response_p95 | 3 | 45000.327 | 50246.454 | 5246.127 | 11.049 |
| src_capacity=1 | hrrn_sliding | queue_mean | 3 | 17322.772 | 18717.164 | 1394.392 | 7.817 |
| src_capacity=1 | hrrn_sliding | long_p99_queue_wait_ms | 3 | 37680.53 | 43705.657 | 6025.127 | 14.746 |
| src_capacity=1 | hrrn_sliding | jain_slowdown | 3 | 0.427 | 0.451 | 0.024 | 5.41 |
| src_capacity=1 | hrrn_calibrated | response_mean | 3 | 23616.472 | 25637.839 | 2021.367 | 8.215 |
| src_capacity=1 | hrrn_calibrated | response_p95 | 3 | 45000.327 | 50246.454 | 5246.127 | 11.049 |
| src_capacity=1 | hrrn_calibrated | queue_mean | 3 | 15595.797 | 17632.764 | 2036.967 | 12.277 |
| src_capacity=1 | hrrn_calibrated | long_p99_queue_wait_ms | 3 | 37680.53 | 43705.657 | 6025.127 | 14.746 |
| src_capacity=1 | hrrn_calibrated | jain_slowdown | 3 | 0.594 | 0.652 | 0.059 | 9.52 |
| src_capacity=1 | shortest_sliding | response_mean | 3 | 24795.622 | 26549.222 | 1753.6 | 6.761 |
| src_capacity=1 | shortest_sliding | response_p95 | 3 | 51649.589 | 113668.691 | 62019.102 | 85.611 |
| src_capacity=1 | shortest_sliding | queue_mean | 3 | 16777.647 | 18528.547 | 1750.9 | 9.769 |
| src_capacity=1 | shortest_sliding | long_p99_queue_wait_ms | 3 | 104017.565 | 125157.584 | 21140.019 | 18.312 |
| src_capacity=1 | shortest_sliding | jain_slowdown | 3 | 0.248 | 0.507 | 0.259 | 74.176 |
| src_capacity=3 | fifo | response_mean | 2 | 27612.164 | 29541.772 | 1929.608 | 6.752 |
| src_capacity=3 | fifo | response_p95 | 2 | 52796.327 | 57735.454 | 4939.127 | 8.937 |
| src_capacity=3 | fifo | queue_mean | 2 | 19433.889 | 21400.022 | 1966.133 | 9.63 |
| src_capacity=3 | fifo | long_p99_queue_wait_ms | 2 | 46332.014 | 51271.14 | 4939.126 | 10.121 |
| src_capacity=3 | fifo | jain_slowdown | 2 | 0.282 | 0.294 | 0.011 | 3.924 |
| src_capacity=3 | hrrn_sliding | response_mean | 2 | 26364.539 | 28150.722 | 1786.183 | 6.553 |
| src_capacity=3 | hrrn_sliding | response_p95 | 2 | 52796.327 | 57735.454 | 4939.127 | 8.937 |
| src_capacity=3 | hrrn_sliding | queue_mean | 2 | 18186.264 | 20008.972 | 1822.708 | 9.544 |
| src_capacity=3 | hrrn_sliding | long_p99_queue_wait_ms | 2 | 46332.014 | 51271.14 | 4939.126 | 10.121 |
| src_capacity=3 | hrrn_sliding | jain_slowdown | 2 | 0.456 | 0.479 | 0.023 | 4.96 |
| src_capacity=3 | hrrn_calibrated | response_mean | 2 | 25439.964 | 27037.447 | 1597.483 | 6.088 |
| src_capacity=3 | hrrn_calibrated | response_p95 | 2 | 52796.327 | 57735.454 | 4939.127 | 8.937 |
| src_capacity=3 | hrrn_calibrated | queue_mean | 2 | 17261.689 | 18895.697 | 1634.008 | 9.038 |
| src_capacity=3 | hrrn_calibrated | long_p99_queue_wait_ms | 2 | 46332.014 | 51271.14 | 4939.126 | 10.121 |
| src_capacity=3 | hrrn_calibrated | jain_slowdown | 2 | 0.612 | 0.624 | 0.013 | 2.071 |
| src_capacity=3 | shortest_sliding | response_mean | 2 | 25649.672 | 27288.889 | 1639.217 | 6.193 |
| src_capacity=3 | shortest_sliding | response_p95 | 2 | 118890.565 | 123033.691 | 4143.126 | 3.425 |
| src_capacity=3 | shortest_sliding | queue_mean | 2 | 17507.922 | 19110.614 | 1602.692 | 8.753 |
| src_capacity=3 | shortest_sliding | long_p99_queue_wait_ms | 2 | 126375.584 | 133783.711 | 7408.127 | 5.695 |
| src_capacity=3 | shortest_sliding | jain_slowdown | 2 | 0.283 | 0.517 | 0.234 | 58.524 |

## 保真度（重放 vs 实测）

`batched` 调度器按批补位且有批次间隔，与重放器的“有空位立即补位”语义不同，
其固定顺序重放只作记录，不参与 H5.2 判定。

| 实现 | 调度器 | 模式 | 实测响应均值 | 重放响应均值 | 相对误差% | 实测越位对 | 重放越位对 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| steady_mechanism/batched | batched | fixed_order（不适用） | 12746.2 | 8178.275 | -35.838 | 3 | 0 |
| steady_mechanism/bounded_fifo | bounded | fixed_order | 8144.45 | 8141.75 | -0.033 | 0 | 0 |
| steady_mechanism/bounded_fifo | bounded | own_policy | 8144.45 | 8141.75 | -0.033 | 0 | 0 |
| overload_policies/bounded_fifo | bounded | fixed_order | 26994.95 | 26923.397 | -0.265 | 0 | 0 |
| overload_policies/bounded_fifo | bounded | own_policy | 26994.95 | 26923.397 | -0.265 | 0 | 0 |
| overload_policies/bounded_hrrn | bounded | fixed_order | 25413.6 | 25343.447 | -0.276 | 5 | 5 |
| overload_policies/bounded_hrrn | bounded | own_policy | 25413.6 | 25343.447 | -0.276 | 5 | 5 |
| overload_policies/bounded_aging_shortest | bounded | fixed_order | 28042.875 | 28016.414 | -0.094 | 0 | 0 |
| overload_policies/bounded_aging_shortest | bounded | own_policy | 28042.875 | 28016.414 | -0.094 | 0 | 0 |

## 配对效应的跨实现离散度

同一份服务实现内策略相对 FIFO 的差值，再跨实现看离散度；最后一列是满足
对应条件的实现数（分母为实现数）。

| 策略 | 实现数 | 均值差均值 | 均值差范围 | 均值比均值 | 均值比范围 | 严格胜出 | 均值达标 | P95 达标 | 长 P99 达标 | Jain 达标 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| oracle_shortest | 5 | -5044.17 | -5868.125 ~ -4298.55 | 0.818 | 0.787 ~ 0.84 | 0 | 5 | 0 | 0 | 5 |
| shortest_calibrated | 5 | -3807.34 | -5187.1 ~ -2921.225 | 0.863 | 0.815 ~ 0.891 | 0 | 5 | 0 | 0 | 5 |
| ratio_inf | 5 | -3807.34 | -5187.1 ~ -2921.225 | 0.863 | 0.815 ~ 0.891 | 0 | 5 | 0 | 0 | 5 |
| ratio_4 | 5 | -3022.8 | -3334.35 ~ -2675.775 | 0.891 | 0.881 ~ 0.899 | 0 | 5 | 0 | 3 | 5 |
| ratio_2 | 5 | -2759.78 | -3187.15 ~ -2090.575 | 0.901 | 0.886 ~ 0.924 | 5 | 5 | 5 | 5 | 5 |
| hrrn_calibrated | 5 | -2458.445 | -2879.275 ~ -2172.2 | 0.911 | 0.891 ~ 0.921 | 5 | 5 | 5 | 5 | 5 |
| ratio_0 | 5 | -2458.445 | -2879.275 ~ -2172.2 | 0.911 | 0.891 ~ 0.921 | 5 | 5 | 5 | 5 | 5 |
| ratio_0.5 | 5 | -2458.445 | -2879.275 ~ -2172.2 | 0.911 | 0.891 ~ 0.921 | 5 | 5 | 5 | 5 | 5 |
| ratio_1 | 5 | -2417.665 | -2763.65 ~ -2051.1 | 0.913 | 0.896 ~ 0.926 | 5 | 5 | 5 | 5 | 5 |
| shortest_sliding | 5 | -1568.075 | -3892.1 ~ 53.475 | 0.945 | 0.868 ~ 1.002 | 0 | 3 | 0 | 0 | 4 |
| hrrn_sliding | 5 | -1303.44 | -1432.05 ~ -1152.3 | 0.953 | 0.947 ~ 0.957 | 1 | 1 | 5 | 5 | 5 |
| aging_20 | 5 | -943.335 | -1532.75 ~ -500.4 | 0.966 | 0.948 ~ 0.981 | 0 | 1 | 5 | 5 | 4 |
| aging_1 | 5 | 0.0 | 0.0 ~ 0.0 | 1.0 | 1.0 ~ 1.0 | 0 | 0 | 5 | 5 | 5 |
| aging_5 | 5 | 0.0 | 0.0 ~ 0.0 | 1.0 | 1.0 ~ 1.0 | 0 | 0 | 5 | 5 | 5 |

## 策略相对 fifo（同一服务实现内配对）

| 实现 | 策略 | 响应均值差 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| steady_mechanism/batched | shortest_sliding | -323.275 | 0.9883 | 2.131 | 2.6093 | 0.2832 / 0.2823 | no_clean_win |
| steady_mechanism/batched | hrrn_sliding | -1247.625 | 0.9548 | 1.0 | 1.0 | 0.4793 / 0.2823 | no_clean_win |
| steady_mechanism/batched | shortest_calibrated | -3645.575 | 0.868 | 1.213 | 3.251 | 0.4573 / 0.2823 | mean_oriented_conditional_win |
| steady_mechanism/batched | hrrn_calibrated | -2172.2 | 0.9213 | 1.0 | 1.0 | 0.6244 / 0.2823 | strict_win_over_fifo |
| steady_mechanism/batched | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2823 / 0.2823 | no_clean_win |
| steady_mechanism/batched | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2823 / 0.2823 | no_clean_win |
| steady_mechanism/batched | aging_20 | -596.425 | 0.9784 | 1.0 | 1.0 | 0.2475 / 0.2823 | no_clean_win |
| steady_mechanism/batched | ratio_0 | -2172.2 | 0.9213 | 1.0 | 1.0 | 0.6244 / 0.2823 | strict_win_over_fifo |
| steady_mechanism/batched | ratio_0.5 | -2172.2 | 0.9213 | 1.0 | 1.0 | 0.6244 / 0.2823 | strict_win_over_fifo |
| steady_mechanism/batched | ratio_1 | -2051.1 | 0.9257 | 1.0 | 1.0 | 0.6264 / 0.2823 | strict_win_over_fifo |
| steady_mechanism/batched | ratio_2 | -2090.575 | 0.9243 | 1.0 | 1.0 | 0.608 / 0.2823 | strict_win_over_fifo |
| steady_mechanism/batched | ratio_4 | -2847.6 | 0.8969 | 1.1191 | 1.1695 | 0.5544 / 0.2823 | mean_oriented_conditional_win |
| steady_mechanism/batched | ratio_inf | -3645.575 | 0.868 | 1.213 | 3.251 | 0.4573 / 0.2823 | mean_oriented_conditional_win |
| steady_mechanism/batched | oracle_shortest | -5868.125 | 0.7875 | 1.3039 | 2.6785 | 0.498 / 0.2823 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | shortest_sliding | -3892.1 | 0.8683 | 2.2519 | 2.7276 | 0.5175 / 0.2936 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | hrrn_sliding | -1391.05 | 0.9529 | 1.0 | 1.0 | 0.4561 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | shortest_calibrated | -3800.725 | 0.8713 | 1.8577 | 3.5348 | 0.4714 / 0.2936 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | hrrn_calibrated | -2504.325 | 0.9152 | 1.0 | 1.0 | 0.6116 / 0.2936 | strict_win_over_fifo |
| steady_mechanism/bounded_fifo | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2936 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2936 / 0.2936 | no_clean_win |
| steady_mechanism/bounded_fifo | aging_20 | -1532.75 | 0.9481 | 1.0 | 1.0 | 0.2306 / 0.2936 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | ratio_0 | -2504.325 | 0.9152 | 1.0 | 1.0 | 0.6116 / 0.2936 | strict_win_over_fifo |
| steady_mechanism/bounded_fifo | ratio_0.5 | -2504.325 | 0.9152 | 1.0 | 1.0 | 0.6116 / 0.2936 | strict_win_over_fifo |
| steady_mechanism/bounded_fifo | ratio_1 | -2532.825 | 0.9143 | 1.0 | 1.0 | 0.6101 / 0.2936 | strict_win_over_fifo |
| steady_mechanism/bounded_fifo | ratio_2 | -3183.3 | 0.8922 | 1.0 | 1.0 | 0.6467 / 0.2936 | strict_win_over_fifo |
| steady_mechanism/bounded_fifo | ratio_4 | -3315.15 | 0.8878 | 1.1606 | 1.1416 | 0.6217 / 0.2936 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | ratio_inf | -3800.725 | 0.8713 | 1.8577 | 3.5348 | 0.4714 / 0.2936 | mean_oriented_conditional_win |
| steady_mechanism/bounded_fifo | oracle_shortest | -5119.475 | 0.8267 | 1.5261 | 3.6357 | 0.4844 / 0.2936 | mean_oriented_conditional_win |
| overload_policies/bounded_fifo | shortest_sliding | -2127.775 | 0.921 | 1.1022 | 2.38 | 0.5072 / 0.2857 | mean_oriented_conditional_win |
| overload_policies/bounded_fifo | hrrn_sliding | -1432.05 | 0.9468 | 1.0 | 1.0 | 0.4507 / 0.2857 | strict_win_over_fifo |
| overload_policies/bounded_fifo | shortest_calibrated | -2921.225 | 0.8915 | 1.5497 | 3.6636 | 0.449 / 0.2857 | mean_oriented_conditional_win |
| overload_policies/bounded_fifo | hrrn_calibrated | -2357.85 | 0.9124 | 1.0 | 1.0 | 0.5939 / 0.2857 | strict_win_over_fifo |
| overload_policies/bounded_fifo | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2857 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2857 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | aging_20 | -500.4 | 0.9814 | 1.0 | 1.0 | 0.2546 / 0.2857 | no_clean_win |
| overload_policies/bounded_fifo | ratio_0 | -2357.85 | 0.9124 | 1.0 | 1.0 | 0.5939 / 0.2857 | strict_win_over_fifo |
| overload_policies/bounded_fifo | ratio_0.5 | -2357.85 | 0.9124 | 1.0 | 1.0 | 0.5939 / 0.2857 | strict_win_over_fifo |
| overload_policies/bounded_fifo | ratio_1 | -2348.875 | 0.9128 | 1.0 | 1.0 | 0.5936 / 0.2857 | strict_win_over_fifo |
| overload_policies/bounded_fifo | ratio_2 | -2566.025 | 0.9047 | 1.0042 | 1.0 | 0.6506 / 0.2857 | strict_win_over_fifo |
| overload_policies/bounded_fifo | ratio_4 | -2941.125 | 0.8908 | 1.2671 | 1.147 | 0.5973 / 0.2857 | mean_oriented_conditional_win |
| overload_policies/bounded_fifo | ratio_inf | -2921.225 | 0.8915 | 1.5497 | 3.6636 | 0.449 / 0.2857 | mean_oriented_conditional_win |
| overload_policies/bounded_fifo | oracle_shortest | -4298.55 | 0.8403 | 1.4124 | 2.3985 | 0.5649 / 0.2857 | mean_oriented_conditional_win |
| overload_policies/bounded_hrrn | shortest_sliding | 53.475 | 1.002 | 1.1478 | 3.0386 | 0.2906 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | hrrn_sliding | -1152.3 | 0.9565 | 1.0 | 1.0 | 0.4478 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | shortest_calibrated | -3482.075 | 0.8686 | 1.7142 | 3.4952 | 0.4764 / 0.3306 | mean_oriented_conditional_win |
| overload_policies/bounded_hrrn | hrrn_calibrated | -2879.275 | 0.8913 | 1.0 | 1.0 | 0.6525 / 0.3306 | strict_win_over_fifo |
| overload_policies/bounded_hrrn | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3306 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3306 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | aging_20 | -1170.7 | 0.9558 | 1.0 | 1.0 | 0.2862 / 0.3306 | no_clean_win |
| overload_policies/bounded_hrrn | ratio_0 | -2879.275 | 0.8913 | 1.0 | 1.0 | 0.6525 / 0.3306 | strict_win_over_fifo |
| overload_policies/bounded_hrrn | ratio_0.5 | -2879.275 | 0.8913 | 1.0 | 1.0 | 0.6525 / 0.3306 | strict_win_over_fifo |
| overload_policies/bounded_hrrn | ratio_1 | -2763.65 | 0.8957 | 1.0 | 1.0 | 0.6554 / 0.3306 | strict_win_over_fifo |
| overload_policies/bounded_hrrn | ratio_2 | -2771.85 | 0.8954 | 1.0 | 1.0 | 0.6493 / 0.3306 | strict_win_over_fifo |
| overload_policies/bounded_hrrn | ratio_4 | -2675.775 | 0.899 | 1.2674 | 1.2277 | 0.635 / 0.3306 | mean_oriented_conditional_win |
| overload_policies/bounded_hrrn | ratio_inf | -3482.075 | 0.8686 | 1.7142 | 3.4952 | 0.4764 / 0.3306 | mean_oriented_conditional_win |
| overload_policies/bounded_hrrn | oracle_shortest | -4601.9 | 0.8263 | 2.1199 | 3.0781 | 0.4994 / 0.3306 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | shortest_sliding | -1550.7 | 0.9447 | 2.2622 | 3.1094 | 0.2485 / 0.364 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | hrrn_sliding | -1294.175 | 0.9538 | 1.0 | 1.0 | 0.4268 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | shortest_calibrated | -5187.1 | 0.8149 | 1.0819 | 4.1605 | 0.488 / 0.364 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | hrrn_calibrated | -2378.575 | 0.9151 | 1.0 | 1.0 | 0.6002 / 0.364 | strict_win_over_fifo |
| overload_policies/bounded_aging_shortest | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.364 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.364 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | aging_20 | -916.4 | 0.9673 | 1.0 | 1.0 | 0.3413 / 0.364 | no_clean_win |
| overload_policies/bounded_aging_shortest | ratio_0 | -2378.575 | 0.9151 | 1.0 | 1.0 | 0.6002 / 0.364 | strict_win_over_fifo |
| overload_policies/bounded_aging_shortest | ratio_0.5 | -2378.575 | 0.9151 | 1.0 | 1.0 | 0.6002 / 0.364 | strict_win_over_fifo |
| overload_policies/bounded_aging_shortest | ratio_1 | -2391.875 | 0.9146 | 1.0 | 1.0 | 0.5988 / 0.364 | strict_win_over_fifo |
| overload_policies/bounded_aging_shortest | ratio_2 | -3187.15 | 0.8862 | 1.0 | 1.0 | 0.6676 / 0.364 | strict_win_over_fifo |
| overload_policies/bounded_aging_shortest | ratio_4 | -3334.35 | 0.881 | 1.2182 | 1.5628 | 0.5818 / 0.364 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | ratio_inf | -5187.1 | 0.8149 | 1.0819 | 4.1605 | 0.488 / 0.364 | mean_oriented_conditional_win |
| overload_policies/bounded_aging_shortest | oracle_shortest | -5332.8 | 0.8097 | 1.4376 | 4.1605 | 0.4808 / 0.364 | mean_oriented_conditional_win |

## H5 判定

- H5.1_noise_floor_ge_2pct: True
- H5.2_fixed_order_fidelity_le_2pct: True
- H5.3_hrrn_mean_gain_all_realizations: False
- H5.4_hrrn_tail_and_fairness_all_realizations: True
- H5.5_ratio_k_strict_win_all_realizations: ['ratio_0', 'ratio_0.5', 'ratio_1', 'ratio_2']
- H5.5_aging5_identical_to_fifo: True
- H5.2 未纳入的实现（非 bounded 调度器）：['steady_mechanism/batched']

