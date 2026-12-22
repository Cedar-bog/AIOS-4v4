# E5 真实服务时间重放（离线）

- 真实运行目录：`docs-4v4\results-v2\real-v7`；重放容量 C=1；标定方式 `frozen`
- 服务实现：['seed0/fifo', 'seed0/hrrn_sliding', 'seed0/hrrn_calibrated', 'seed1/fifo', 'seed1/hrrn_sliding', 'seed1/hrrn_calibrated']

## 噪声底噪（同一策略跨服务实现）

`all` 用全部服务实现；`src_capacity=N` 只用实测并发上限同为 N 的实现，
避免把并发上限不同造成的系统性服务时间差异算进纯噪声。

| 场景 | 口径 | 策略 | 指标 | 实现数 | min | max | 极差 | 极差% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5d2391441044 | all | fifo | response_mean | 3 | 18951.573 | 21559.593 | 2608.02 | 12.871 |
| 5d2391441044 | all | fifo | response_p95 | 3 | 43670.859 | 48385.654 | 4714.795 | 10.401 |
| 5d2391441044 | all | fifo | queue_mean | 3 | 12335.561 | 14896.118 | 2560.557 | 18.719 |
| 5d2391441044 | all | fifo | long_p99_queue_wait_ms | 3 | 37838.477 | 43583.424 | 5744.947 | 14.273 |
| 5d2391441044 | all | fifo | jain_slowdown | 3 | 0.247 | 0.275 | 0.028 | 11.071 |
| 5d2391441044 | all | hrrn_sliding | response_mean | 3 | 18933.998 | 21569.768 | 2635.77 | 12.988 |
| 5d2391441044 | all | hrrn_sliding | response_p95 | 3 | 44486.899 | 48589.593 | 4102.694 | 8.897 |
| 5d2391441044 | all | hrrn_sliding | queue_mean | 3 | 12317.986 | 14906.293 | 2588.307 | 18.879 |
| 5d2391441044 | all | hrrn_sliding | long_p99_queue_wait_ms | 3 | 39989.424 | 44177.424 | 4188.0 | 9.974 |
| 5d2391441044 | all | hrrn_sliding | jain_slowdown | 3 | 0.251 | 0.284 | 0.033 | 12.497 |
| 5d2391441044 | all | hrrn_calibrated | response_mean | 3 | 18951.573 | 21550.618 | 2599.045 | 12.809 |
| 5d2391441044 | all | hrrn_calibrated | response_p95 | 3 | 43670.859 | 48589.593 | 4918.734 | 10.835 |
| 5d2391441044 | all | hrrn_calibrated | queue_mean | 3 | 12335.561 | 14887.143 | 2551.582 | 18.616 |
| 5d2391441044 | all | hrrn_calibrated | long_p99_queue_wait_ms | 3 | 39333.424 | 44376.198 | 5042.774 | 12.054 |
| 5d2391441044 | all | hrrn_calibrated | jain_slowdown | 3 | 0.247 | 0.274 | 0.028 | 10.848 |
| 5d2391441044 | all | shortest_sliding | response_mean | 3 | 21152.098 | 22945.968 | 1793.87 | 8.172 |
| 5d2391441044 | all | shortest_sliding | response_p95 | 3 | 91864.424 | 95112.319 | 3247.895 | 3.459 |
| 5d2391441044 | all | shortest_sliding | queue_mean | 3 | 14536.086 | 16282.493 | 1746.407 | 11.366 |
| 5d2391441044 | all | shortest_sliding | long_p99_queue_wait_ms | 3 | 103497.859 | 115675.75 | 12177.891 | 10.991 |
| 5d2391441044 | all | shortest_sliding | jain_slowdown | 3 | 0.127 | 0.153 | 0.026 | 18.152 |
| 5d2391441044 | src_capacity=1 | fifo | response_mean | 3 | 18951.573 | 21559.593 | 2608.02 | 12.871 |
| 5d2391441044 | src_capacity=1 | fifo | response_p95 | 3 | 43670.859 | 48385.654 | 4714.795 | 10.401 |
| 5d2391441044 | src_capacity=1 | fifo | queue_mean | 3 | 12335.561 | 14896.118 | 2560.557 | 18.719 |
| 5d2391441044 | src_capacity=1 | fifo | long_p99_queue_wait_ms | 3 | 37838.477 | 43583.424 | 5744.947 | 14.273 |
| 5d2391441044 | src_capacity=1 | fifo | jain_slowdown | 3 | 0.247 | 0.275 | 0.028 | 11.071 |
| 5d2391441044 | src_capacity=1 | hrrn_sliding | response_mean | 3 | 18933.998 | 21569.768 | 2635.77 | 12.988 |
| 5d2391441044 | src_capacity=1 | hrrn_sliding | response_p95 | 3 | 44486.899 | 48589.593 | 4102.694 | 8.897 |
| 5d2391441044 | src_capacity=1 | hrrn_sliding | queue_mean | 3 | 12317.986 | 14906.293 | 2588.307 | 18.879 |
| 5d2391441044 | src_capacity=1 | hrrn_sliding | long_p99_queue_wait_ms | 3 | 39989.424 | 44177.424 | 4188.0 | 9.974 |
| 5d2391441044 | src_capacity=1 | hrrn_sliding | jain_slowdown | 3 | 0.251 | 0.284 | 0.033 | 12.497 |
| 5d2391441044 | src_capacity=1 | hrrn_calibrated | response_mean | 3 | 18951.573 | 21550.618 | 2599.045 | 12.809 |
| 5d2391441044 | src_capacity=1 | hrrn_calibrated | response_p95 | 3 | 43670.859 | 48589.593 | 4918.734 | 10.835 |
| 5d2391441044 | src_capacity=1 | hrrn_calibrated | queue_mean | 3 | 12335.561 | 14887.143 | 2551.582 | 18.616 |
| 5d2391441044 | src_capacity=1 | hrrn_calibrated | long_p99_queue_wait_ms | 3 | 39333.424 | 44376.198 | 5042.774 | 12.054 |
| 5d2391441044 | src_capacity=1 | hrrn_calibrated | jain_slowdown | 3 | 0.247 | 0.274 | 0.028 | 10.848 |
| 5d2391441044 | src_capacity=1 | shortest_sliding | response_mean | 3 | 21152.098 | 22945.968 | 1793.87 | 8.172 |
| 5d2391441044 | src_capacity=1 | shortest_sliding | response_p95 | 3 | 91864.424 | 95112.319 | 3247.895 | 3.459 |
| 5d2391441044 | src_capacity=1 | shortest_sliding | queue_mean | 3 | 14536.086 | 16282.493 | 1746.407 | 11.366 |
| 5d2391441044 | src_capacity=1 | shortest_sliding | long_p99_queue_wait_ms | 3 | 103497.859 | 115675.75 | 12177.891 | 10.991 |
| 5d2391441044 | src_capacity=1 | shortest_sliding | jain_slowdown | 3 | 0.127 | 0.153 | 0.026 | 18.152 |
| 77fe503fb94d | all | fifo | response_mean | 3 | 22184.086 | 31538.415 | 9354.329 | 33.655 |
| 77fe503fb94d | all | fifo | response_p95 | 3 | 43092.104 | 57786.293 | 14694.189 | 29.368 |
| 77fe503fb94d | all | fifo | queue_mean | 3 | 15002.824 | 24257.115 | 9254.291 | 45.122 |
| 77fe503fb94d | all | fifo | long_p99_queue_wait_ms | 3 | 37085.133 | 53797.021 | 16711.888 | 37.717 |
| 77fe503fb94d | all | fifo | jain_slowdown | 3 | 0.37 | 0.378 | 0.008 | 2.09 |
| 77fe503fb94d | all | hrrn_sliding | response_mean | 3 | 22063.974 | 31533.152 | 9469.178 | 34.078 |
| 77fe503fb94d | all | hrrn_sliding | response_p95 | 3 | 43092.104 | 57786.293 | 14694.189 | 29.368 |
| 77fe503fb94d | all | hrrn_sliding | queue_mean | 3 | 14882.711 | 24251.852 | 9369.141 | 45.7 |
| 77fe503fb94d | all | hrrn_sliding | long_p99_queue_wait_ms | 3 | 37085.133 | 53797.021 | 16711.888 | 35.136 |
| 77fe503fb94d | all | hrrn_sliding | jain_slowdown | 3 | 0.368 | 0.386 | 0.018 | 4.699 |
| 77fe503fb94d | all | hrrn_calibrated | response_mean | 3 | 22184.086 | 31526.702 | 9342.616 | 33.617 |
| 77fe503fb94d | all | hrrn_calibrated | response_p95 | 3 | 43092.104 | 57786.293 | 14694.189 | 29.069 |
| 77fe503fb94d | all | hrrn_calibrated | queue_mean | 3 | 15002.824 | 24245.402 | 9242.578 | 45.074 |
| 77fe503fb94d | all | hrrn_calibrated | long_p99_queue_wait_ms | 3 | 37085.133 | 53797.021 | 16711.888 | 37.509 |
| 77fe503fb94d | all | hrrn_calibrated | jain_slowdown | 3 | 0.37 | 0.38 | 0.01 | 2.542 |
| 77fe503fb94d | all | shortest_sliding | response_mean | 3 | 24913.749 | 34532.702 | 9618.953 | 32.526 |
| 77fe503fb94d | all | shortest_sliding | response_p95 | 3 | 71007.133 | 92488.795 | 21481.662 | 26.538 |
| 77fe503fb94d | all | shortest_sliding | queue_mean | 3 | 17732.486 | 27251.402 | 9518.916 | 42.71 |
| 77fe503fb94d | all | shortest_sliding | long_p99_queue_wait_ms | 3 | 60679.133 | 191444.874 | 130765.741 | 110.256 |
| 77fe503fb94d | all | shortest_sliding | jain_slowdown | 3 | 0.086 | 0.185 | 0.099 | 66.458 |
| 77fe503fb94d | src_capacity=1 | fifo | response_mean | 3 | 22184.086 | 31538.415 | 9354.329 | 33.655 |
| 77fe503fb94d | src_capacity=1 | fifo | response_p95 | 3 | 43092.104 | 57786.293 | 14694.189 | 29.368 |
| 77fe503fb94d | src_capacity=1 | fifo | queue_mean | 3 | 15002.824 | 24257.115 | 9254.291 | 45.122 |
| 77fe503fb94d | src_capacity=1 | fifo | long_p99_queue_wait_ms | 3 | 37085.133 | 53797.021 | 16711.888 | 37.717 |
| 77fe503fb94d | src_capacity=1 | fifo | jain_slowdown | 3 | 0.37 | 0.378 | 0.008 | 2.09 |
| 77fe503fb94d | src_capacity=1 | hrrn_sliding | response_mean | 3 | 22063.974 | 31533.152 | 9469.178 | 34.078 |
| 77fe503fb94d | src_capacity=1 | hrrn_sliding | response_p95 | 3 | 43092.104 | 57786.293 | 14694.189 | 29.368 |
| 77fe503fb94d | src_capacity=1 | hrrn_sliding | queue_mean | 3 | 14882.711 | 24251.852 | 9369.141 | 45.7 |
| 77fe503fb94d | src_capacity=1 | hrrn_sliding | long_p99_queue_wait_ms | 3 | 37085.133 | 53797.021 | 16711.888 | 35.136 |
| 77fe503fb94d | src_capacity=1 | hrrn_sliding | jain_slowdown | 3 | 0.368 | 0.386 | 0.018 | 4.699 |
| 77fe503fb94d | src_capacity=1 | hrrn_calibrated | response_mean | 3 | 22184.086 | 31526.702 | 9342.616 | 33.617 |
| 77fe503fb94d | src_capacity=1 | hrrn_calibrated | response_p95 | 3 | 43092.104 | 57786.293 | 14694.189 | 29.069 |
| 77fe503fb94d | src_capacity=1 | hrrn_calibrated | queue_mean | 3 | 15002.824 | 24245.402 | 9242.578 | 45.074 |
| 77fe503fb94d | src_capacity=1 | hrrn_calibrated | long_p99_queue_wait_ms | 3 | 37085.133 | 53797.021 | 16711.888 | 37.509 |
| 77fe503fb94d | src_capacity=1 | hrrn_calibrated | jain_slowdown | 3 | 0.37 | 0.38 | 0.01 | 2.542 |
| 77fe503fb94d | src_capacity=1 | shortest_sliding | response_mean | 3 | 24913.749 | 34532.702 | 9618.953 | 32.526 |
| 77fe503fb94d | src_capacity=1 | shortest_sliding | response_p95 | 3 | 71007.133 | 92488.795 | 21481.662 | 26.538 |
| 77fe503fb94d | src_capacity=1 | shortest_sliding | queue_mean | 3 | 17732.486 | 27251.402 | 9518.916 | 42.71 |
| 77fe503fb94d | src_capacity=1 | shortest_sliding | long_p99_queue_wait_ms | 3 | 60679.133 | 191444.874 | 130765.741 | 110.256 |
| 77fe503fb94d | src_capacity=1 | shortest_sliding | jain_slowdown | 3 | 0.086 | 0.185 | 0.099 | 66.458 |

## 保真度（重放 vs 实测）

`batched` 调度器按批补位且有批次间隔，与重放器的“有空位立即补位”语义不同，
其固定顺序重放只作记录，不参与 H5.2 判定。

| 实现 | 调度器 | 模式 | 实测响应均值 | 重放响应均值 | 相对误差% | 实测越位对 | 重放越位对 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| seed1/fifo | bounded | fixed_order | 20308.813 | 20278.128 | -0.151 | 0 | 0 |
| seed1/fifo | bounded | own_policy | 20308.813 | 20278.128 | -0.151 | 0 | 0 |
| seed1/hrrn_sliding | bounded | fixed_order | 21596.938 | 21569.768 | -0.126 | 3 | 3 |
| seed1/hrrn_sliding | bounded | own_policy | 21596.938 | 21569.768 | -0.126 | 3 | 3 |
| seed1/hrrn_calibrated | bounded | fixed_order | 18979.3 | 18951.573 | -0.146 | 0 | 0 |
| seed1/hrrn_calibrated | bounded | own_policy | 18979.3 | 18951.573 | -0.146 | 0 | 0 |
| seed0/fifo | bounded | fixed_order | 29796.65 | 29662.965 | -0.449 | 0 | 0 |
| seed0/fifo | bounded | own_policy | 29796.65 | 29662.965 | -0.449 | 0 | 0 |
| seed0/hrrn_sliding | bounded | fixed_order | 22182.9 | 22063.974 | -0.536 | 1 | 1 |
| seed0/hrrn_sliding | bounded | own_policy | 22182.9 | 22063.974 | -0.536 | 1 | 1 |
| seed0/hrrn_calibrated | bounded | fixed_order | 31678.488 | 31526.702 | -0.479 | 2 | 2 |
| seed0/hrrn_calibrated | bounded | own_policy | 31678.488 | 31526.702 | -0.479 | 2 | 2 |

## 配对效应的跨实现离散度

同一份服务实现内策略相对 FIFO 的差值，再跨实现看离散度；最后一列是满足
对应条件的实现数（分母为实现数）。

| 策略 | 实现数 | 均值差均值 | 均值差范围 | 均值比均值 | 均值比范围 | 严格胜出 | 均值达标 | P95 达标 | 长 P99 达标 | Jain 达标 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| oracle_shortest | 6 | -5085.048 | -7888.6 ~ -3559.362 | 0.793 | 0.75 ~ 0.819 | 0 | 6 | 2 | 0 | 6 |
| hrrn_sliding | 6 | 11.656 | -120.112 ~ 101.55 | 1.0 | 0.995 ~ 1.005 | 0 | 0 | 6 | 5 | 6 |
| aging_1 | 6 | 0.0 | 0.0 ~ 0.0 | 1.0 | 1.0 ~ 1.0 | 0 | 0 | 6 | 6 | 6 |
| aging_5 | 6 | 0.0 | 0.0 ~ 0.0 | 1.0 | 1.0 ~ 1.0 | 0 | 0 | 6 | 6 | 6 |
| hrrn_calibrated | 6 | 12.014 | -11.713 ~ 92.775 | 1.001 | 1.0 ~ 1.005 | 0 | 0 | 6 | 6 | 6 |
| ratio_0 | 6 | 12.014 | -11.713 ~ 92.775 | 1.001 | 1.0 ~ 1.005 | 0 | 0 | 6 | 6 | 6 |
| ratio_0.5 | 6 | 12.014 | -11.713 ~ 92.775 | 1.001 | 1.0 ~ 1.005 | 0 | 0 | 6 | 6 | 6 |
| ratio_1 | 6 | 103.909 | 0.0 ~ 221.688 | 1.005 | 1.0 ~ 1.012 | 0 | 0 | 6 | 6 | 6 |
| aging_20 | 6 | 281.664 | -97.65 ~ 943.175 | 1.012 | 0.997 ~ 1.042 | 0 | 0 | 6 | 6 | 6 |
| ratio_2 | 6 | 335.512 | -7.613 ~ 570.55 | 1.015 | 1.0 ~ 1.028 | 0 | 0 | 6 | 6 | 6 |
| ratio_4 | 6 | 1077.89 | 465.575 ~ 1572.138 | 1.048 | 1.021 ~ 1.083 | 0 | 0 | 2 | 5 | 5 |
| shortest_calibrated | 6 | 1930.59 | -1110.437 ~ 4925.1 | 1.069 | 0.945 ~ 1.205 | 0 | 1 | 0 | 0 | 2 |
| ratio_inf | 6 | 1930.59 | -1110.437 ~ 4925.1 | 1.069 | 0.945 ~ 1.205 | 0 | 1 | 0 | 0 | 2 |
| shortest_sliding | 6 | 1732.435 | -390.45 ~ 2994.287 | 1.076 | 0.987 ~ 1.123 | 0 | 0 | 0 | 0 | 0 |

## 策略相对 fifo（同一服务实现内配对）

| 实现 | 策略 | 响应均值差 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| seed1/fifo | shortest_sliding | 1474.213 | 1.0727 | 2.1697 | 2.7353 | 0.153 / 0.2751 | no_clean_win |
| seed1/fifo | hrrn_sliding | 101.55 | 1.005 | 1.0187 | 1.1046 | 0.2839 / 0.2751 | no_clean_win |
| seed1/fifo | shortest_calibrated | -1110.437 | 0.9452 | 1.6852 | 3.6624 | 0.2325 / 0.2751 | mean_oriented_conditional_win |
| seed1/fifo | hrrn_calibrated | 92.775 | 1.0046 | 1.0 | 1.1046 | 0.2744 / 0.2751 | no_clean_win |
| seed1/fifo | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2751 / 0.2751 | no_clean_win |
| seed1/fifo | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2751 / 0.2751 | no_clean_win |
| seed1/fifo | aging_20 | -0.025 | 1.0 | 1.0 | 1.0 | 0.2591 / 0.2751 | no_clean_win |
| seed1/fifo | ratio_0 | 92.775 | 1.0046 | 1.0 | 1.1046 | 0.2744 / 0.2751 | no_clean_win |
| seed1/fifo | ratio_0.5 | 92.775 | 1.0046 | 1.0 | 1.1046 | 0.2744 / 0.2751 | no_clean_win |
| seed1/fifo | ratio_1 | 95.138 | 1.0047 | 1.0 | 1.1046 | 0.2727 / 0.2751 | no_clean_win |
| seed1/fifo | ratio_2 | 339.238 | 1.0167 | 1.0 | 1.1046 | 0.2723 / 0.2751 | no_clean_win |
| seed1/fifo | ratio_4 | 465.575 | 1.023 | 1.1039 | 1.2104 | 0.2536 / 0.2751 | no_clean_win |
| seed1/fifo | ratio_inf | -1110.437 | 0.9452 | 1.6852 | 3.6624 | 0.2325 / 0.2751 | mean_oriented_conditional_win |
| seed1/fifo | oracle_shortest | -4278.6 | 0.789 | 0.8196 | 5.429 | 0.5099 / 0.2751 | mean_oriented_conditional_win |
| seed1/hrrn_sliding | shortest_sliding | 1386.375 | 1.0643 | 1.9657 | 2.6541 | 0.1427 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | hrrn_sliding | 10.175 | 1.0005 | 1.0042 | 1.0136 | 0.2511 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | shortest_calibrated | 0.65 | 1.0 | 1.594 | 2.4684 | 0.2006 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | hrrn_calibrated | -8.975 | 0.9996 | 1.0042 | 1.0182 | 0.2466 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2467 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2467 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | aging_20 | 140.2 | 1.0065 | 1.0 | 1.0 | 0.2416 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | ratio_0 | -8.975 | 0.9996 | 1.0042 | 1.0182 | 0.2466 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | ratio_0.5 | -8.975 | 0.9996 | 1.0042 | 1.0182 | 0.2466 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | ratio_1 | 184.963 | 1.0086 | 1.0042 | 1.0182 | 0.2538 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | ratio_2 | 446.65 | 1.0207 | 1.0042 | 1.0182 | 0.2498 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | ratio_4 | 1572.138 | 1.0729 | 1.0381 | 1.0182 | 0.2542 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | ratio_inf | 0.65 | 1.0 | 1.594 | 2.4684 | 0.2006 / 0.2467 | no_clean_win |
| seed1/hrrn_sliding | oracle_shortest | -4074.187 | 0.811 | 0.7682 | 4.6843 | 0.5011 / 0.2467 | mean_oriented_conditional_win |
| seed1/hrrn_calibrated | shortest_sliding | 2200.525 | 1.1161 | 2.091 | 2.8788 | 0.1274 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | hrrn_sliding | -17.575 | 0.9991 | 1.0303 | 1.0167 | 0.2524 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | shortest_calibrated | 84.913 | 1.0045 | 1.7545 | 2.7864 | 0.1834 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | hrrn_calibrated | 0.0 | 1.0 | 1.0 | 1.0 | 0.2478 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2478 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2478 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | aging_20 | 270.7 | 1.0143 | 1.0 | 1.0 | 0.2456 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | ratio_0 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2478 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | ratio_0.5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.2478 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | ratio_1 | 221.688 | 1.0117 | 1.0 | 1.0 | 0.2566 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | ratio_2 | 528.7 | 1.0279 | 1.0 | 1.0 | 0.253 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | ratio_4 | 1568.138 | 1.0827 | 1.0882 | 1.0046 | 0.2398 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | ratio_inf | 84.913 | 1.0045 | 1.7545 | 2.7864 | 0.1834 / 0.2478 | no_clean_win |
| seed1/hrrn_calibrated | oracle_shortest | -3559.362 | 0.8122 | 1.1632 | 2.5483 | 0.5649 / 0.2478 | mean_oriented_conditional_win |
| seed0/fifo | shortest_sliding | -390.45 | 0.9868 | 1.6005 | 1.9273 | 0.1772 / 0.3714 | no_clean_win |
| seed0/fifo | hrrn_sliding | 101.162 | 1.0034 | 1.0 | 1.0 | 0.368 / 0.3714 | no_clean_win |
| seed0/fifo | shortest_calibrated | 3140.537 | 1.1059 | 1.6612 | 1.8041 | 0.1148 / 0.3714 | no_clean_win |
| seed0/fifo | hrrn_calibrated | 0.0 | 1.0 | 1.0 | 1.0 | 0.3714 / 0.3714 | no_clean_win |
| seed0/fifo | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3714 / 0.3714 | no_clean_win |
| seed0/fifo | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3714 / 0.3714 | no_clean_win |
| seed0/fifo | aging_20 | 433.587 | 1.0146 | 1.0 | 1.0 | 0.3739 / 0.3714 | no_clean_win |
| seed0/fifo | ratio_0 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3714 / 0.3714 | no_clean_win |
| seed0/fifo | ratio_0.5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3714 / 0.3714 | no_clean_win |
| seed0/fifo | ratio_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3714 / 0.3714 | no_clean_win |
| seed0/fifo | ratio_2 | 570.55 | 1.0192 | 1.0 | 1.0 | 0.3721 / 0.3714 | no_clean_win |
| seed0/fifo | ratio_4 | 628.1 | 1.0212 | 1.0154 | 1.0 | 0.3233 / 0.3714 | no_clean_win |
| seed0/fifo | ratio_inf | 3140.537 | 1.1059 | 1.6612 | 1.8041 | 0.1148 / 0.3714 | no_clean_win |
| seed0/fifo | oracle_shortest | -6700.288 | 0.7741 | 1.6314 | 3.2711 | 0.507 / 0.3714 | mean_oriented_conditional_win |
| seed0/hrrn_sliding | shortest_sliding | 2729.663 | 1.123 | 1.6478 | 1.6362 | 0.1849 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | hrrn_sliding | -120.112 | 0.9946 | 1.0 | 1.0 | 0.3858 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | shortest_calibrated | 4542.775 | 1.2048 | 1.5959 | 1.3843 | 0.1256 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | hrrn_calibrated | 0.0 | 1.0 | 1.0 | 1.0 | 0.3701 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3701 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3701 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | aging_20 | 943.175 | 1.0425 | 1.0 | 1.0 | 0.3469 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | ratio_0 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3701 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | ratio_0.5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3701 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | ratio_1 | 108.963 | 1.0049 | 1.0 | 1.0 | 0.3739 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | ratio_2 | 135.55 | 1.0061 | 1.0 | 1.0 | 0.3262 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | ratio_4 | 1106.375 | 1.0499 | 1.1213 | 1.19 | 0.2965 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | ratio_inf | 4542.775 | 1.2048 | 1.5959 | 1.3843 | 0.1256 / 0.3701 | no_clean_win |
| seed0/hrrn_sliding | oracle_shortest | -4009.25 | 0.8193 | 1.1914 | 3.1377 | 0.5661 / 0.3701 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | shortest_sliding | 2994.287 | 1.0949 | 1.6118 | 4.5534 | 0.0857 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | hrrn_sliding | -5.263 | 0.9998 | 1.0 | 1.2323 | 0.3826 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | shortest_calibrated | 4925.1 | 1.1562 | 2.9457 | 4.8169 | 0.0933 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | hrrn_calibrated | -11.713 | 0.9996 | 1.0313 | 1.0175 | 0.3796 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | aging_1 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3779 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | aging_5 | 0.0 | 1.0 | 1.0 | 1.0 | 0.3779 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | aging_20 | -97.65 | 0.9969 | 1.0 | 1.0 | 0.3698 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | ratio_0 | -11.713 | 0.9996 | 1.0313 | 1.0175 | 0.3796 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | ratio_0.5 | -11.713 | 0.9996 | 1.0313 | 1.0175 | 0.3796 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | ratio_1 | 12.7 | 1.0004 | 1.0313 | 1.0175 | 0.3798 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | ratio_2 | -7.613 | 0.9998 | 1.0313 | 1.0175 | 0.3775 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | ratio_4 | 1127.012 | 1.0357 | 1.1188 | 1.1478 | 0.3589 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | ratio_inf | 4925.1 | 1.1562 | 2.9457 | 4.8169 | 0.0933 / 0.3779 | no_clean_win |
| seed0/hrrn_calibrated | oracle_shortest | -7888.6 | 0.7499 | 1.7232 | 4.8126 | 0.5211 / 0.3779 | mean_oriented_conditional_win |

## H5 判定

- H5.1_noise_floor_ge_2pct: True
- H5.2_fixed_order_fidelity_le_2pct: True
- H5.3_hrrn_mean_gain_all_realizations: False
- H5.4_hrrn_tail_and_fairness_all_realizations: False
- H5.5_ratio_k_strict_win_all_realizations: []
- H5.5_ratio_k_strict_win_any_realization: []
- H5.5_aging5_identical_to_fifo: True

H5.5 的预注册口径是“四项标准在全部服务实现上成立”，对应 `*_all_realizations`；`*_any_realization` 只是探索性扫描，不作为结论。

