# 打点时钟分辨率审计

## 一、时钟事实

- `time.monotonic()` 实现：`GetTickCount64()`，标称分辨率 15.625 ms，单调=True。
- 实测：2709750 次连续采样得到 32 个不同取值，相邻间隔 15.0~31.0 ms（最常见 [(16.0, 19), (15.0, 11), (31.0, 1)]），相对 15.625 ms 栅格的最大偏离 0.625 ms，取值是否全为整数毫秒：True。
- `time.perf_counter()` 实现：`QueryPerformanceCounter()`，标称分辨率 0.0001 ms；同一轮采样得到 2698623 个不同取值，相邻间隔中位数 0.000100001 ms。
- 结论：打点时钟按 15.625 ms 的系统节拍前进，因此任何两个时间点之差都是该节拍的整数倍（外加整数毫秒取整的 ±1 ms 以内残差），而不是连续量。

## 二、原始事件时间戳的栅格核对

- 1040 个事件、178 个不同时间戳，跨度 612.5 s；相对 15.625 ms 栅格的残差中位数 0.25 ms、最大 0.5 ms；取值是否全为整数毫秒：True。

## 三、逐请求各段耗时的栅格核对与开销截断

| 实测列 | n | 相对栅格最大偏离 (ms) | 平均偏离 (ms) |
| --- | --- | --- | --- |
| service_ms | 54000 | 0.875 | 0.3293 |
| queue_wait_ms | 54000 | 0.875 | 0.2551 |
| response_ms | 54000 | 0.875 | 0.3288 |

- 实测开销（response − service）共 54000 条，相对栅格最大偏离 1.5 ms，说明开销本身也被量化成节拍的整数倍。
- 其中 14149 条（26.2%）记录为恰好 0，15835 条（29.32%）小于一个节拍；负值 0 条。
- 前 12 个节拍倍数的频数：[(0, 14149), (1, 4566), (2, 2754), (3, 2241), (4, 1876), (5, 1605), (6, 1376), (7, 1217), (8, 1119), (9, 1001), (10, 848), (11, 718)]。
- 推论：真实开销小于一个节拍时会被记成 0，因此**低于 15.625 ms 的开销差异在数据中不可分辨**；`slowdown ≥ 1` 是栅格结构保证的，不能作为调度开销非负的证据。

## 四、实测服务时间 − 计划服务时间：按相位分箱

| 相位箱 | 相位 (ms) | n | 差值均值 | 差值标准差 | 最小 | 最大 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0.0 | 3750 | 1.983 | 46.826 | -1.835 | 2015.565 |
| 1 | 1.953 | 6930 | 1.972 | 59.061 | -3.779 | 4387.591 |
| 2 | 3.906 | 6210 | 1.513 | 27.888 | -5.683 | 2043.0 |
| 3 | 5.859 | 6090 | 1.967 | 57.434 | -7.691 | 4416.008 |
| 4 | 7.812 | 7080 | 1.776 | 53.463 | -9.602 | 4429.374 |
| 5 | 9.766 | 6660 | 2.327 | 63.794 | -11.533 | 4441.927 |
| 6 | 11.719 | 7410 | 2.291 | 72.73 | -13.455 | 4456.607 |
| 7 | 13.672 | 6780 | 0.989 | 6.632 | -15.378 | 362.487 |
| 8 | 15.625 | 3090 | 3.621 | 100.868 | -15.768 | 4343.79 |

差值的下界从 -1.835 ms 单调滑到 -15.378 ms（单调=True）（不含相位等于一个节拍的回卷箱，其下界 -15.768 ms、上界 4343.79 ms），这是把连续的计划耗时量化到节拍栅格的结果，而不是后端行为随耗时变化。上界（最大值）不单调（362.487~4456.607 ms），因为少量请求被进程级停顿拖长；按分位数读的上界见 `clock_audit_full_sensitivity.md` 的 P99 列。

## 五、实测服务时间 − 计划服务时间（按计划耗时分桶）

| 计划耗时桶 (ms) | n | 占比 | 差值均值 | 差值中位 | P10 | P90 | 实测均值 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [20,40) | 180 | 0.33% | 1.497 | 1.293 | -7.015 | 8.985 | 34.983 |
| [40,80) | 5490 | 10.17% | 1.003 | 0.826 | -8.407 | 8.309 | 65.301 |
| [80,160) | 19470 | 36.06% | 2.057 | 1.048 | -7.878 | 9.604 | 121.945 |
| [160,320) | 17820 | 33.0% | 1.741 | 0.883 | -7.734 | 9.529 | 225.825 |
| [320,640) | 8970 | 16.61% | 1.862 | 1.333 | -7.739 | 9.721 | 447.715 |
| [640,+inf) | 2070 | 3.83% | 5.737 | 0.929 | -8.109 | 9.075 | 933.378 |

## 六、预测误差：计划口径 vs 实测口径（审计项 A3）

| 估计器 | n | MAE(计划) | MAE(实测) | 相对均值(计划) | 相对均值(实测) | 差异 |
| --- | --- | --- | --- | --- | --- | --- |
| calibrated | 7200 | 121.558 | 121.489 | 0.5184 | 0.5181 | 0.0569% |
| global_mean | 10800 | 139.221 | 139.178 | 0.5939 | 0.5937 | 0.031% |
| noisy_0.3 | 7200 | 57.781 | 62.855 | 0.2415 | 0.2627 | 8.7815% |
| noisy_0.6 | 7200 | 125.783 | 125.955 | 0.5363 | 0.5371 | 0.1363% |
| noisy_1.0 | 7200 | 267.319 | 267.361 | 1.1408 | 1.141 | 0.0159% |
| oracle | 7200 | 0.0 | 5.486 | 0.0 | 0.0234 | None% |
| sliding | 7200 | 137.587 | 139.493 | 0.5817 | 0.5898 | 1.3854% |

## 七、判定指标对量化伪影的敏感性（前向量化蒙特卡洛，200 次）

### 逐请求独立相位（现实情形）

| 指标 | 运行数 | 基准中位 | 偏差中位 | 偏差最大 | 偏移标准差中位 | 偏移标准差最大 | 最大偏移 | 相对容差的最大占比 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| response_mean（相对容差 0.05） | 300 | 523.750 | 0.0078 | 0.0385 | 0.1646 | 0.1875 | 1.0000 | 0.0682 |
| response_p95（相对容差 0.05） | 300 | 1578.000 | 0.1250 | 1.1250 | 1.8993 | 5.0775 | 15.5000 | 0.5667 |
| long_p99_queue_wait_ms（相对容差 0.2） | 300 | 1477.000 | 0.0938 | 0.8281 | 1.8993 | 4.6875 | 15.5000 | 0.5408 |
| jain_slowdown（绝对容差 0.05） | 300 | 0.770 | 0.0004 | 0.0028 | 0.0019 | 0.0217 | 0.1613 | 3.2260 |

### 整运行共用相位（最坏情形）

| 指标 | 运行数 | 基准中位 | 偏差中位 | 偏差最大 | 偏移标准差中位 | 偏移标准差最大 | 最大偏移 | 相对容差的最大占比 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| response_mean（相对容差 0.05） | 300 | 523.750 | 0.0597 | 0.2584 | 1.2313 | 1.7760 | 9.2480 | 0.6385 |
| response_p95（相对容差 0.05） | 300 | 1578.000 | 0.0937 | 0.5000 | 2.1875 | 4.2390 | 15.5000 | 0.5667 |
| long_p99_queue_wait_ms（相对容差 0.2） | 300 | 1477.000 | 0.0625 | 0.7500 | 1.8993 | 4.4716 | 15.5000 | 0.5408 |
| jain_slowdown（绝对容差 0.05） | 300 | 0.770 | 0.0004 | 0.0026 | 0.0023 | 0.0228 | 0.1628 | 3.2560 |

偏差是模拟值均值相对记录值的差，刻画系统性偏移；最大偏移是单次抽样相对记录值的最大偏离，刻画单次测量的不确定度。“相对容差的最大占比”是最大偏移除以预设胜出标准容差；小于 1 表示该伪影单独不足以翻转对应判据。

## 七之二、Jain 判据：蒙特卡洛与一阶解析估计的交叉核对

| 运行 | 记录 Jain | MC 偏差 | 解析偏差 | MC/解析 |
| --- | --- | --- | --- | --- |
| v2_continuous_overload / fifo / global_mean / 0 | 0.5304 | -0.0016 | -0.005955 | 0.27 |
| v2_continuous_overload / fifo / global_mean / 1 | 0.562 | -0.0012 | -0.004933 | 0.24 |
| v2_continuous_overload / fifo / global_mean / 2 | 0.5809 | -0.0007 | -0.003406 | 0.21 |
| v2_continuous_overload / fifo / global_mean / 3 | 0.6288 | -0.0008 | -0.003692 | 0.22 |
| v2_continuous_overload / fifo / global_mean / 4 | 0.5789 | -0.0005 | -0.004631 | 0.11 |
| v2_continuous_overload / fifo / global_mean / 5 | 0.6294 | -0.0005 | -0.003359 | 0.15 |
| v2_continuous_overload / fifo / global_mean / 6 | 0.5405 | -0.0005 | -0.003474 | 0.14 |
| v2_continuous_overload / fifo / global_mean / 7 | 0.6197 | -0.0006 | -0.003546 | 0.17 |
| v2_continuous_overload / fifo / global_mean / 8 | 0.5947 | -0.0006 | -0.003556 | 0.17 |
| v2_continuous_overload / fifo / global_mean / 9 | 0.5863 | -0.0005 | -0.003877 | 0.13 |
| v2_continuous_overload / hrrn / calibrated / 0 | 0.4655 | -0.0009 | -0.00424 | 0.21 |
| v2_continuous_overload / hrrn / calibrated / 1 | 0.4462 | -0.0008 | -0.006385 | 0.13 |
| v2_continuous_overload / hrrn / calibrated / 2 | 0.569 | -0.0002 | -0.002803 | 0.07 |
| v2_continuous_overload / hrrn / calibrated / 3 | 0.5564 | -0.0011 | -0.003819 | 0.29 |
| v2_continuous_overload / hrrn / calibrated / 4 | 0.5394 | -0.0004 | -0.004436 | 0.09 |
| v2_continuous_overload / hrrn / calibrated / 5 | 0.5987 | -0.0017 | -0.003642 | 0.47 |
| v2_continuous_overload / hrrn / calibrated / 6 | 0.6038 | -0.0005 | -0.00302 | 0.17 |
| v2_continuous_overload / hrrn / calibrated / 7 | 0.6111 | -0.0003 | -0.003631 | 0.08 |
| v2_continuous_overload / hrrn / calibrated / 8 | 0.5793 | -0.0005 | -0.002777 | 0.18 |
| v2_continuous_overload / hrrn / calibrated / 9 | 0.5605 | -0.0021 | -0.005028 | 0.42 |
| v2_continuous_overload / hrrn / global_mean / 0 | 0.5211 | -0.002 | -0.00611 | 0.33 |
| v2_continuous_overload / hrrn / global_mean / 1 | 0.5662 | -0.0006 | -0.004778 | 0.13 |
| v2_continuous_overload / hrrn / global_mean / 2 | 0.5768 | -0.0007 | -0.00339 | 0.21 |
| v2_continuous_overload / hrrn / global_mean / 3 | 0.6094 | -0.0007 | -0.004091 | 0.17 |
| v2_continuous_overload / hrrn / global_mean / 4 | 0.5593 | -0.0005 | -0.005267 | 0.09 |
| v2_continuous_overload / hrrn / global_mean / 5 | 0.6188 | -0.0009 | -0.003955 | 0.23 |
| v2_continuous_overload / hrrn / global_mean / 6 | 0.5494 | -0.0007 | -0.00354 | 0.20 |
| v2_continuous_overload / hrrn / global_mean / 7 | 0.6297 | -0.0007 | -0.003435 | 0.20 |
| v2_continuous_overload / hrrn / global_mean / 8 | 0.5984 | -0.0005 | -0.003478 | 0.14 |
| v2_continuous_overload / hrrn / global_mean / 9 | 0.5683 | -0.0002 | -0.004525 | 0.04 |
| v2_continuous_overload / hrrn / noisy_0.3 / 0 | 0.8117 | -0.0004 | -0.003308 | 0.12 |
| v2_continuous_overload / hrrn / noisy_0.3 / 1 | 0.8439 | -0.0003 | -0.003117 | 0.10 |
| v2_continuous_overload / hrrn / noisy_0.3 / 2 | 0.8607 | -0.0003 | -0.002365 | 0.13 |
| v2_continuous_overload / hrrn / noisy_0.3 / 3 | 0.8323 | -0.0003 | -0.002401 | 0.12 |
| v2_continuous_overload / hrrn / noisy_0.3 / 4 | 0.8523 | -0.0006 | -0.003651 | 0.16 |
| v2_continuous_overload / hrrn / noisy_0.3 / 5 | 0.8622 | -0.0004 | -0.002593 | 0.15 |
| v2_continuous_overload / hrrn / noisy_0.3 / 6 | 0.8484 | -0.0003 | -0.002212 | 0.14 |
| v2_continuous_overload / hrrn / noisy_0.3 / 7 | 0.8433 | -0.0006 | -0.003034 | 0.20 |
| v2_continuous_overload / hrrn / noisy_0.3 / 8 | 0.3181 | -0.0001 | -0.002226 | 0.04 |
| v2_continuous_overload / hrrn / noisy_0.3 / 9 | 0.831 | -0.0003 | -0.002332 | 0.13 |
| v2_continuous_overload / hrrn / noisy_0.6 / 0 | 0.7545 | 0.0014 | -0.010432 | -0.13 |
| v2_continuous_overload / hrrn / noisy_0.6 / 1 | 0.8114 | -0.0006 | -0.003854 | 0.16 |
| v2_continuous_overload / hrrn / noisy_0.6 / 2 | 0.8378 | -0.0003 | -0.002341 | 0.13 |
| v2_continuous_overload / hrrn / noisy_0.6 / 3 | 0.7799 | -0.0007 | -0.002809 | 0.25 |
| v2_continuous_overload / hrrn / noisy_0.6 / 4 | 0.8186 | -0.0004 | -0.003589 | 0.11 |
| v2_continuous_overload / hrrn / noisy_0.6 / 5 | 0.819 | -0.0005 | -0.002809 | 0.18 |
| v2_continuous_overload / hrrn / noisy_0.6 / 6 | 0.7961 | -0.0002 | -0.00219 | 0.09 |
| v2_continuous_overload / hrrn / noisy_0.6 / 7 | 0.8268 | -0.0006 | -0.003047 | 0.20 |
| v2_continuous_overload / hrrn / noisy_0.6 / 8 | 0.7872 | -0.0007 | -0.002505 | 0.28 |
| v2_continuous_overload / hrrn / noisy_0.6 / 9 | 0.7919 | -0.0003 | -0.002327 | 0.13 |
| v2_continuous_overload / hrrn / noisy_1.0 / 0 | 0.7716 | -0.0003 | -0.002749 | 0.11 |
| v2_continuous_overload / hrrn / noisy_1.0 / 1 | 0.7113 | -0.0007 | -0.003984 | 0.18 |
| v2_continuous_overload / hrrn / noisy_1.0 / 2 | 0.7793 | -0.0011 | -0.002578 | 0.43 |
| v2_continuous_overload / hrrn / noisy_1.0 / 3 | 0.7504 | -0.0005 | -0.002915 | 0.17 |
| v2_continuous_overload / hrrn / noisy_1.0 / 4 | 0.7766 | -0.0006 | -0.003964 | 0.15 |
| v2_continuous_overload / hrrn / noisy_1.0 / 5 | 0.7374 | -0.0006 | -0.002685 | 0.22 |
| v2_continuous_overload / hrrn / noisy_1.0 / 6 | 0.7214 | -0.0002 | -0.002531 | 0.08 |
| v2_continuous_overload / hrrn / noisy_1.0 / 7 | 0.6969 | -0.002 | -0.003964 | 0.50 |
| v2_continuous_overload / hrrn / noisy_1.0 / 8 | 0.7499 | -0.0004 | -0.002441 | 0.16 |
| v2_continuous_overload / hrrn / noisy_1.0 / 9 | 0.743 | -0.0004 | -0.003596 | 0.11 |
| v2_continuous_overload / hrrn / oracle / 0 | 0.8427 | -0.0005 | -0.003432 | 0.15 |
| v2_continuous_overload / hrrn / oracle / 1 | 0.8755 | -0.0001 | -0.004064 | 0.02 |
| v2_continuous_overload / hrrn / oracle / 2 | 0.9031 | -0.0001 | -0.002255 | 0.04 |
| v2_continuous_overload / hrrn / oracle / 3 | 0.8422 | -0.0002 | -0.00243 | 0.08 |
| v2_continuous_overload / hrrn / oracle / 4 | 0.8745 | -0.0004 | -0.003345 | 0.12 |
| v2_continuous_overload / hrrn / oracle / 5 | 0.8911 | -0.0003 | -0.002851 | 0.11 |
| v2_continuous_overload / hrrn / oracle / 6 | 0.8789 | -0.0002 | -0.002322 | 0.09 |
| v2_continuous_overload / hrrn / oracle / 7 | 0.8913 | -0.0003 | -0.002726 | 0.11 |
| v2_continuous_overload / hrrn / oracle / 8 | 0.888 | -0.0002 | -0.002393 | 0.08 |
| v2_continuous_overload / hrrn / oracle / 9 | 0.8866 | -0.0002 | -0.00235 | 0.09 |
| v2_continuous_overload / hrrn / sliding / 0 | 0.5111 | -0.0014 | -0.003712 | 0.38 |
| v2_continuous_overload / hrrn / sliding / 1 | 0.4132 | -0.0028 | -0.006849 | 0.41 |
| v2_continuous_overload / hrrn / sliding / 2 | 0.5554 | -0.0007 | -0.003547 | 0.20 |
| v2_continuous_overload / hrrn / sliding / 3 | 0.5003 | -0.0003 | -0.004385 | 0.07 |
| v2_continuous_overload / hrrn / sliding / 4 | 0.5527 | -0.0008 | -0.00421 | 0.19 |
| v2_continuous_overload / hrrn / sliding / 5 | 0.6048 | -0.0001 | -0.003152 | 0.03 |
| v2_continuous_overload / hrrn / sliding / 6 | 0.5722 | -0.0003 | -0.003305 | 0.09 |
| v2_continuous_overload / hrrn / sliding / 7 | 0.5812 | -0.0011 | -0.003542 | 0.31 |
| v2_continuous_overload / hrrn / sliding / 8 | 0.587 | -0.0005 | -0.002872 | 0.17 |
| v2_continuous_overload / hrrn / sliding / 9 | 0.574 | -0.0015 | -0.003969 | 0.38 |
| v2_continuous_overload / shortest / calibrated / 0 | 0.2979 | -0.001 | -0.002281 | 0.44 |
| v2_continuous_overload / shortest / calibrated / 1 | 0.2524 | -0.0005 | -0.002701 | 0.19 |
| v2_continuous_overload / shortest / calibrated / 2 | 0.2983 | -0.0002 | -0.001531 | 0.13 |
| v2_continuous_overload / shortest / calibrated / 3 | 0.3123 | -0.0004 | -0.001108 | 0.36 |
| v2_continuous_overload / shortest / calibrated / 4 | 0.2463 | 0.0001 | -0.001322 | -0.08 |
| v2_continuous_overload / shortest / calibrated / 5 | 0.2959 | -0.0004 | -0.001422 | 0.28 |
| v2_continuous_overload / shortest / calibrated / 6 | 0.2712 | -0.0 | -0.001101 | 0.00 |
| v2_continuous_overload / shortest / calibrated / 7 | 0.2687 | -0.0004 | -0.0013 | 0.31 |
| v2_continuous_overload / shortest / calibrated / 8 | 0.3741 | -0.0004 | -0.001615 | 0.25 |
| v2_continuous_overload / shortest / calibrated / 9 | 0.2087 | -0.0007 | -0.003534 | 0.20 |
| v2_continuous_overload / shortest / global_mean / 0 | 0.5311 | -0.0019 | -0.00662 | 0.29 |
| v2_continuous_overload / shortest / global_mean / 1 | 0.5684 | -0.0005 | -0.004649 | 0.11 |
| v2_continuous_overload / shortest / global_mean / 2 | 0.5282 | -0.001 | -0.006035 | 0.17 |
| v2_continuous_overload / shortest / global_mean / 3 | 0.6001 | -0.001 | -0.004438 | 0.23 |
| v2_continuous_overload / shortest / global_mean / 4 | 0.5657 | -0.0015 | -0.005036 | 0.30 |
| v2_continuous_overload / shortest / global_mean / 5 | 0.6369 | -0.0003 | -0.003334 | 0.09 |
| v2_continuous_overload / shortest / global_mean / 6 | 0.5625 | -0.0004 | -0.003175 | 0.13 |
| v2_continuous_overload / shortest / global_mean / 7 | 0.6171 | -0.0008 | -0.003493 | 0.23 |
| v2_continuous_overload / shortest / global_mean / 8 | 0.6104 | -0.0005 | -0.003126 | 0.16 |
| v2_continuous_overload / shortest / global_mean / 9 | 0.5806 | -0.001 | -0.00412 | 0.24 |
| v2_continuous_overload / shortest / noisy_0.3 / 0 | 0.5839 | -0.0001 | -0.001245 | 0.08 |
| v2_continuous_overload / shortest / noisy_0.3 / 1 | 0.6431 | 0.0001 | -0.000832 | -0.12 |
| v2_continuous_overload / shortest / noisy_0.3 / 2 | 0.6746 | -0.0 | -0.000883 | 0.00 |
| v2_continuous_overload / shortest / noisy_0.3 / 3 | 0.6871 | 0.0 | -0.001347 | -0.00 |
| v2_continuous_overload / shortest / noisy_0.3 / 4 | 0.7165 | -0.0001 | -0.00163 | 0.06 |
| v2_continuous_overload / shortest / noisy_0.3 / 5 | 0.7259 | 0.0 | -0.001249 | -0.00 |
| v2_continuous_overload / shortest / noisy_0.3 / 6 | 0.6698 | 0.0 | -0.000828 | -0.00 |
| v2_continuous_overload / shortest / noisy_0.3 / 7 | 0.6897 | -0.0001 | -0.001051 | 0.10 |
| v2_continuous_overload / shortest / noisy_0.3 / 8 | 0.6752 | 0.0 | -0.001029 | -0.00 |
| v2_continuous_overload / shortest / noisy_0.3 / 9 | 0.6112 | 0.0 | -0.000643 | -0.00 |
| v2_continuous_overload / shortest / noisy_0.6 / 0 | 0.6571 | -0.0001 | -0.002268 | 0.04 |
| v2_continuous_overload / shortest / noisy_0.6 / 1 | 0.6629 | -0.0 | -0.001277 | 0.00 |
| v2_continuous_overload / shortest / noisy_0.6 / 2 | 0.7078 | 0.0001 | -0.000923 | -0.11 |
| v2_continuous_overload / shortest / noisy_0.6 / 3 | 0.7249 | -0.0 | -0.001315 | 0.00 |
| v2_continuous_overload / shortest / noisy_0.6 / 4 | 0.7528 | -0.0001 | -0.001955 | 0.05 |
| v2_continuous_overload / shortest / noisy_0.6 / 5 | 0.7061 | -0.0001 | -0.0012 | 0.08 |
| v2_continuous_overload / shortest / noisy_0.6 / 6 | 0.6882 | -0.0 | -0.001018 | 0.00 |
| v2_continuous_overload / shortest / noisy_0.6 / 7 | 0.687 | 0.0 | -0.001057 | -0.00 |
| v2_continuous_overload / shortest / noisy_0.6 / 8 | 0.7219 | -0.0 | -0.001369 | 0.00 |
| v2_continuous_overload / shortest / noisy_0.6 / 9 | 0.6706 | 0.0 | -0.000907 | -0.00 |
| v2_continuous_overload / shortest / noisy_1.0 / 0 | 0.6451 | -0.0002 | -0.001411 | 0.14 |
| v2_continuous_overload / shortest / noisy_1.0 / 1 | 0.7017 | -0.0002 | -0.001604 | 0.12 |
| v2_continuous_overload / shortest / noisy_1.0 / 2 | 0.7221 | -0.0003 | -0.001368 | 0.22 |
| v2_continuous_overload / shortest / noisy_1.0 / 3 | 0.6885 | -0.0002 | -0.001743 | 0.11 |
| v2_continuous_overload / shortest / noisy_1.0 / 4 | 0.6717 | -0.0002 | -0.001942 | 0.10 |
| v2_continuous_overload / shortest / noisy_1.0 / 5 | 0.6939 | -0.0001 | -0.001385 | 0.07 |
| v2_continuous_overload / shortest / noisy_1.0 / 6 | 0.6938 | 0.0001 | -0.001462 | -0.07 |
| v2_continuous_overload / shortest / noisy_1.0 / 7 | 0.6946 | -0.0001 | -0.001507 | 0.07 |
| v2_continuous_overload / shortest / noisy_1.0 / 8 | 0.6953 | -0.0001 | -0.001232 | 0.08 |
| v2_continuous_overload / shortest / noisy_1.0 / 9 | 0.6787 | -0.0 | -0.001187 | 0.00 |
| v2_continuous_overload / shortest / oracle / 0 | 0.574 | -0.0 | -0.000791 | 0.00 |
| v2_continuous_overload / shortest / oracle / 1 | 0.6085 | 0.0001 | -0.000836 | -0.12 |
| v2_continuous_overload / shortest / oracle / 2 | 0.6575 | 0.0001 | -0.000706 | -0.14 |
| v2_continuous_overload / shortest / oracle / 3 | 0.7131 | 0.0001 | -0.001397 | -0.07 |
| v2_continuous_overload / shortest / oracle / 4 | 0.7149 | 0.0 | -0.001827 | -0.00 |
| v2_continuous_overload / shortest / oracle / 5 | 0.7038 | -0.0 | -0.001207 | 0.00 |
| v2_continuous_overload / shortest / oracle / 6 | 0.6642 | -0.0 | -0.000971 | 0.00 |
| v2_continuous_overload / shortest / oracle / 7 | 0.6363 | 0.0 | -0.00071 | -0.00 |
| v2_continuous_overload / shortest / oracle / 8 | 0.6866 | 0.0 | -0.001188 | -0.00 |
| v2_continuous_overload / shortest / oracle / 9 | 0.5929 | 0.0 | -0.000617 | -0.00 |
| v2_continuous_overload / shortest / sliding / 0 | 0.3069 | -0.0016 | -0.00308 | 0.52 |
| v2_continuous_overload / shortest / sliding / 1 | 0.2826 | -0.0004 | -0.002993 | 0.13 |
| v2_continuous_overload / shortest / sliding / 2 | 0.3656 | -0.0003 | -0.001633 | 0.18 |
| v2_continuous_overload / shortest / sliding / 3 | 0.306 | -0.0002 | -0.00193 | 0.10 |
| v2_continuous_overload / shortest / sliding / 4 | 0.3777 | -0.0006 | -0.00373 | 0.16 |
| v2_continuous_overload / shortest / sliding / 5 | 0.3443 | -0.0003 | -0.001475 | 0.20 |
| v2_continuous_overload / shortest / sliding / 6 | 0.331 | -0.0001 | -0.00186 | 0.05 |
| v2_continuous_overload / shortest / sliding / 7 | 0.3336 | 0.0001 | -0.001787 | -0.06 |
| v2_continuous_overload / shortest / sliding / 8 | 0.3905 | -0.0002 | -0.002025 | 0.10 |
| v2_continuous_overload / shortest / sliding / 9 | 0.3749 | -0.0011 | -0.002361 | 0.47 |
| v2_continuous_steady / fifo / global_mean / 0 | 0.6443 | 0.0004 | -0.008038 | -0.05 |
| v2_continuous_steady / fifo / global_mean / 1 | 0.8061 | -0.0007 | -0.005274 | 0.13 |
| v2_continuous_steady / fifo / global_mean / 2 | 0.7518 | -0.0002 | -0.003395 | 0.06 |
| v2_continuous_steady / fifo / global_mean / 3 | 0.9199 | -0.0004 | -0.004482 | 0.09 |
| v2_continuous_steady / fifo / global_mean / 4 | 0.7781 | -0.0009 | -0.004465 | 0.20 |
| v2_continuous_steady / fifo / global_mean / 5 | 0.9411 | -0.0007 | -0.00504 | 0.14 |
| v2_continuous_steady / fifo / global_mean / 6 | 0.6927 | -0.002 | -0.003442 | 0.58 |
| v2_continuous_steady / fifo / global_mean / 7 | 0.926 | -0.0003 | -0.004618 | 0.06 |
| v2_continuous_steady / fifo / global_mean / 8 | 0.8999 | -0.0003 | -0.004282 | 0.07 |
| v2_continuous_steady / fifo / global_mean / 9 | 0.7936 | -0.0014 | -0.005327 | 0.26 |
| v2_continuous_steady / hrrn / calibrated / 0 | 0.7145 | -0.0008 | -0.004973 | 0.16 |
| v2_continuous_steady / hrrn / calibrated / 1 | 0.8254 | -0.0006 | -0.00485 | 0.12 |
| v2_continuous_steady / hrrn / calibrated / 2 | 0.7694 | -0.0016 | -0.003624 | 0.44 |
| v2_continuous_steady / hrrn / calibrated / 3 | 0.9083 | -0.0004 | -0.004975 | 0.08 |
| v2_continuous_steady / hrrn / calibrated / 4 | 0.7335 | -0.0011 | -0.00479 | 0.23 |
| v2_continuous_steady / hrrn / calibrated / 5 | 0.9443 | -0.001 | -0.005012 | 0.20 |
| v2_continuous_steady / hrrn / calibrated / 6 | 0.7656 | -0.0009 | -0.003222 | 0.28 |
| v2_continuous_steady / hrrn / calibrated / 7 | 0.9229 | -0.0008 | -0.004172 | 0.19 |
| v2_continuous_steady / hrrn / calibrated / 8 | 0.8817 | -0.002 | -0.004433 | 0.45 |
| v2_continuous_steady / hrrn / calibrated / 9 | 0.7959 | -0.0005 | -0.00567 | 0.09 |
| v2_continuous_steady / hrrn / global_mean / 0 | 0.6553 | -0.0013 | -0.007847 | 0.17 |
| v2_continuous_steady / hrrn / global_mean / 1 | 0.8142 | -0.0007 | -0.005162 | 0.14 |
| v2_continuous_steady / hrrn / global_mean / 2 | 0.741 | -0.0008 | -0.004306 | 0.19 |
| v2_continuous_steady / hrrn / global_mean / 3 | 0.9207 | -0.0003 | -0.004684 | 0.06 |
| v2_continuous_steady / hrrn / global_mean / 4 | 0.749 | -0.0008 | -0.004745 | 0.17 |
| v2_continuous_steady / hrrn / global_mean / 5 | 0.9357 | -0.0008 | -0.004934 | 0.16 |
| v2_continuous_steady / hrrn / global_mean / 6 | 0.6662 | -0.0011 | -0.003337 | 0.33 |
| v2_continuous_steady / hrrn / global_mean / 7 | 0.9094 | -0.0006 | -0.004731 | 0.13 |
| v2_continuous_steady / hrrn / global_mean / 8 | 0.9037 | -0.0003 | -0.004357 | 0.07 |
| v2_continuous_steady / hrrn / global_mean / 9 | 0.8161 | -0.0011 | -0.004576 | 0.24 |
| v2_continuous_steady / hrrn / noisy_0.3 / 0 | 0.8999 | -0.001 | -0.0055 | 0.18 |
| v2_continuous_steady / hrrn / noisy_0.3 / 1 | 0.9224 | -0.0004 | -0.004761 | 0.08 |
| v2_continuous_steady / hrrn / noisy_0.3 / 2 | 0.8925 | -0.0004 | -0.003242 | 0.12 |
| v2_continuous_steady / hrrn / noisy_0.3 / 3 | 0.9381 | -0.0004 | -0.00485 | 0.08 |
| v2_continuous_steady / hrrn / noisy_0.3 / 4 | 0.8967 | -0.0003 | -0.00459 | 0.07 |
| v2_continuous_steady / hrrn / noisy_0.3 / 5 | 0.9437 | -0.0004 | -0.004795 | 0.08 |
| v2_continuous_steady / hrrn / noisy_0.3 / 6 | 0.8897 | -0.0003 | -0.003409 | 0.09 |
| v2_continuous_steady / hrrn / noisy_0.3 / 7 | 0.9541 | -0.0003 | -0.004355 | 0.07 |
| v2_continuous_steady / hrrn / noisy_0.3 / 8 | 0.9342 | -0.0003 | -0.004339 | 0.07 |
| v2_continuous_steady / hrrn / noisy_0.3 / 9 | 0.9173 | -0.0007 | -0.004086 | 0.17 |
| v2_continuous_steady / hrrn / noisy_0.6 / 0 | 0.8518 | -0.0005 | -0.005054 | 0.10 |
| v2_continuous_steady / hrrn / noisy_0.6 / 1 | 0.875 | -0.0002 | -0.004851 | 0.04 |
| v2_continuous_steady / hrrn / noisy_0.6 / 2 | 0.8305 | -0.0004 | -0.003124 | 0.13 |
| v2_continuous_steady / hrrn / noisy_0.6 / 3 | 0.9498 | -0.0003 | -0.004793 | 0.06 |
| v2_continuous_steady / hrrn / noisy_0.6 / 4 | 0.8733 | -0.0005 | -0.004623 | 0.11 |
| v2_continuous_steady / hrrn / noisy_0.6 / 5 | 0.9558 | -0.0003 | -0.004305 | 0.07 |
| v2_continuous_steady / hrrn / noisy_0.6 / 6 | 0.8739 | -0.0004 | -0.003073 | 0.13 |
| v2_continuous_steady / hrrn / noisy_0.6 / 7 | 0.9364 | -0.0004 | -0.004502 | 0.09 |
| v2_continuous_steady / hrrn / noisy_0.6 / 8 | 0.9327 | -0.0003 | -0.004306 | 0.07 |
| v2_continuous_steady / hrrn / noisy_0.6 / 9 | 0.885 | -0.0007 | -0.004247 | 0.16 |
| v2_continuous_steady / hrrn / noisy_1.0 / 0 | 0.8595 | -0.0008 | -0.005389 | 0.15 |
| v2_continuous_steady / hrrn / noisy_1.0 / 1 | 0.8921 | -0.0005 | -0.004852 | 0.10 |
| v2_continuous_steady / hrrn / noisy_1.0 / 2 | 0.8343 | -0.0007 | -0.004348 | 0.16 |
| v2_continuous_steady / hrrn / noisy_1.0 / 3 | 0.936 | -0.0002 | -0.004859 | 0.04 |
| v2_continuous_steady / hrrn / noisy_1.0 / 4 | 0.8366 | -0.0005 | -0.005183 | 0.10 |
| v2_continuous_steady / hrrn / noisy_1.0 / 5 | 0.9657 | -0.0002 | -0.00463 | 0.04 |
| v2_continuous_steady / hrrn / noisy_1.0 / 6 | 0.8373 | 0.0 | -0.003249 | -0.00 |
| v2_continuous_steady / hrrn / noisy_1.0 / 7 | 0.9506 | -0.0005 | -0.004384 | 0.11 |
| v2_continuous_steady / hrrn / noisy_1.0 / 8 | 0.9193 | -0.0003 | -0.004387 | 0.07 |
| v2_continuous_steady / hrrn / noisy_1.0 / 9 | 0.8959 | -0.0004 | -0.004683 | 0.09 |
| v2_continuous_steady / hrrn / oracle / 0 | 0.9042 | 0.0017 | -0.012957 | -0.13 |
| v2_continuous_steady / hrrn / oracle / 1 | 0.9236 | -0.0001 | -0.00476 | 0.02 |
| v2_continuous_steady / hrrn / oracle / 2 | 0.8895 | -0.0004 | -0.003184 | 0.13 |
| v2_continuous_steady / hrrn / oracle / 3 | 0.9446 | -0.0003 | -0.004982 | 0.06 |
| v2_continuous_steady / hrrn / oracle / 4 | 0.8794 | -0.0009 | -0.004624 | 0.19 |
| v2_continuous_steady / hrrn / oracle / 5 | 0.9589 | -0.0003 | -0.00432 | 0.07 |
| v2_continuous_steady / hrrn / oracle / 6 | 0.9111 | -0.0002 | -0.003579 | 0.06 |
| v2_continuous_steady / hrrn / oracle / 7 | 0.9514 | -0.0003 | -0.004556 | 0.07 |
| v2_continuous_steady / hrrn / oracle / 8 | 0.9448 | -0.0003 | -0.004171 | 0.07 |
| v2_continuous_steady / hrrn / oracle / 9 | 0.9179 | -0.0006 | -0.004667 | 0.13 |
| v2_continuous_steady / hrrn / sliding / 0 | 0.7299 | -0.0005 | -0.007963 | 0.06 |
| v2_continuous_steady / hrrn / sliding / 1 | 0.8469 | -0.0007 | -0.004882 | 0.14 |
| v2_continuous_steady / hrrn / sliding / 2 | 0.7768 | -0.0003 | -0.003163 | 0.09 |
| v2_continuous_steady / hrrn / sliding / 3 | 0.9035 | -0.0004 | -0.004938 | 0.08 |
| v2_continuous_steady / hrrn / sliding / 4 | 0.7235 | -0.001 | -0.004654 | 0.21 |
| v2_continuous_steady / hrrn / sliding / 5 | 0.6653 | -0.0003 | -0.00517 | 0.06 |
| v2_continuous_steady / hrrn / sliding / 6 | 0.7496 | -0.0002 | -0.003125 | 0.06 |
| v2_continuous_steady / hrrn / sliding / 7 | 0.9056 | -0.001 | -0.004663 | 0.21 |
| v2_continuous_steady / hrrn / sliding / 8 | 0.8724 | -0.0004 | -0.004369 | 0.09 |
| v2_continuous_steady / hrrn / sliding / 9 | 0.8037 | -0.0005 | -0.004379 | 0.11 |
| v2_continuous_steady / shortest / calibrated / 0 | 0.5845 | 0.0003 | -0.002388 | -0.13 |
| v2_continuous_steady / shortest / calibrated / 1 | 0.7918 | -0.0009 | -0.004297 | 0.21 |
| v2_continuous_steady / shortest / calibrated / 2 | 0.6249 | -0.0005 | -0.002417 | 0.21 |
| v2_continuous_steady / shortest / calibrated / 3 | 0.8575 | -0.0003 | -0.004933 | 0.06 |
| v2_continuous_steady / shortest / calibrated / 4 | 0.4139 | -0.0004 | -0.003356 | 0.12 |
| v2_continuous_steady / shortest / calibrated / 5 | 0.9368 | -0.0001 | -0.004358 | 0.02 |
| v2_continuous_steady / shortest / calibrated / 6 | 0.4607 | 0.0 | -0.001375 | -0.00 |
| v2_continuous_steady / shortest / calibrated / 7 | 0.9152 | -0.0004 | -0.004147 | 0.10 |
| v2_continuous_steady / shortest / calibrated / 8 | 0.7724 | -0.0001 | -0.003572 | 0.03 |
| v2_continuous_steady / shortest / calibrated / 9 | 0.4069 | -0.0002 | -0.003079 | 0.06 |
| v2_continuous_steady / shortest / global_mean / 0 | 0.6474 | 0.0005 | -0.007625 | -0.07 |
| v2_continuous_steady / shortest / global_mean / 1 | 0.7958 | -0.0006 | -0.005365 | 0.11 |
| v2_continuous_steady / shortest / global_mean / 2 | 0.7507 | -0.0015 | -0.003475 | 0.43 |
| v2_continuous_steady / shortest / global_mean / 3 | 0.9213 | -0.0007 | -0.005432 | 0.13 |
| v2_continuous_steady / shortest / global_mean / 4 | 0.7489 | -0.0005 | -0.004263 | 0.12 |
| v2_continuous_steady / shortest / global_mean / 5 | 0.9544 | -0.0003 | -0.004588 | 0.07 |
| v2_continuous_steady / shortest / global_mean / 6 | 0.6613 | -0.0006 | -0.003558 | 0.17 |
| v2_continuous_steady / shortest / global_mean / 7 | 0.9412 | -0.0003 | -0.004415 | 0.07 |
| v2_continuous_steady / shortest / global_mean / 8 | 0.8976 | -0.0002 | -0.004226 | 0.05 |
| v2_continuous_steady / shortest / global_mean / 9 | 0.8078 | -0.0004 | -0.004481 | 0.09 |
| v2_continuous_steady / shortest / noisy_0.3 / 0 | 0.9071 | -0.0004 | -0.004342 | 0.09 |
| v2_continuous_steady / shortest / noisy_0.3 / 1 | 0.9234 | -0.0003 | -0.004385 | 0.07 |
| v2_continuous_steady / shortest / noisy_0.3 / 2 | 0.8972 | -0.0003 | -0.003491 | 0.09 |
| v2_continuous_steady / shortest / noisy_0.3 / 3 | 0.9515 | -0.0004 | -0.004784 | 0.08 |
| v2_continuous_steady / shortest / noisy_0.3 / 4 | 0.9094 | -0.0002 | -0.004584 | 0.04 |
| v2_continuous_steady / shortest / noisy_0.3 / 5 | 0.9699 | -0.0004 | -0.004923 | 0.08 |
| v2_continuous_steady / shortest / noisy_0.3 / 6 | 0.8972 | -0.0002 | -0.003192 | 0.06 |
| v2_continuous_steady / shortest / noisy_0.3 / 7 | 0.9592 | -0.0002 | -0.004515 | 0.04 |
| v2_continuous_steady / shortest / noisy_0.3 / 8 | 0.9248 | -0.0011 | -0.004648 | 0.24 |
| v2_continuous_steady / shortest / noisy_0.3 / 9 | 0.9287 | -0.0003 | -0.003727 | 0.08 |
| v2_continuous_steady / shortest / noisy_0.6 / 0 | 0.8491 | -0.0002 | -0.011208 | 0.02 |
| v2_continuous_steady / shortest / noisy_0.6 / 1 | 0.8909 | -0.0002 | -0.004617 | 0.04 |
| v2_continuous_steady / shortest / noisy_0.6 / 2 | 0.8967 | -0.0003 | -0.002999 | 0.10 |
| v2_continuous_steady / shortest / noisy_0.6 / 3 | 0.9462 | -0.0005 | -0.00481 | 0.10 |
| v2_continuous_steady / shortest / noisy_0.6 / 4 | 0.8576 | -0.0004 | -0.004212 | 0.09 |
| v2_continuous_steady / shortest / noisy_0.6 / 5 | 0.9614 | -0.0 | -0.004325 | 0.00 |
| v2_continuous_steady / shortest / noisy_0.6 / 6 | 0.8801 | -0.0002 | -0.002813 | 0.07 |
| v2_continuous_steady / shortest / noisy_0.6 / 7 | 0.9632 | -0.0003 | -0.004577 | 0.07 |
| v2_continuous_steady / shortest / noisy_0.6 / 8 | 0.9229 | -0.0002 | -0.004046 | 0.05 |
| v2_continuous_steady / shortest / noisy_0.6 / 9 | 0.9158 | -0.0004 | -0.004258 | 0.09 |
| v2_continuous_steady / shortest / noisy_1.0 / 0 | 0.877 | -0.0006 | -0.006259 | 0.10 |
| v2_continuous_steady / shortest / noisy_1.0 / 1 | 0.8779 | -0.0003 | -0.004643 | 0.06 |
| v2_continuous_steady / shortest / noisy_1.0 / 2 | 0.7987 | 0.0001 | -0.003135 | -0.03 |
| v2_continuous_steady / shortest / noisy_1.0 / 3 | 0.9246 | -0.0002 | -0.0046 | 0.04 |
| v2_continuous_steady / shortest / noisy_1.0 / 4 | 0.8071 | -0.0006 | -0.003879 | 0.15 |
| v2_continuous_steady / shortest / noisy_1.0 / 5 | 0.9634 | -0.0001 | -0.004042 | 0.02 |
| v2_continuous_steady / shortest / noisy_1.0 / 6 | 0.886 | -0.0003 | -0.003521 | 0.09 |
| v2_continuous_steady / shortest / noisy_1.0 / 7 | 0.9261 | -0.0004 | -0.004039 | 0.10 |
| v2_continuous_steady / shortest / noisy_1.0 / 8 | 0.9191 | -0.0002 | -0.004586 | 0.04 |
| v2_continuous_steady / shortest / noisy_1.0 / 9 | 0.9074 | -0.0005 | -0.004249 | 0.12 |
| v2_continuous_steady / shortest / oracle / 0 | 0.9054 | -0.0004 | -0.005884 | 0.07 |
| v2_continuous_steady / shortest / oracle / 1 | 0.9286 | -0.0001 | -0.004222 | 0.02 |
| v2_continuous_steady / shortest / oracle / 2 | 0.9057 | -0.0003 | -0.003308 | 0.09 |
| v2_continuous_steady / shortest / oracle / 3 | 0.9561 | -0.0002 | -0.004897 | 0.04 |
| v2_continuous_steady / shortest / oracle / 4 | 0.8995 | -0.0004 | -0.004643 | 0.09 |
| v2_continuous_steady / shortest / oracle / 5 | 0.9559 | -0.0001 | -0.004217 | 0.02 |
| v2_continuous_steady / shortest / oracle / 6 | 0.9193 | -0.0002 | -0.003214 | 0.06 |
| v2_continuous_steady / shortest / oracle / 7 | 0.9691 | -0.0002 | -0.004433 | 0.05 |
| v2_continuous_steady / shortest / oracle / 8 | 0.9457 | -0.0004 | -0.004193 | 0.10 |
| v2_continuous_steady / shortest / oracle / 9 | 0.9177 | -0.0002 | -0.003485 | 0.06 |
| v2_continuous_steady / shortest / sliding / 0 | 0.4089 | 0.0003 | -0.002885 | -0.10 |
| v2_continuous_steady / shortest / sliding / 1 | 0.6851 | -0.0013 | -0.004198 | 0.31 |
| v2_continuous_steady / shortest / sliding / 2 | 0.6813 | 0.0001 | -0.002469 | -0.04 |
| v2_continuous_steady / shortest / sliding / 3 | 0.8404 | -0.0003 | -0.005004 | 0.06 |
| v2_continuous_steady / shortest / sliding / 4 | 0.4492 | -0.0009 | -0.005096 | 0.18 |
| v2_continuous_steady / shortest / sliding / 5 | 0.9345 | -0.0004 | -0.004562 | 0.09 |
| v2_continuous_steady / shortest / sliding / 6 | 0.3904 | -0.0001 | -0.001357 | 0.07 |
| v2_continuous_steady / shortest / sliding / 7 | 0.9303 | -0.0005 | -0.004587 | 0.11 |
| v2_continuous_steady / shortest / sliding / 8 | 0.499 | -0.0002 | -0.00298 | 0.07 |
| v2_continuous_steady / shortest / sliding / 9 | 0.5968 | -0.0007 | -0.005023 | 0.14 |

- 300 个运行上，蒙特卡洛偏差与一阶解析偏差之比的绝对值中位数为 0.10，范围 0.00~0.58，且符号并不一致。
- 解析式在 sigma 相对服务时间不可忽略时不可靠（最短请求的 sigma/s 可达 0.25，而 Jain 对整个分布非线性），并且没有体现“实测响应不小于实测服务”这一结构约束。因此正文只采用蒙特卡洛结果，解析值仅作量级参考。

## 七之三、Jain 的两类不确定度：种子间波动 vs 量化伪影

| 配置 | 种子数 | 记录 Jain 均值 | 种子间标准差 | 单次运行量化伪影标准差 |
| --- | --- | --- | --- | --- |
| v2_continuous_overload / fifo / global_mean | 10 | 0.5852 | 0.0328 | 0.0033 |
| v2_continuous_overload / hrrn / calibrated | 10 | 0.5530 | 0.0532 | 0.0047 |
| v2_continuous_overload / hrrn / global_mean | 10 | 0.5797 | 0.0322 | 0.0036 |
| v2_continuous_overload / hrrn / noisy_0.3 | 10 | 0.7904 | 0.1581 | 0.0009 |
| v2_continuous_overload / hrrn / noisy_0.6 | 10 | 0.8023 | 0.0238 | 0.0016 |
| v2_continuous_overload / hrrn / noisy_1.0 | 10 | 0.7438 | 0.0264 | 0.0027 |
| v2_continuous_overload / hrrn / oracle | 10 | 0.8774 | 0.0192 | 0.0008 |
| v2_continuous_overload / hrrn / sliding | 10 | 0.5452 | 0.0538 | 0.0033 |
| v2_continuous_overload / shortest / calibrated | 10 | 0.2826 | 0.0423 | 0.0030 |
| v2_continuous_overload / shortest / global_mean | 10 | 0.5801 | 0.0341 | 0.0034 |
| v2_continuous_overload / shortest / noisy_0.3 | 10 | 0.6677 | 0.0419 | 0.0007 |
| v2_continuous_overload / shortest / noisy_0.6 | 10 | 0.6979 | 0.0289 | 0.0009 |
| v2_continuous_overload / shortest / noisy_1.0 | 10 | 0.6885 | 0.0193 | 0.0010 |
| v2_continuous_overload / shortest / oracle | 10 | 0.6552 | 0.0483 | 0.0007 |
| v2_continuous_overload / shortest / sliding | 10 | 0.3413 | 0.0339 | 0.0023 |
| v2_continuous_steady / fifo / global_mean | 10 | 0.8154 | 0.0982 | 0.0031 |
| v2_continuous_steady / hrrn / calibrated | 10 | 0.8261 | 0.0787 | 0.0037 |
| v2_continuous_steady / hrrn / global_mean | 10 | 0.8111 | 0.0999 | 0.0033 |
| v2_continuous_steady / hrrn / noisy_0.3 | 10 | 0.9189 | 0.0221 | 0.0014 |
| v2_continuous_steady / hrrn / noisy_0.6 | 10 | 0.8964 | 0.0415 | 0.0016 |
| v2_continuous_steady / hrrn / noisy_1.0 | 10 | 0.8927 | 0.0469 | 0.0019 |
| v2_continuous_steady / hrrn / oracle | 10 | 0.9225 | 0.0257 | 0.0011 |
| v2_continuous_steady / hrrn / sliding | 10 | 0.7977 | 0.0783 | 0.0035 |
| v2_continuous_steady / shortest / calibrated | 10 | 0.6765 | 0.1948 | 0.0020 |
| v2_continuous_steady / shortest / global_mean | 10 | 0.8126 | 0.1068 | 0.0024 |
| v2_continuous_steady / shortest / noisy_0.3 | 10 | 0.9268 | 0.0245 | 0.0012 |
| v2_continuous_steady / shortest / noisy_0.6 | 10 | 0.9084 | 0.0385 | 0.0011 |
| v2_continuous_steady / shortest / noisy_1.0 | 10 | 0.8887 | 0.0496 | 0.0016 |
| v2_continuous_steady / shortest / oracle | 10 | 0.9303 | 0.0235 | 0.0009 |
| v2_continuous_steady / shortest / sliding | 10 | 0.6416 | 0.1972 | 0.0027 |

- 种子间标准差中位数 0.0417、最大 0.1972；单次运行量化伪影标准差中位数 0.0019、最大 0.0047。
- 配置级伪影标准差与种子间标准差之比：中位数 0.041、最大 0.112；比值 ≥ 0.5 的配置 0 个（共 30 个）。
- 机制：Jain 由最大的 slowdown 主导，而 slowdown 的分母是最短请求的服务时间，只有 1~3 个节拍；分母变动一个节拍会让这些请求的 slowdown 变化 50%~100%，从而把 Jain 拉动 0.1 量级。
- 单次运行的最大偏移（逐请求独立相位，300 次运行）：中位 0.0104、P90 0.0328、最大 0.1613；超过 0.05 的 11 次（3.67%），超过 0.10 的 3 次（1.00%）。
- 结论：按 P90，单次 Jain 差异小于约 0.03 不应解释；最坏的单次偏移可达 0.16。
## 八、已判定对比的阈值余量（最坏情况：所有种子同向偏移）

| 配置 | 策略 | 判定 | 均值比 [带] | P95 比 [带] | 长 P99 比 [带] | 伪影可翻转 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | aging_shortest | mean_oriented_conditional_win | 0.8912 [0.8904, 0.8920] | 1.6984 [1.6775, 1.7196] | 2.1364 [2.1099, 2.1634] | 否 |
| v2_continuous_overload | hrrn | mean_oriented_conditional_win | 0.9248 [0.9240, 0.9256] | 1.1785 [1.1616, 1.1956] | 1.5643 [1.5426, 1.5864] | 否 |
| v2_continuous_overload | mlfq | no_clean_win | 1.0248 [1.0239, 1.0257] | 1.2673 [1.2497, 1.2851] | 1.3953 [1.3751, 1.4160] | 否 |
| v2_continuous_overload | oracle_shortest | mean_oriented_conditional_win | 0.5448 [0.5442, 0.5455] | 1.4411 [1.4222, 1.4602] | 2.1885 [2.1615, 2.2160] | 否 |
| v2_continuous_overload | shortest | mean_oriented_conditional_win | 0.8914 [0.8906, 0.8922] | 1.6891 [1.6683, 1.7102] | 2.1536 [2.1269, 2.1808] | 否 |
| v2_continuous_steady | aging_shortest | no_clean_win | 1.0175 [1.0142, 1.0207] | 1.1923 [1.1422, 1.2449] | 3.9415 [3.6759, 4.2390] | 否 |
| v2_continuous_steady | hrrn | no_clean_win | 0.9827 [0.9795, 0.9859] | 1.0141 [0.9680, 1.0624] ⚠ | 1.301 [1.1773, 1.4395] ⚠ | 是 |
| v2_continuous_steady | mlfq | no_clean_win | 1.225 [1.2214, 1.2286] | 1.4825 [1.4257, 1.5421] | 3.6187 [3.3705, 3.8968] | 否 |
| v2_continuous_steady | oracle_shortest | mean_oriented_conditional_win | 0.916 [0.9130, 0.9191] | 1.1409 [1.0919, 1.1923] | 2.5107 [2.3220, 2.7221] | 否 |
| v2_continuous_steady | shortest | no_clean_win | 0.9681 [0.9650, 0.9713] | 1.143 [1.0940, 1.1944] | 3.5383 [3.2944, 3.8116] | 否 |
| v2_continuous_long_heavy | aging_shortest | no_clean_win | 0.9588 [0.9578, 0.9598] | 1.663 [1.6410, 1.6853] | 2.4527 [2.4180, 2.4882] | 否 |
| v2_continuous_long_heavy | hrrn | no_clean_win | 0.9863 [0.9854, 0.9873] | 1.0764 [1.0593, 1.0938] | 1.7923 [1.7642, 1.8210] | 否 |
| v2_continuous_long_heavy | mlfq | no_clean_win | 0.9684 [0.9674, 0.9694] | 1.1147 [1.0973, 1.1324] | 1.2861 [1.2631, 1.3096] | 否 |
| v2_continuous_long_heavy | shortest | no_clean_win | 0.9585 [0.9575, 0.9594] | 1.6893 [1.6672, 1.7119] | 2.5504 [2.5147, 2.5868] | 否 |
| v2_continuous_short_heavy | aging_shortest | mean_oriented_conditional_win | 0.79 [0.7886, 0.7915] | 1.809 [1.7684, 1.8508] | 3.3138 [3.2407, 3.3895] | 否 |
| v2_continuous_short_heavy | hrrn | mean_oriented_conditional_win | 0.9226 [0.9211, 0.9242] | 1.2642 [1.2315, 1.2979] | 1.7658 [1.7190, 1.8144] | 否 |
| v2_continuous_short_heavy | mlfq | mean_oriented_conditional_win | 0.8479 [0.8464, 0.8494] | 1.4746 [1.4388, 1.5114] | 1.5001 [1.4577, 1.5440] | 否 |
| v2_continuous_short_heavy | shortest | mean_oriented_conditional_win | 0.7956 [0.7941, 0.7970] | 1.8795 [1.8379, 1.9224] | 3.311 [3.2379, 3.3866] | 否 |

⚠ 表示该比值的偏移带跨越预设阈值（均值 0.95、P95 1.05、长 P99 1.20），即在最坏情况下伪影足以改变这一项的达标与否；未标记表示该项对伪影稳健。
## 九、按变体统计的中位数截断（E1 运行级数据）

中位数恰好为 0 表示至少一半请求的该段耗时低于一个节拍，在当前时钟下不可分辨。

| 变体 | 运行数 | 通知延迟中位 | 记为 0 的运行 | 批次等待中位 | 记为 0 的运行 | 调度等待中位 | 记为 0 的运行 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| aging_shortest | 30 | 0.0 | 30 | 62.5 | 3 | 0.0 | 30 |
| batched | 25 | 0.0 | 25 | 4687.0 | 0 | 0.0 | 25 |
| bounded_fifo | 25 | 0.0 | 25 | 63.0 | 5 | 0.0 | 25 |
| fifo | 30 | 0.0 | 30 | 578.0 | 4 | 0.0 | 30 |
| hrrn | 30 | 0.0 | 30 | 398.5 | 3 | 0.0 | 30 |
| mlfq | 30 | 0.0 | 30 | 140.5 | 4 | 0.0 | 30 |
| notify | 25 | 0.0 | 25 | 0.0 | 14 | 703.0 | 0 |
| oracle_shortest | 20 | 0.0 | 20 | 31.0 | 6 | 0.0 | 20 |
| original | 25 | 797.0 | 0 | 0.0 | 21 | 688.0 | 0 |
| shortest | 30 | 0.0 | 30 | 70.5 | 4 | 0.0 | 30 |

