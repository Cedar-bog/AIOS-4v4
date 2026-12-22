# E5 真实服务时间重放（离线）

- 真实运行目录：`docs-4v4\results-v2\real-v3`；重放容量 C=1；标定方式 `frozen`
- 服务实现：['seed0/fifo', 'seed0/hrrn_sliding', 'seed0/hrrn_calibrated', 'seed0/shortest_calibrated']

## 噪声底噪（同一策略跨服务实现）

`all` 用全部服务实现；`src_capacity=N` 只用实测并发上限同为 N 的实现，
避免把并发上限不同造成的系统性服务时间差异算进纯噪声。

| 口径 | 策略 | 指标 | 实现数 | min | max | 极差 | 极差% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| all | fifo | response_mean | 4 | 29570.131 | 45139.215 | 15569.084 | 42.131 |
| all | fifo | response_p95 | 4 | 62174.803 | 91897.293 | 29722.49 | 39.639 |
| all | fifo | queue_mean | 4 | 22107.244 | 37288.627 | 15181.383 | 51.782 |
| all | fifo | long_p99_queue_wait_ms | 4 | 55387.532 | 86971.021 | 31583.489 | 45.629 |
| all | fifo | jain_slowdown | 4 | 0.296 | 0.362 | 0.066 | 19.997 |
| all | hrrn_sliding | response_mean | 4 | 26306.606 | 39266.902 | 12960.296 | 40.166 |
| all | hrrn_sliding | response_p95 | 4 | 60540.73 | 90060.22 | 29519.49 | 40.164 |
| all | hrrn_sliding | queue_mean | 4 | 18843.719 | 31416.315 | 12572.596 | 51.044 |
| all | hrrn_sliding | long_p99_queue_wait_ms | 4 | 66117.517 | 97923.021 | 31805.504 | 40.337 |
| all | hrrn_sliding | jain_slowdown | 4 | 0.427 | 0.525 | 0.098 | 20.819 |
| all | hrrn_calibrated | response_mean | 4 | 25238.506 | 37838.79 | 12600.284 | 40.526 |
| all | hrrn_calibrated | response_p95 | 4 | 61070.977 | 90060.22 | 28989.243 | 39.371 |
| all | hrrn_calibrated | queue_mean | 4 | 17775.619 | 29988.202 | 12212.583 | 52.066 |
| all | hrrn_calibrated | long_p99_queue_wait_ms | 4 | 57262.532 | 88548.021 | 31285.489 | 42.112 |
| all | hrrn_calibrated | jain_slowdown | 4 | 0.685 | 0.775 | 0.09 | 12.238 |
| all | shortest_sliding | response_mean | 4 | 24335.344 | 37763.29 | 13427.946 | 43.878 |
| all | shortest_sliding | response_p95 | 4 | 100126.305 | 117480.007 | 17353.702 | 15.735 |
| all | shortest_sliding | queue_mean | 4 | 16872.456 | 29912.702 | 13040.246 | 56.778 |
| all | shortest_sliding | long_p99_queue_wait_ms | 4 | 104878.309 | 275815.063 | 170936.754 | 97.327 |
| all | shortest_sliding | jain_slowdown | 4 | 0.271 | 0.526 | 0.255 | 56.809 |
| src_capacity=1 | fifo | response_mean | 4 | 29570.131 | 45139.215 | 15569.084 | 42.131 |
| src_capacity=1 | fifo | response_p95 | 4 | 62174.803 | 91897.293 | 29722.49 | 39.639 |
| src_capacity=1 | fifo | queue_mean | 4 | 22107.244 | 37288.627 | 15181.383 | 51.782 |
| src_capacity=1 | fifo | long_p99_queue_wait_ms | 4 | 55387.532 | 86971.021 | 31583.489 | 45.629 |
| src_capacity=1 | fifo | jain_slowdown | 4 | 0.296 | 0.362 | 0.066 | 19.997 |
| src_capacity=1 | hrrn_sliding | response_mean | 4 | 26306.606 | 39266.902 | 12960.296 | 40.166 |
| src_capacity=1 | hrrn_sliding | response_p95 | 4 | 60540.73 | 90060.22 | 29519.49 | 40.164 |
| src_capacity=1 | hrrn_sliding | queue_mean | 4 | 18843.719 | 31416.315 | 12572.596 | 51.044 |
| src_capacity=1 | hrrn_sliding | long_p99_queue_wait_ms | 4 | 66117.517 | 97923.021 | 31805.504 | 40.337 |
| src_capacity=1 | hrrn_sliding | jain_slowdown | 4 | 0.427 | 0.525 | 0.098 | 20.819 |
| src_capacity=1 | hrrn_calibrated | response_mean | 4 | 25238.506 | 37838.79 | 12600.284 | 40.526 |
| src_capacity=1 | hrrn_calibrated | response_p95 | 4 | 61070.977 | 90060.22 | 28989.243 | 39.371 |
| src_capacity=1 | hrrn_calibrated | queue_mean | 4 | 17775.619 | 29988.202 | 12212.583 | 52.066 |
| src_capacity=1 | hrrn_calibrated | long_p99_queue_wait_ms | 4 | 57262.532 | 88548.021 | 31285.489 | 42.112 |
| src_capacity=1 | hrrn_calibrated | jain_slowdown | 4 | 0.685 | 0.775 | 0.09 | 12.238 |
| src_capacity=1 | shortest_sliding | response_mean | 4 | 24335.344 | 37763.29 | 13427.946 | 43.878 |
| src_capacity=1 | shortest_sliding | response_p95 | 4 | 100126.305 | 117480.007 | 17353.702 | 15.735 |
| src_capacity=1 | shortest_sliding | queue_mean | 4 | 16872.456 | 29912.702 | 13040.246 | 56.778 |
| src_capacity=1 | shortest_sliding | long_p99_queue_wait_ms | 4 | 104878.309 | 275815.063 | 170936.754 | 97.327 |
| src_capacity=1 | shortest_sliding | jain_slowdown | 4 | 0.271 | 0.526 | 0.255 | 56.809 |

## 保真度（重放 vs 实测）

`batched` 调度器按批补位且有批次间隔，与重放器的“有空位立即补位”语义不同，
其固定顺序重放只作记录，不参与 H5.2 判定。

| 实现 | 调度器 | 模式 | 实测响应均值 | 重放响应均值 | 相对误差% | 实测越位对 | 重放越位对 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| seed0/fifo | bounded | fixed_order | 40209.625 | 40086.415 | -0.306 | 0 | 0 |
| seed0/fifo | bounded | own_policy | 40209.625 | 40086.415 | -0.306 | 0 | 0 |
| seed0/hrrn_sliding | bounded | fixed_order | 39293.188 | 39174.515 | -0.302 | 57 | 57 |
| seed0/hrrn_sliding | bounded | own_policy | 39293.188 | 39266.902 | -0.067 | 57 | 56 |
| seed0/hrrn_calibrated | bounded | fixed_order | 25355.088 | 25238.506 | -0.46 | 38 | 38 |
| seed0/hrrn_calibrated | bounded | own_policy | 25355.088 | 25238.506 | -0.46 | 38 | 38 |
| seed0/shortest_calibrated | bounded | fixed_order | 27351.35 | 27264.016 | -0.319 | 128 | 128 |
| seed0/shortest_calibrated | bounded | own_policy | 27351.35 | 27253.74 | -0.357 | 128 | 126 |

## 配对效应的跨实现离散度

同一份服务实现内策略相对 FIFO 的差值，再跨实现看离散度；最后一列是满足
对应条件的实现数（分母为实现数）。

| 策略 | 实现数 | 均值差均值 | 均值差范围 | 均值比均值 | 均值比范围 | 严格胜出 | 均值达标 | P95 达标 | 长 P99 达标 | Jain 达标 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| oracle_shortest | 4 | -9258.291 | -12115.063 ~ -6227.175 | 0.753 | 0.731 ~ 0.789 | 0 | 4 | 0 | 0 | 4 |
| shortest_calibrated | 4 | -7246.55 | -9718.65 ~ -5257.95 | 0.806 | 0.758 ~ 0.825 | 0 | 4 | 0 | 0 | 4 |
| ratio_inf | 4 | -7246.55 | -9718.65 ~ -5257.95 | 0.806 | 0.758 ~ 0.825 | 0 | 4 | 0 | 0 | 4 |
| shortest_sliding | 4 | -6350.675 | -7744.938 ~ -5047.05 | 0.828 | 0.807 ~ 0.847 | 0 | 4 | 0 | 0 | 4 |
| ratio_4 | 4 | -6093.644 | -7619.275 ~ -4640.837 | 0.836 | 0.824 ~ 0.847 | 4 | 4 | 4 | 4 | 4 |
| hrrn_calibrated | 4 | -5861.866 | -7300.425 ~ -4331.625 | 0.842 | 0.833 ~ 0.854 | 4 | 4 | 4 | 4 | 4 |
| ratio_0 | 4 | -5861.866 | -7300.425 ~ -4331.625 | 0.842 | 0.833 ~ 0.854 | 4 | 4 | 4 | 4 | 4 |
| ratio_0.5 | 4 | -5861.866 | -7300.425 ~ -4331.625 | 0.842 | 0.833 ~ 0.854 | 4 | 4 | 4 | 4 | 4 |
| ratio_1 | 4 | -5880.575 | -7337.15 ~ -4316.975 | 0.842 | 0.833 ~ 0.854 | 4 | 4 | 4 | 4 | 4 |
| ratio_2 | 4 | -5878.544 | -7372.138 ~ -4261.162 | 0.842 | 0.829 ~ 0.856 | 4 | 4 | 4 | 4 | 4 |
| hrrn_sliding | 4 | -4687.163 | -5872.313 ~ -3263.525 | 0.874 | 0.863 ~ 0.89 | 4 | 4 | 4 | 4 | 4 |
| aging_20 | 4 | -845.831 | -1493.287 ~ -306.85 | 0.974 | 0.95 ~ 0.993 | 0 | 1 | 4 | 4 | 3 |
| aging_1 | 4 | 0.0 | 0.0 ~ 0.0 | 1.0 | 1.0 ~ 1.0 | 0 | 0 | 4 | 4 | 4 |
| aging_5 | 4 | 0.0 | 0.0 ~ 0.0 | 1.0 | 1.0 ~ 1.0 | 0 | 0 | 4 | 4 | 4 |

## 策略相对 fifo（同一服务实现内配对）

| 实现 | 策略 | 响应均值差 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| seed0/fifo | shortest_sliding | -7744.938 | 0.8068 | 1.5474 | 2.7703 | 0.488 / 0.3617 | mean_oriented_conditional_win |
| seed0/fifo | hrrn_sliding | -5503.3 | 0.8627 | 0.9994 | 1.1278 | 0.4889 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | shortest_calibrated | -9718.65 | 0.7576 | 1.3901 | 6.4946 | 0.4335 / 0.3617 | mean_oriented_conditional_win |
| seed0/fifo | hrrn_calibrated | -6696.113 | 0.833 | 0.9994 | 1.1278 | 0.7419 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3617 / 0.3617 | no_clean_win |
| seed0/fifo | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3617 / 0.3617 | no_clean_win |
| seed0/fifo | aging_20 | -350.6 | 0.9913 | 1.0 | 1.0 | 0.3491 / 0.3617 | no_clean_win |
| seed0/fifo | ratio_0 | -6696.113 | 0.833 | 0.9994 | 1.1278 | 0.7419 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | ratio_0.5 | -6696.113 | 0.833 | 0.9994 | 1.1278 | 0.7419 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | ratio_1 | -6713.5 | 0.8325 | 0.9994 | 1.1278 | 0.7412 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | ratio_2 | -6840.625 | 0.8294 | 0.9994 | 1.1278 | 0.7493 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | ratio_4 | -7051.938 | 0.8241 | 0.9994 | 1.1278 | 0.641 / 0.3617 | strict_win_over_fifo |
| seed0/fifo | ratio_inf | -9718.65 | 0.7576 | 1.3901 | 6.4946 | 0.4335 / 0.3617 | mean_oriented_conditional_win |
| seed0/fifo | oracle_shortest | -10799.225 | 0.7306 | 1.3901 | 6.4806 | 0.4043 / 0.3617 | mean_oriented_conditional_win |
| seed0/hrrn_sliding | shortest_sliding | -7375.925 | 0.8366 | 1.2192 | 3.1713 | 0.2705 / 0.2956 | mean_oriented_conditional_win |
| seed0/hrrn_sliding | hrrn_sliding | -5872.313 | 0.8699 | 0.98 | 1.1259 | 0.5251 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | shortest_calibrated | -8243.388 | 0.8174 | 1.4168 | 2.7146 | 0.4471 / 0.2956 | mean_oriented_conditional_win |
| seed0/hrrn_sliding | hrrn_calibrated | -7300.425 | 0.8383 | 0.98 | 1.0181 | 0.775 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2956 / 0.2956 | no_clean_win |
| seed0/hrrn_sliding | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2956 / 0.2956 | no_clean_win |
| seed0/hrrn_sliding | aging_20 | -306.85 | 0.9932 | 1.0 | 1.0 | 0.2875 / 0.2956 | no_clean_win |
| seed0/hrrn_sliding | ratio_0 | -7300.425 | 0.8383 | 0.98 | 1.0181 | 0.775 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | ratio_0.5 | -7300.425 | 0.8383 | 0.98 | 1.0181 | 0.775 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | ratio_1 | -7337.15 | 0.8375 | 0.98 | 1.0181 | 0.7737 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | ratio_2 | -7372.138 | 0.8367 | 0.98 | 1.0181 | 0.7718 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | ratio_4 | -7619.275 | 0.8312 | 0.98 | 1.0181 | 0.7202 / 0.2956 | strict_win_over_fifo |
| seed0/hrrn_sliding | ratio_inf | -8243.388 | 0.8174 | 1.4168 | 2.7146 | 0.4471 / 0.2956 | mean_oriented_conditional_win |
| seed0/hrrn_sliding | oracle_shortest | -12115.063 | 0.7316 | 1.211 | 5.0214 | 0.4041 / 0.2956 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | shortest_sliding | -5234.787 | 0.823 | 1.6104 | 1.8935 | 0.5133 / 0.3437 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | hrrn_sliding | -3263.525 | 0.8896 | 0.9737 | 1.1937 | 0.4267 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | shortest_calibrated | -5257.95 | 0.8222 | 1.584 | 3.9386 | 0.5127 / 0.3437 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | hrrn_calibrated | -4331.625 | 0.8535 | 0.9822 | 1.0339 | 0.6853 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3437 / 0.3437 | no_clean_win |
| seed0/hrrn_calibrated | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3437 / 0.3437 | no_clean_win |
| seed0/hrrn_calibrated | aging_20 | -1493.287 | 0.9495 | 1.0 | 1.0 | 0.2909 / 0.3437 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | ratio_0 | -4331.625 | 0.8535 | 0.9822 | 1.0339 | 0.6853 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | ratio_0.5 | -4331.625 | 0.8535 | 0.9822 | 1.0339 | 0.6853 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | ratio_1 | -4316.975 | 0.854 | 0.9822 | 1.0339 | 0.6854 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | ratio_2 | -4261.162 | 0.8559 | 0.9822 | 1.0339 | 0.6669 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | ratio_4 | -4640.837 | 0.8431 | 1.0264 | 1.0339 | 0.6297 / 0.3437 | strict_win_over_fifo |
| seed0/hrrn_calibrated | ratio_inf | -5257.95 | 0.8222 | 1.584 | 3.9386 | 0.5127 / 0.3437 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | oracle_shortest | -6227.175 | 0.7894 | 1.5384 | 3.0608 | 0.5445 / 0.3437 | mean_oriented_conditional_win |
| seed0/shortest_calibrated | shortest_sliding | -5047.05 | 0.8472 | 1.5943 | 1.991 | 0.5258 / 0.3212 | mean_oriented_conditional_win |
| seed0/shortest_calibrated | hrrn_sliding | -4109.512 | 0.8755 | 0.9654 | 1.1224 | 0.4499 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | shortest_calibrated | -5766.212 | 0.8254 | 1.5125 | 3.8861 | 0.5162 / 0.3212 | mean_oriented_conditional_win |
| seed0/shortest_calibrated | hrrn_calibrated | -5119.3 | 0.845 | 0.9654 | 1.1224 | 0.7296 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3212 / 0.3212 | no_clean_win |
| seed0/shortest_calibrated | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3212 / 0.3212 | no_clean_win |
| seed0/shortest_calibrated | aging_20 | -1232.587 | 0.9627 | 1.0 | 1.0 | 0.2767 / 0.3212 | no_clean_win |
| seed0/shortest_calibrated | ratio_0 | -5119.3 | 0.845 | 0.9654 | 1.1224 | 0.7296 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | ratio_0.5 | -5119.3 | 0.845 | 0.9654 | 1.1224 | 0.7296 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | ratio_1 | -5154.675 | 0.8439 | 0.9654 | 1.1224 | 0.7274 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | ratio_2 | -5040.25 | 0.8474 | 0.9654 | 1.1224 | 0.6884 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | ratio_4 | -5062.525 | 0.8467 | 0.9654 | 1.1224 | 0.6217 / 0.3212 | strict_win_over_fifo |
| seed0/shortest_calibrated | ratio_inf | -5766.212 | 0.8254 | 1.5125 | 3.8861 | 0.5162 / 0.3212 | mean_oriented_conditional_win |
| seed0/shortest_calibrated | oracle_shortest | -7891.7 | 0.761 | 1.5916 | 2.7646 | 0.5147 / 0.3212 | mean_oriented_conditional_win |

## H5 判定

- H5.1_noise_floor_ge_2pct: True
- H5.2_fixed_order_fidelity_le_2pct: True
- H5.3_hrrn_mean_gain_all_realizations: True
- H5.4_hrrn_tail_and_fairness_all_realizations: True
- H5.5_ratio_k_strict_win_all_realizations: ['ratio_0', 'ratio_0.5', 'ratio_1', 'ratio_2', 'ratio_4']
- H5.5_aging5_identical_to_fifo: True

