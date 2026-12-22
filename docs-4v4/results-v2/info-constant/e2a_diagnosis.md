# E2a 机制诊断：常数档的派发顺序与执行抖动

同场景同种子下，E2a 内部的 `shortest` 与 `hrrn` 两次独立运行按构造派发顺序相同（预测值全等时 `shortest` 取列表最前、`hrrn` 取等待最长者，两者都是最早到达的请求），因此它们的逐请求响应差是**纯执行抖动**；与 E2 的 FIFO 参照之差则是**机制 + 抖动**。两者量级相同即说明机制差异为零。

- 同种子 shortest↔hrrn 逐请求 |Δ响应| 的格内均值：中位 8.956 ms，最大 129.222 ms
- 与 E2 FIFO 参照逐请求 |Δ响应| 的格内均值：中位 10.291 ms，最大 135.428 ms

| 运行 | 保真度均值/最大 | >1.05 请求数 | vs 同种子兄弟运行 均值/中位/最大 | vs E2 FIFO 均值/中位/最大 | FIFO 保真度均值/最大 |
| --- | --- | --- | --- | --- | --- |
| v2_continuous_overload/hrrn/constant/seed0 | 1.0026/1.229 | 26 | -5.533/15.0/156.0 | -7.311/15.0/171.0 | 1.009/1.1906 |
| v2_continuous_overload/hrrn/constant/seed1 | 1.0068/1.2849 | 25 | 2.3/1.0/140.0 | -19.294/16.0/109.0 | 1.012/1.1752 |
| v2_continuous_overload/hrrn/constant/seed2 | 1.0023/1.1885 | 20 | 2.711/1.0/32.0 | -28.206/31.0/141.0 | 1.0042/1.1697 |
| v2_continuous_overload/hrrn/constant/seed3 | 1.0023/1.1469 | 27 | 8.022/15.0/78.0 | -1.417/15.0/94.0 | 1.0057/1.2977 |
| v2_continuous_overload/hrrn/constant/seed4 | 1.0063/1.1942 | 30 | 4.894/1.0/155.0 | -9.194/16.0/79.0 | 1.0063/1.2204 |
| v2_continuous_overload/hrrn/constant/seed5 | 1.0092/1.1625 | 29 | 1.194/15.0/110.0 | -1.589/1.0/125.0 | 1.0091/1.1797 |
| v2_continuous_overload/hrrn/constant/seed6 | 1.0033/1.1225 | 23 | -6.083/15.0/78.0 | -12.178/16.0/79.0 | 1.005/1.2211 |
| v2_continuous_overload/hrrn/constant/seed7 | 1.0097/1.2093 | 26 | -2.117/15.0/110.0 | -6.622/15.0/63.0 | 0.9976/1.1761 |
| v2_continuous_overload/hrrn/constant/seed8 | 1.008/1.1807 | 34 | 2.561/0.0/125.0 | 1.639/15.0/125.0 | 1.0071/1.1619 |
| v2_continuous_overload/hrrn/constant/seed9 | 1.0096/1.2364 | 32 | 1.911/15.0/125.0 | -2.411/1.0/140.0 | 1.0068/1.2364 |
| v2_continuous_overload/shortest/constant/seed0 | 1.0094/1.3123 | 28 | 5.533/15.0/156.0 | -1.778/15.0/94.0 | 1.009/1.1906 |
| v2_continuous_overload/shortest/constant/seed1 | 1.0048/1.1752 | 24 | -2.3/1.0/140.0 | -21.594/16.0/93.0 | 1.012/1.1752 |
| v2_continuous_overload/shortest/constant/seed2 | 1.0046/1.1697 | 23 | -2.711/1.0/32.0 | -30.917/31.0/125.0 | 1.0042/1.1697 |
| v2_continuous_overload/shortest/constant/seed3 | 1.0042/1.2977 | 31 | -8.022/15.0/78.0 | -9.439/15.0/94.0 | 1.0057/1.2977 |
| v2_continuous_overload/shortest/constant/seed4 | 1.0076/1.3111 | 27 | -4.894/1.0/155.0 | -14.089/16.0/156.0 | 1.0063/1.2204 |
| v2_continuous_overload/shortest/constant/seed5 | 1.0054/1.2212 | 25 | -1.194/15.0/110.0 | -2.783/15.0/109.0 | 1.0091/1.1797 |
| v2_continuous_overload/shortest/constant/seed6 | 1.0097/1.1492 | 27 | 6.083/15.0/78.0 | -6.094/15.0/63.0 | 1.005/1.2211 |
| v2_continuous_overload/shortest/constant/seed7 | 1.0058/1.2308 | 21 | 2.117/15.0/110.0 | -4.506/16.0/125.0 | 0.9976/1.1761 |
| v2_continuous_overload/shortest/constant/seed8 | 1.0058/1.2047 | 33 | -2.561/0.0/125.0 | -0.922/1.0/48.0 | 1.0071/1.1619 |
| v2_continuous_overload/shortest/constant/seed9 | 1.0066/1.2147 | 25 | -1.911/15.0/125.0 | -4.322/1.0/63.0 | 1.0068/1.2364 |
| v2_continuous_steady/hrrn/constant/seed0 | 1.0076/1.1906 | 28 | -122.611/141.0/344.0 | 5.794/1.0/48.0 | 1.0097/1.3123 |
| v2_continuous_steady/hrrn/constant/seed1 | 1.0092/1.1409 | 30 | 0.639/1.0/31.0 | 0.861/0.0/32.0 | 1.0082/1.1409 |
| v2_continuous_steady/hrrn/constant/seed2 | 1.006/1.1885 | 19 | 0.561/1.0/31.0 | -1.489/1.0/32.0 | 1.008/1.2115 |
| v2_continuous_steady/hrrn/constant/seed3 | 1.0112/1.2714 | 37 | -1.322/15.0/32.0 | -1.794/0.0/93.0 | 1.0156/1.2714 |
| v2_continuous_steady/hrrn/constant/seed4 | 1.0073/1.2401 | 31 | 0.089/1.0/77.0 | 1.972/1.0/63.0 | 1.0098/1.163 |
| v2_continuous_steady/hrrn/constant/seed5 | 0.9963/1.1667 | 21 | -0.1/1.0/32.0 | -1.706/1.0/31.0 | 0.9988/1.2096 |
| v2_continuous_steady/hrrn/constant/seed6 | 1.0073/1.1715 | 29 | 2.261/1.0/47.0 | -15.983/15.0/421.0 | 1.0155/2.5345 |
| v2_continuous_steady/hrrn/constant/seed7 | 1.0049/1.2475 | 23 | 0.4/1.0/31.0 | -2.306/0.0/31.0 | 1.0057/1.1447 |
| v2_continuous_steady/hrrn/constant/seed8 | 1.0022/1.1619 | 33 | -0.617/0.0/17.0 | 0.15/1.0/32.0 | 1.0047/1.1842 |
| v2_continuous_steady/hrrn/constant/seed9 | 1.012/1.2868 | 35 | -1.483/1.0/32.0 | -4.978/15.0/63.0 | 1.0101/1.2147 |
| v2_continuous_steady/shortest/constant/seed0 | 1.0336/2.9999 | 30 | 122.611/141.0/344.0 | 128.406/156.0/344.0 | 1.0097/1.3123 |
| v2_continuous_steady/shortest/constant/seed1 | 1.002/1.3228 | 22 | -0.639/1.0/31.0 | 0.222/1.0/47.0 | 1.0082/1.1409 |
| v2_continuous_steady/shortest/constant/seed2 | 1.0022/1.2215 | 19 | -0.561/1.0/31.0 | -2.05/1.0/31.0 | 1.008/1.2115 |
| v2_continuous_steady/shortest/constant/seed3 | 1.0/1.2977 | 19 | 1.322/15.0/32.0 | -0.472/1.0/95.0 | 1.0156/1.2714 |
| v2_continuous_steady/shortest/constant/seed4 | 1.0082/1.3111 | 26 | -0.089/1.0/77.0 | 1.883/1.0/17.0 | 1.0098/1.163 |
| v2_continuous_steady/shortest/constant/seed5 | 1.006/1.1671 | 24 | 0.1/1.0/32.0 | -1.606/1.0/31.0 | 0.9988/1.2096 |
| v2_continuous_steady/shortest/constant/seed6 | 1.0047/1.1851 | 28 | -2.261/1.0/47.0 | -18.244/15.0/422.0 | 1.0155/2.5345 |
| v2_continuous_steady/shortest/constant/seed7 | 1.0083/1.2021 | 25 | -0.4/1.0/31.0 | -2.706/15.0/32.0 | 1.0057/1.1447 |
| v2_continuous_steady/shortest/constant/seed8 | 1.0004/1.1654 | 31 | 0.617/0.0/17.0 | 0.767/1.0/31.0 | 1.0047/1.1842 |
| v2_continuous_steady/shortest/constant/seed9 | 0.9971/1.2147 | 20 | 1.483/1.0/32.0 | -3.494/15.0/48.0 | 1.0101/1.2147 |
