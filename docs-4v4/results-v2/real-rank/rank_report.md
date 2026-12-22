# 真实 API 上的估计器秩相关

纯离线分析，只读已有逐请求记录。每个运行按 `predicted_ms` 与实测 `service_ms`
计算 Spearman 秩相关、MAE 与 MAE/服务均值；估计器与策略取自该运行的
`experiment.json`（v2）或 `compact.json`（v3）。

| 结果根 | 估计器 | 策略 | 运行数 | 平均请求数 | MAE/服务 | 秩相关 |
| --- | --- | --- | --- | --- | --- | --- |
| docs-4v4/results-v2/real | sliding | aging_shortest | 1 | 40.0 | 0.2769 | 0.5088 |
| docs-4v4/results-v2/real | sliding | fifo | 2 | 40.0 | 0.2827 | 0.4281 |
| docs-4v4/results-v2/real | sliding | hrrn | 1 | 40.0 | 0.3053 | 0.1878 |
| docs-4v4/results-v2/real-v3 | calibrated | hrrn | 2 | 80.0 | 0.1164 | 0.6929 |
| docs-4v4/results-v2/real-v3 | calibrated | shortest | 2 | 80.0 | 0.1162 | 0.6707 |
| docs-4v4/results-v2/real-v3 | global_mean | fifo | 2 | 80.0 | 0.5417 | -0.1132 |
| docs-4v4/results-v2/real-v3 | sliding | hrrn | 2 | 80.0 | 0.2229 | 0.5927 |
| docs-4v4/results-v2/real-v7 | calibrated | hrrn | 2 | 80.0 | 0.4985 | -0.0349 |
| docs-4v4/results-v2/real-v7 | global_mean | fifo | 2 | 80.0 | 0.5559 | -0.1633 |
| docs-4v4/results-v2/real-v7 | sliding | hrrn | 2 | 80.0 | 0.5661 | -0.1903 |

## 逐运行明细

| 结果根 | 运行 | 估计器 | 策略 | n | 预测数 | 服务均值 ms | MAE ms | MAE/服务 | 秩相关 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| docs-4v4/results-v2/real | overload_policies/bounded_aging_shortest | sliding | aging_shortest | 40 | 40 | 8005.075 | 2216.623 | 0.2769 | 0.5088 |
| docs-4v4/results-v2/real | overload_policies/bounded_fifo | sliding | fifo | 40 | 40 | 8017.975 | 2484.547 | 0.3099 | 0.3303 |
| docs-4v4/results-v2/real | overload_policies/bounded_hrrn | sliding | hrrn | 40 | 40 | 8020.675 | 2448.618 | 0.3053 | 0.1878 |
| docs-4v4/results-v2/real | steady_mechanism/bounded_fifo | sliding | fifo | 40 | 40 | 8141.75 | 2080.426 | 0.2555 | 0.5258 |
| docs-4v4/results-v2/real-v3 | seed0/fifo | global_mean | fifo | 80 | 80 | 7652.725 | 3591.369 | 0.4693 | -0.0539 |
| docs-4v4/results-v2/real-v3 | seed0/hrrn_calibrated | calibrated | hrrn | 80 | 80 | 7462.888 | 878.455 | 0.1177 | 0.6644 |
| docs-4v4/results-v2/real-v3 | seed0/hrrn_sliding | sliding | hrrn | 80 | 80 | 7850.587 | 1543.83 | 0.1967 | 0.571 |
| docs-4v4/results-v2/real-v3 | seed0/shortest_calibrated | calibrated | shortest | 80 | 80 | 7577.975 | 863.801 | 0.114 | 0.5935 |
| docs-4v4/results-v2/real-v3 | seed1/fifo | global_mean | fifo | 80 | 80 | 6732.65 | 4134.644 | 0.6141 | -0.1725 |
| docs-4v4/results-v2/real-v3 | seed1/hrrn_calibrated | calibrated | hrrn | 80 | 80 | 6688.275 | 769.92 | 0.1151 | 0.7215 |
| docs-4v4/results-v2/real-v3 | seed1/hrrn_sliding | sliding | hrrn | 80 | 80 | 6718.562 | 1673.611 | 0.2491 | 0.6144 |
| docs-4v4/results-v2/real-v3 | seed1/shortest_calibrated | calibrated | shortest | 80 | 80 | 6842.163 | 809.438 | 0.1183 | 0.7479 |
| docs-4v4/results-v2/real-v7 | seed0/fifo | global_mean | fifo | 80 | 80 | 7395.1 | 3647.673 | 0.4933 | -0.1846 |
| docs-4v4/results-v2/real-v7 | seed0/hrrn_calibrated | calibrated | hrrn | 80 | 80 | 7281.3 | 3218.665 | 0.442 | -0.0305 |
| docs-4v4/results-v2/real-v7 | seed0/hrrn_sliding | sliding | hrrn | 80 | 80 | 7181.262 | 3559.223 | 0.4956 | -0.2762 |
| docs-4v4/results-v2/real-v7 | seed1/fifo | global_mean | fifo | 80 | 80 | 6474.025 | 4004.328 | 0.6185 | -0.1419 |
| docs-4v4/results-v2/real-v7 | seed1/hrrn_calibrated | calibrated | hrrn | 80 | 80 | 6616.012 | 3672.051 | 0.555 | -0.0393 |
| docs-4v4/results-v2/real-v7 | seed1/hrrn_sliding | sliding | hrrn | 80 | 80 | 6663.475 | 4242.013 | 0.6366 | -0.1044 |
