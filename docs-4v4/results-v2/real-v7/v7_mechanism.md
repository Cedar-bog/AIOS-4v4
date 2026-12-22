# E7 运行后机制分析（运行后追加，非预注册）

由 `python -m benchmark.real_v7_mechanism` 生成。只读 v3/v7 结果，不发起任何网络调用。

冻结标定：200 条样本，斜率 -1.6179 ms/token，截距 {'32': 1396.1, '128': 1892.5, '2048': 10506.2}；flat `max_tokens=1600` 落在档位 2048。

## S1 H7.6 运行前预测的逐位复现（seed0，纯先验）

| 场景 | 字段 | 预注册值 | 复算值 | 差 | 结果 |
| --- | --- | --- | --- | --- | --- |
| v3 | min | 515.6 | 515.6 | 0.0 | 一致 |
| v3 | max | 10308.8 | 10308.8 | 0.0 | 一致 |
| v3 | range | 9793.2 | 9793.2 | 0.0 | 一致 |
| v3 | class_mean.long | 9872.8 | 9872.8 | 0.0 | 一致 |
| v3 | class_mean.medium | 1212.4 | 1212.4 | 0.0 | 一致 |
| v3 | class_mean.short | 932.9 | 932.9 | 0.0 | 一致 |
| v7 | min | 8529.1 | 8529.1 | 0.0 | 一致 |
| v7 | max | 10318.5 | 10318.5 | 0.0 | 一致 |
| v7 | range | 1789.4 | 1789.4 | 0.0 | 一致 |
| v7 | class_mean.long | 9872.8 | 9872.8 | 0.0 | 一致 |
| v7 | class_mean.medium | 9826.2 | 9826.2 | 0.0 | 一致 |
| v7 | class_mean.short | 10043.0 | 10043.0 | 0.0 | 一致 |

- H7.6 的先验数字全部复现：**True**。
- 口径提醒：这些是**纯先验**（`prior()`，不含在线收缩），不是实测 `predicted_ms`。

## S2 先验与实测预测的差（在线收缩）

| 运行 | 对齐条数 | 先验==实测 | 平均 |差| | 最大 |差| |
| --- | --- | --- | --- | --- |
| v3 seed0/hrrn_calibrated | 80 | 0 | 309.7 | 893.9 |
| v3 seed1/hrrn_calibrated | 80 | 0 | 157.6 | 876.2 |
| v7 seed0/hrrn_calibrated | 80 | 0 | 1731.6 | 2785.5 |
| v7 seed1/hrrn_calibrated | 80 | 0 | 2143.0 | 4356.2 |

`CalibratedPredictor.predict = (Σ样本 + prior_strength·先验)/(n + prior_strength)`，
因此实测预测会随已完成请求在线偏离先验；两者不可混用。

## S3 预测值与服务时间的秩相关

| 运行 | Spearman(预测, 服务) | MAE/服务均值 |
| --- | --- | --- |
| v3 seed0/fifo | -0.0539 | 0.4693 |
| v3 seed0/hrrn_calibrated | 0.6644 | 0.1177 |
| v3 seed0/hrrn_sliding | 0.571 | 0.1967 |
| v3 seed0/shortest_calibrated | 0.5935 | 0.114 |
| v3 seed1/fifo | -0.1725 | 0.6141 |
| v3 seed1/hrrn_calibrated | 0.7215 | 0.1151 |
| v3 seed1/hrrn_sliding | 0.6144 | 0.2491 |
| v3 seed1/shortest_calibrated | 0.7479 | 0.1183 |
| v7 seed0/fifo | -0.1846 | 0.4933 |
| v7 seed0/hrrn_calibrated | -0.0305 | 0.442 |
| v7 seed0/hrrn_sliding | -0.2762 | 0.4956 |
| v7 seed1/fifo | -0.1419 | 0.6185 |
| v7 seed1/hrrn_calibrated | -0.0393 | 0.555 |
| v7 seed1/hrrn_sliding | -0.1044 | 0.6366 |

## S4 分类别均值（hrrn_calibrated）

| 运行 | 类别 | 先验均值 | 实测预测均值 | 服务均值 |
| --- | --- | --- | --- | --- |
| v3 seed0/hrrn_calibrated | long | 9872.8 | 9718.3 | 9775.2 |
| v3 seed0/hrrn_calibrated | medium | 1212.4 | 1147.0 | 981.9 |
| v3 seed0/hrrn_calibrated | short | 932.9 | 913.7 | 946.0 |
| v3 seed1/hrrn_calibrated | long | 9842.6 | 9998.1 | 9817.6 |
| v3 seed1/hrrn_calibrated | medium | 1295.6 | 1196.4 | 952.2 |
| v3 seed1/hrrn_calibrated | short | 909.3 | 842.0 | 760.0 |
| v7 seed0/hrrn_calibrated | long | 9872.8 | 8169.2 | 9571.6 |
| v7 seed0/hrrn_calibrated | medium | 9826.2 | 8368.6 | 931.1 |
| v7 seed0/hrrn_calibrated | short | 10043.0 | 8484.5 | 734.3 |
| v7 seed1/hrrn_calibrated | long | 9842.6 | 7710.4 | 9511.2 |
| v7 seed1/hrrn_calibrated | medium | 9909.3 | 7740.9 | 1447.5 |
| v7 seed1/hrrn_calibrated | short | 10019.4 | 7898.7 | 917.5 |

## S5 负载水平（档位抹平是否顺带把负载变轻）

| 运行 | ρ | 平均服务 ms | 到达率 /s | 跨度 s |
| --- | --- | --- | --- | --- |
| v3 seed0/fifo | 0.9995 | 7652.7 | 0.1306 | 612.5 |
| v3 seed0/hrrn_calibrated | 0.999 | 7462.9 | 0.1339 | 597.625 |
| v3 seed0/hrrn_sliding | 0.9996 | 7850.6 | 0.1273 | 628.281 |
| v3 seed0/shortest_calibrated | 0.9996 | 7578.0 | 0.1319 | 606.485 |
| v3 seed1/fifo | 0.9544 | 6732.6 | 0.1417 | 564.375 |
| v3 seed1/hrrn_calibrated | 0.9593 | 6688.3 | 0.1434 | 557.765 |
| v3 seed1/hrrn_sliding | 0.9516 | 6718.6 | 0.1416 | 564.828 |
| v3 seed1/shortest_calibrated | 0.9605 | 6842.2 | 0.1404 | 569.891 |
| v7 seed0/fifo | 0.9995 | 7395.1 | 0.1352 | 591.875 |
| v7 seed0/hrrn_calibrated | 0.9995 | 7281.3 | 0.1373 | 582.797 |
| v7 seed0/hrrn_sliding | 0.9948 | 7181.3 | 0.1385 | 577.515 |
| v7 seed1/fifo | 0.923 | 6474.0 | 0.1426 | 561.11 |
| v7 seed1/hrrn_calibrated | 0.9383 | 6616.0 | 0.1418 | 564.078 |
| v7 seed1/hrrn_sliding | 0.9341 | 6663.5 | 0.1402 | 570.703 |

## 场景一致性

- 同一 seed 下各条件共用逐位相同的场景：{"v3": {"seed0": true, "seed1": true}, "v7": {"seed0": true, "seed1": true}}。
