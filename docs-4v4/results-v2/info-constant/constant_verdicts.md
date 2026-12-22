# E2a 常数档判定

## 运行与完整性

- 运行数 40，delivered 与 requests 不一致 0 次，通知缺失 0、重复 0。
- 每次运行的预测值个数：[1]（常数档应恰为 1）。

## H2.5 常数档与同种子 FIFO 无差别（验证性）

判据：每次运行的 |Δ响应均值| ≤ 15.625 ms（一个打点节拍）。

- 结果：33/40 次满足，最大 |Δ| = 128.405 ms。
- 判定：**不通过**。

| 运行 | 常数值 ms | 响应均值 ms | FIFO 响应均值 ms | Δ ms | 一个节拍内 |
| --- | --- | --- | --- | --- | --- |
| v2_continuous_steady/shortest/constant/seed0 | 232.568 | 536.394 | 407.989 | 128.405 | 否 |
| v2_continuous_steady/hrrn/constant/seed0 | 232.568 | 413.783 | 407.989 | 5.794 | 是 |
| v2_continuous_steady/shortest/constant/seed1 | 243.362 | 293.2 | 292.978 | 0.222 | 是 |
| v2_continuous_steady/hrrn/constant/seed1 | 243.362 | 293.839 | 292.978 | 0.861 | 是 |
| v2_continuous_steady/shortest/constant/seed2 | 246.417 | 364.367 | 366.417 | -2.05 | 是 |
| v2_continuous_steady/hrrn/constant/seed2 | 246.417 | 364.928 | 366.417 | -1.489 | 是 |
| v2_continuous_steady/shortest/constant/seed3 | 230.184 | 251.989 | 252.461 | -0.472 | 是 |
| v2_continuous_steady/hrrn/constant/seed3 | 230.184 | 250.667 | 252.461 | -1.794 | 是 |
| v2_continuous_steady/shortest/constant/seed4 | 285.425 | 304.85 | 302.967 | 1.883 | 是 |
| v2_continuous_steady/hrrn/constant/seed4 | 285.425 | 304.939 | 302.967 | 1.972 | 是 |
| v2_continuous_steady/shortest/constant/seed5 | 242.195 | 245.194 | 246.8 | -1.606 | 是 |
| v2_continuous_steady/hrrn/constant/seed5 | 242.195 | 245.094 | 246.8 | -1.706 | 是 |
| v2_continuous_steady/shortest/constant/seed6 | 234.538 | 367.594 | 385.839 | -18.245 | 否 |
| v2_continuous_steady/hrrn/constant/seed6 | 234.538 | 369.856 | 385.839 | -15.983 | 否 |
| v2_continuous_steady/shortest/constant/seed7 | 227.609 | 252.533 | 255.239 | -2.706 | 是 |
| v2_continuous_steady/hrrn/constant/seed7 | 227.609 | 252.933 | 255.239 | -2.306 | 是 |
| v2_continuous_steady/shortest/constant/seed8 | 210.0 | 284.967 | 284.2 | 0.767 | 是 |
| v2_continuous_steady/hrrn/constant/seed8 | 210.0 | 284.35 | 284.2 | 0.15 | 是 |
| v2_continuous_steady/shortest/constant/seed9 | 213.945 | 316.833 | 320.328 | -3.495 | 是 |
| v2_continuous_steady/hrrn/constant/seed9 | 213.945 | 315.35 | 320.328 | -4.978 | 是 |
| v2_continuous_overload/shortest/constant/seed0 | 232.568 | 1304.144 | 1305.922 | -1.778 | 是 |
| v2_continuous_overload/hrrn/constant/seed0 | 232.568 | 1298.611 | 1305.922 | -7.311 | 是 |
| v2_continuous_overload/shortest/constant/seed1 | 243.362 | 1193.85 | 1215.444 | -21.594 | 否 |
| v2_continuous_overload/hrrn/constant/seed1 | 243.362 | 1196.15 | 1215.444 | -19.294 | 否 |
| v2_continuous_overload/shortest/constant/seed2 | 246.417 | 1419.789 | 1450.706 | -30.917 | 否 |
| v2_continuous_overload/hrrn/constant/seed2 | 246.417 | 1422.5 | 1450.706 | -28.206 | 否 |
| v2_continuous_overload/shortest/constant/seed3 | 230.184 | 924.517 | 933.956 | -9.439 | 是 |
| v2_continuous_overload/hrrn/constant/seed3 | 230.184 | 932.539 | 933.956 | -1.417 | 是 |
| v2_continuous_overload/shortest/constant/seed4 | 285.425 | 1152.644 | 1166.733 | -14.089 | 是 |
| v2_continuous_overload/hrrn/constant/seed4 | 285.425 | 1157.539 | 1166.733 | -9.194 | 是 |
| v2_continuous_overload/shortest/constant/seed5 | 242.195 | 974.839 | 977.622 | -2.783 | 是 |
| v2_continuous_overload/hrrn/constant/seed5 | 242.195 | 976.033 | 977.622 | -1.589 | 是 |
| v2_continuous_overload/shortest/constant/seed6 | 234.538 | 1147.672 | 1153.767 | -6.095 | 是 |
| v2_continuous_overload/hrrn/constant/seed6 | 234.538 | 1141.589 | 1153.767 | -12.178 | 是 |
| v2_continuous_overload/shortest/constant/seed7 | 227.609 | 896.028 | 900.533 | -4.505 | 是 |
| v2_continuous_overload/hrrn/constant/seed7 | 227.609 | 893.911 | 900.533 | -6.622 | 是 |
| v2_continuous_overload/shortest/constant/seed8 | 210.0 | 1160.244 | 1161.167 | -0.923 | 是 |
| v2_continuous_overload/hrrn/constant/seed8 | 210.0 | 1162.806 | 1161.167 | 1.639 | 是 |
| v2_continuous_overload/shortest/constant/seed9 | 213.945 | 1181.333 | 1185.656 | -4.323 | 是 |
| v2_continuous_overload/hrrn/constant/seed9 | 213.945 | 1183.244 | 1185.656 | -2.412 | 是 |

## H2.6 常数档优于 global_mean 档（验证性）

判据：同种子配对差（constant − global_mean）的 95% CI 不含 0，且方向为 constant 更好。

- 合并 40 对：均值差 -4.395 ms，95% CI [-13.879, 5.089]。
- 判定：**不通过**。

| 场景 | 策略 | n | 均值差 ms | 95% CI | CI 不含 0 | constant 更好 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | hrrn | 10 | -4.011 | [-8.856, 0.835] | 否 | 是 |
| v2_continuous_overload | shortest | 10 | -23.912 | [-53.856, 6.032] | 否 | 是 |
| v2_continuous_steady | hrrn | 10 | -0.925 | [-2.889, 1.039] | 否 | 是 |
| v2_continuous_steady | shortest | 10 | 11.268 | [-16.833, 39.37] | 否 | 否 |
