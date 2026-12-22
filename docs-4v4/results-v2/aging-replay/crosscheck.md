# E3c 与 E3 归档的一致性（H3c-6）与模型内阈值重判（H3c-7）

## v2_continuous_overload

- 12 条件 `response_mean` 均值的 Spearman ρ = **0.6808** → 部分一致。

| 条件 | R0 均值 | E3 归档均值 | R0/E3 |
| --- | --- | --- | --- |
| fifo | 1179.237 | 1656.077 | 0.7121 |
| shortest | 916.045 | 1261.613 | 0.7261 |
| hrrn | 1054.000 | 1554.711 | 0.6779 |
| aging_0.25 | 1176.474 | 1467.545 | 0.8017 |
| aging_1.0 | 1100.596 | 1313.082 | 0.8382 |
| aging_5.0 | 916.045 | 1104.195 | 0.8296 |
| ratio_0 | 1054.000 | 1579.717 | 0.6672 |
| ratio_0.5 | 1057.561 | 1324.741 | 0.7983 |
| ratio_1 | 1054.793 | 1167.591 | 0.9034 |
| ratio_2 | 1044.920 | 1187.164 | 0.8802 |
| ratio_4 | 1015.671 | 1196.560 | 0.8488 |
| ratio_inf | 916.045 | 1140.148 | 0.8034 |

## v2_continuous_long_heavy

- 12 条件 `response_mean` 均值的 Spearman ρ = **0.9018** → 模型可复现 E3 的条件排序。

| 条件 | R0 均值 | E3 归档均值 | R0/E3 |
| --- | --- | --- | --- |
| fifo | 1088.613 | 1256.204 | 0.8666 |
| shortest | 964.877 | 1007.948 | 0.9573 |
| hrrn | 1053.436 | 1096.826 | 0.9604 |
| aging_0.25 | 1089.508 | 1156.959 | 0.9417 |
| aging_1.0 | 1037.562 | 1072.687 | 0.9673 |
| aging_5.0 | 965.162 | 1003.554 | 0.9617 |
| ratio_0 | 1053.436 | 1219.052 | 0.8641 |
| ratio_0.5 | 1053.526 | 1078.341 | 0.9770 |
| ratio_1 | 1049.472 | 1075.208 | 0.9761 |
| ratio_2 | 1052.515 | 1079.978 | 0.9746 |
| ratio_4 | 993.412 | 1054.670 | 0.9419 |
| ratio_inf | 964.877 | 1018.943 | 0.9469 |

## 模型内阈值重判（R0 主集）

**必须同时读**：模型内判定不能迁移到实盘；实盘 MDE 为 0.16–0.28（`aging-repeat/noise_power.md`），且模型使用计划服务时间与零延迟。

| 场景 | 条件 | mean 比值 | p95 比值 | long_p99 比值 | jain 差 | verdict |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | shortest | 0.7768 | 1.7869 | 2.2598 | -0.2879 | mean_oriented_conditional_win |
| v2_continuous_overload | hrrn | 0.8938 | 1.1536 | 1.3119 | -0.0468 | mean_oriented_conditional_win |
| v2_continuous_overload | aging_0.25 | 0.9977 | 1.0008 | 1.0006 | -0.0054 | no_clean_win |
| v2_continuous_overload | aging_1.0 | 0.9333 | 1.0156 | 1.0010 | -0.0785 | mean_oriented_conditional_win |
| v2_continuous_overload | aging_5.0 | 0.7768 | 1.7869 | 2.2598 | -0.2879 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_0 | 0.8938 | 1.1536 | 1.3119 | -0.0468 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_0.5 | 0.8968 | 1.1567 | 1.3178 | -0.0492 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_1 | 0.8945 | 1.1530 | 1.3171 | -0.0492 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_2 | 0.8861 | 1.1561 | 1.3130 | -0.0654 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_4 | 0.8613 | 1.1865 | 1.3565 | -0.1159 | mean_oriented_conditional_win |
| v2_continuous_overload | ratio_inf | 0.7768 | 1.7869 | 2.2598 | -0.2879 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | shortest | 0.8863 | 1.8467 | 2.9272 | -0.2895 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | hrrn | 0.9677 | 1.0771 | 1.3856 | -0.0061 | no_clean_win |
| v2_continuous_long_heavy | aging_0.25 | 1.0008 | 1.0003 | 1.0002 | -0.0031 | no_clean_win |
| v2_continuous_long_heavy | aging_1.0 | 0.9531 | 1.0317 | 0.9893 | -0.0630 | no_clean_win |
| v2_continuous_long_heavy | aging_5.0 | 0.8866 | 1.8479 | 2.8782 | -0.2888 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_0 | 0.9677 | 1.0771 | 1.3856 | -0.0061 | no_clean_win |
| v2_continuous_long_heavy | ratio_0.5 | 0.9678 | 1.0803 | 1.3869 | -0.0075 | no_clean_win |
| v2_continuous_long_heavy | ratio_1 | 0.9640 | 1.0833 | 1.3916 | -0.0126 | no_clean_win |
| v2_continuous_long_heavy | ratio_2 | 0.9668 | 1.0716 | 1.3877 | -0.0163 | no_clean_win |
| v2_continuous_long_heavy | ratio_4 | 0.9125 | 1.1349 | 1.4064 | -0.1015 | mean_oriented_conditional_win |
| v2_continuous_long_heavy | ratio_inf | 0.8863 | 1.8467 | 2.9272 | -0.2895 | mean_oriented_conditional_win |

