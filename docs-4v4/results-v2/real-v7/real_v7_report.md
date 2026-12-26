# E7 档位信息消融的真实 API 端到端复现

- v7（档位抹平）：`docs-4v4\results-v2\real-v7`；v3（档位可见）：`docs-4v4\results-v2\real-v3`
- 种子：[0, 1]；共有条件：['fifo', 'hrrn_calibrated', 'hrrn_sliding']
- 场景来自 v3 已冻结的 scenario.jsonl，只把 `max_tokens` 改成常数 （见 `real_v7_summary.json` 的 `scenario_provenance`）；到达时刻、prompt、类别分配逐位相同。

## H7.1a 原口径：跨条件未配对比值（仅作对照）

| 种子 | 条件 | 均值比 | P95 比 | 长 P99 比 | Jain | 判定 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | hrrn_calibrated | 1.0632 | 0.8791 | 0.797 | 0.3798 / 0.3715 | no_clean_win |
| 0 | hrrn_sliding | 0.7445 | 0.7462 | 0.6903 | 0.386 / 0.3715 | strict_win_over_fifo |
| 1 | hrrn_calibrated | 0.9345 | 1.005 | 1.0387 | 0.2481 / 0.2749 | strict_win_over_fifo |
| 1 | hrrn_sliding | 1.0634 | 1.1125 | 1.1665 | 0.2513 / 0.2749 | no_clean_win |

- 均值比全部落在 [0.97, 1.03] 内 = False；无严格胜出 = False；H7.1a = False
- 未配对比值含完整的服务时间实现噪声（v3 实测 fifo 响应均值极差 42.1%），本节不作为主判定。

## H7.1b 主判定：v7 服务实现上的配对重放

| 服务实现 | 策略 | 均值比 | P95 比 | 长 P99 比 | 判定 |
| --- | --- | --- | --- | --- | --- |
| seed1/fifo | hrrn_calibrated | 1.0046 | 1.0 | 1.1046 | no_clean_win |
| seed1/hrrn_sliding | hrrn_calibrated | 0.9996 | 1.0042 | 1.0182 | no_clean_win |
| seed1/hrrn_calibrated | hrrn_calibrated | 1.0 | 1.0 | 1.0 | no_clean_win |
| seed0/fifo | hrrn_calibrated | 1.0 | 1.0 | 1.0 | no_clean_win |
| seed0/hrrn_sliding | hrrn_calibrated | 1.0 | 1.0 | 1.0 | no_clean_win |
| seed0/hrrn_calibrated | hrrn_calibrated | 0.9996 | 1.0313 | 1.0175 | no_clean_win |

- 均值比全部落在 [0.97, 1.03] 内 = True；无严格胜出 = True；**H7.1b = True**

## H7.5 阳性对照：v3（档位可见）的配对均值比

| 服务实现 | 策略 | 均值比 | 判定 |
| --- | --- | --- | --- |
| seed0/fifo | hrrn_calibrated | 0.833 | strict_win_over_fifo |
| seed0/hrrn_sliding | hrrn_calibrated | 0.8383 | strict_win_over_fifo |
| seed0/hrrn_calibrated | hrrn_calibrated | 0.8535 | strict_win_over_fifo |
| seed0/shortest_calibrated | hrrn_calibrated | 0.845 | strict_win_over_fifo |
| seed1/fifo | hrrn_calibrated | 0.8584 | strict_win_over_fifo |
| seed1/hrrn_sliding | hrrn_calibrated | 0.865 | strict_win_over_fifo |
| seed1/hrrn_calibrated | hrrn_calibrated | 0.8542 | strict_win_over_fifo |
| seed1/shortest_calibrated | hrrn_calibrated | 0.8624 | strict_win_over_fifo |

- 阈值：全部 ≤ 0.97；H7.5 = True。若不成立，H7.1b 的成立不能归因于档位信息缺失，E7 判为不可解释。

## H7.2 操纵检验：负载仍然异质

| 种子 | 条件 | 服务 CV | short 服务均值 | medium 服务均值 | long 服务均值 | long/short |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | fifo | 0.5555 | 821.222 | 933.583 | 9712.102 | 11.826 |
| 0 | hrrn_calibrated | 0.5492 | 734.333 | 931.083 | 9571.559 | 13.034 |
| 0 | hrrn_sliding | 0.5436 | 748.222 | 939.917 | 9432.0 | 12.606 |
| 1 | fifo | 0.6547 | 698.818 | 949.412 | 9501.827 | 13.597 |
| 1 | hrrn_calibrated | 0.6327 | 917.545 | 1447.529 | 9511.154 | 10.366 |
| 1 | hrrn_sliding | 0.6446 | 938.909 | 1011.0 | 9722.365 | 10.355 |

- 阈值：服务 CV ≥ 0.4、long/short ≥ 5.0；按 fifo 条件判定 = True

## H7.3 估计器精度（hrrn_calibrated）

| 种子 | v7 MAE | v7 服务均值 | v7 MAE/服务 | v3 MAE/服务 | v7/v3 |
| --- | --- | --- | --- | --- | --- |
| 0 | 3218.665 | 7281.3 | 0.442 | 0.1177 | 3.755 |
| 1 | 3672.051 | 6616.012 | 0.555 | 0.1151 | 4.822 |

- 阈值：v7 MAE/服务均值 ≥ 0.25 且 ≥ v3 同种子值的 2.0 倍；判定 = True

## H7.4 机会检验：v7 服务实现上的离线重放

| 服务实现 | 策略 | 均值比 | P95 比 | 长 P99 比 | 判定 |
| --- | --- | --- | --- | --- | --- |
| seed1/fifo | oracle_shortest | 0.789 | 0.8196 | 5.429 | mean_oriented_conditional_win |
| seed1/hrrn_sliding | oracle_shortest | 0.811 | 0.7682 | 4.6843 | mean_oriented_conditional_win |
| seed1/hrrn_calibrated | oracle_shortest | 0.8122 | 1.1632 | 2.5483 | mean_oriented_conditional_win |
| seed0/fifo | oracle_shortest | 0.7741 | 1.6314 | 3.2711 | mean_oriented_conditional_win |
| seed0/hrrn_sliding | oracle_shortest | 0.8193 | 1.1914 | 3.1377 | mean_oriented_conditional_win |
| seed0/hrrn_calibrated | oracle_shortest | 0.7499 | 1.7232 | 4.8126 | mean_oriented_conditional_win |

- 阈值：`oracle_shortest` 的均值比全部 ≤ 0.9；判定 = True

## v3 与 v7 的同条件对照

| 种子 | 条件 | v3 响应均值 | v7 响应均值 | v7/v3 | v3 预测 MAE | v7 预测 MAE |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | fifo | 40209.625 | 29796.65 | 0.741 | 3591.369 | 3647.673 |
| 0 | hrrn_calibrated | 25355.088 | 31678.488 | 1.2494 | 878.455 | 3218.665 |
| 0 | hrrn_sliding | 39293.188 | 22182.9 | 0.5645 | 1543.83 | 3559.223 |
| 1 | fifo | 22777.762 | 20308.813 | 0.8916 | 4134.644 | 4004.328 |
| 1 | hrrn_calibrated | 18051.525 | 18979.3 | 1.0514 | 769.92 | 3672.051 |
| 1 | hrrn_sliding | 17890.625 | 21596.938 | 1.2072 | 1673.611 | 4242.013 |

## H7 判定

- 主判定口径：`H7.1b`
- 可解释性（H7.2 与 H7.5 同时成立）：True

- H7.1a_unpaired_ratio_in_band_and_no_strict_win: False
- H7.1b_paired_ratio_in_band_and_no_strict_win: True
- H7.2_workload_still_heterogeneous: True
- H7.3_estimator_accuracy_collapses: True
- H7.4_oracle_still_wins: True
- H7.5_v3_positive_control: True

## 运行核验

| 运行 | 请求/送达 | 状态码 | 后端错误 | clean | 仅成功口径响应均值 |
| --- | --- | --- | --- | --- | --- |
| fifo/seed0 | 80/80 | {"200": 80} | 0 | True | 29796.65 |
| fifo/seed1 | 80/80 | {"200": 80} | 0 | True | 20308.81 |
| hrrn_calibrated/seed0 | 80/80 | {"200": 80} | 0 | True | 31678.49 |
| hrrn_calibrated/seed1 | 80/80 | {"200": 80} | 0 | True | 18979.3 |
| hrrn_sliding/seed0 | 80/80 | {"200": 80} | 0 | True | 22182.9 |
| hrrn_sliding/seed1 | 80/80 | {"200": 80} | 0 | True | 21596.94 |

