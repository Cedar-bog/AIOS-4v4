# E1 预测误差的信息上限（离线、确定性求积）

- 配置：['v2_continuous_steady', 'v2_continuous_overload', 'v2_continuous_short_heavy', 'v2_continuous_long_heavy', 'v2_continuous_multi_step']；每个配置 5 个种子
- 条件分布用标准正态细网格求积（z ∈ [-8.0, 8.0]，步长 0.0005），无蒙特卡洛抽样
- `ceiling_mean` = E[service | prompt_tokens, max_tokens]（MSE 最优，预注册口径）
- `ceiling_median` = 条件中位数（MAE 最优，附加敏感性口径）

## 共享同一份服务向量的（配置, 种子）组

下列组合的 `(prompt_tokens, max_tokens, service_ms)` 序列逐位相同，说明这些配置之间只有到达率不同，负载组成与服务时间完全一致；把它们当作"不同负载"比较时只能得到负载强度效应。

- v2_continuous_overload/seed0 == v2_continuous_steady/seed0
- v2_continuous_overload/seed1 == v2_continuous_steady/seed1
- v2_continuous_overload/seed2 == v2_continuous_steady/seed2
- v2_continuous_overload/seed3 == v2_continuous_steady/seed3
- v2_continuous_overload/seed4 == v2_continuous_steady/seed4

## 各估计器 MAE（种子均值，毫秒）

| 配置 | 估计器 | MAE 均值 | MAE 范围 | 偏差 | Spearman | MAE/服务均值 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_long_heavy | calibrated | 179.85 | 165.527 ~ 194.0 | -11.909 | 0.1667 | 0.6099 |
| v2_continuous_long_heavy | ceiling_mean | 176.325 | 162.043 ~ 185.012 | -10.875 | 0.243 | 0.5987 |
| v2_continuous_long_heavy | ceiling_median | 166.269 | 150.946 ~ 183.219 | -82.157 | 0.2328 | 0.5634 |
| v2_continuous_long_heavy | constant_full | 188.474 | 166.419 ~ 210.583 | 0.0 | None | 0.6382 |
| v2_continuous_long_heavy | global_mean | 193.275 | 165.643 ~ 225.098 | 2.362 | -0.1196 | 0.6532 |
| v2_continuous_long_heavy | sliding | 198.583 | 174.254 ~ 227.456 | -4.442 | 0.0728 | 0.6717 |
| v2_continuous_multi_step | calibrated | 134.402 | 120.889 ~ 157.208 | 0.782 | 0.3129 | 0.5504 |
| v2_continuous_multi_step | ceiling_mean | 129.366 | 116.928 ~ 142.72 | -3.484 | 0.3478 | 0.5304 |
| v2_continuous_multi_step | ceiling_median | 120.984 | 108.562 ~ 135.072 | -51.205 | 0.3516 | 0.4957 |
| v2_continuous_multi_step | constant_full | 144.516 | 128.462 ~ 161.441 | 0.0 | None | 0.5923 |
| v2_continuous_multi_step | global_mean | 146.038 | 133.407 ~ 160.208 | -2.064 | -0.0374 | 0.5991 |
| v2_continuous_multi_step | sliding | 146.7 | 131.803 ~ 167.346 | 0.683 | 0.2616 | 0.6009 |
| v2_continuous_overload | calibrated | 126.429 | 111.94 ~ 141.668 | 9.947 | 0.3529 | 0.5441 |
| v2_continuous_overload | ceiling_mean | 121.777 | 110.296 ~ 132.259 | 4.478 | 0.3831 | 0.5246 |
| v2_continuous_overload | ceiling_median | 114.741 | 103.615 ~ 131.798 | -43.426 | 0.38 | 0.4934 |
| v2_continuous_overload | constant_full | 137.484 | 118.354 ~ 161.668 | 0.0 | None | 0.5904 |
| v2_continuous_overload | global_mean | 144.112 | 122.241 ~ 164.096 | 8.354 | -0.0896 | 0.6193 |
| v2_continuous_overload | sliding | 138.923 | 118.632 ~ 157.064 | 6.803 | 0.2575 | 0.5971 |
| v2_continuous_short_heavy | calibrated | 88.413 | 78.116 ~ 113.933 | -8.582 | 0.4061 | 0.4667 |
| v2_continuous_short_heavy | ceiling_mean | 88.574 | 76.876 ~ 112.927 | -3.367 | 0.4479 | 0.4678 |
| v2_continuous_short_heavy | ceiling_median | 85.058 | 75.175 ~ 111.325 | -29.655 | 0.4502 | 0.4486 |
| v2_continuous_short_heavy | constant_full | 106.256 | 92.205 ~ 149.32 | 0.0 | None | 0.5582 |
| v2_continuous_short_heavy | global_mean | 111.245 | 95.033 ~ 148.752 | 4.486 | -0.0695 | 0.5857 |
| v2_continuous_short_heavy | sliding | 101.629 | 90.329 ~ 127.237 | -6.722 | 0.3262 | 0.537 |
| v2_continuous_steady | calibrated | 126.429 | 111.94 ~ 141.668 | 9.947 | 0.3529 | 0.5441 |
| v2_continuous_steady | ceiling_mean | 121.777 | 110.296 ~ 132.259 | 4.478 | 0.3831 | 0.5246 |
| v2_continuous_steady | ceiling_median | 114.741 | 103.615 ~ 131.798 | -43.426 | 0.38 | 0.4934 |
| v2_continuous_steady | constant_full | 137.484 | 118.354 ~ 161.668 | 0.0 | None | 0.5904 |
| v2_continuous_steady | global_mean | 144.112 | 122.241 ~ 164.096 | 8.354 | -0.0896 | 0.6193 |
| v2_continuous_steady | sliding | 138.923 | 118.632 ~ 157.064 | 6.803 | 0.2575 | 0.5971 |

## 误差分解（MAE，毫秒）

| 配置 | 服务均值 | 常数 | 滑动 | 标定 | 上限(均值) | 上限(中位数) | 滑动 vs 常数 | 上限 vs 滑动 | 不可约占比(均值口径) | 不可约占比(中位数口径) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_steady | 232.244 | 137.484 | 138.923 | 126.429 | 121.777 | 114.741 | 1.047% | -12.342% | 0.8766 | 0.8259 |
| v2_continuous_overload | 232.244 | 137.484 | 138.923 | 126.429 | 121.777 | 114.741 | 1.047% | -12.342% | 0.8766 | 0.8259 |
| v2_continuous_short_heavy | 188.603 | 106.256 | 101.629 | 88.413 | 88.574 | 85.058 | -4.355% | -12.846% | 0.8715 | 0.8369 |
| v2_continuous_long_heavy | 295.021 | 188.474 | 198.583 | 179.85 | 176.325 | 166.269 | 5.364% | -11.208% | 0.8879 | 0.8373 |
| v2_continuous_multi_step | 243.712 | 144.516 | 146.7 | 134.402 | 129.366 | 120.984 | 1.511% | -11.816% | 0.8818 | 0.8247 |

## 排序信息上限（Spearman，种子均值）

| 配置 | 滑动 | 标定 | 上限(均值) |
| --- | --- | --- | --- |
| v2_continuous_steady | 0.2575 | 0.3529 | 0.3831 |
| v2_continuous_overload | 0.2575 | 0.3529 | 0.3831 |
| v2_continuous_short_heavy | 0.3262 | 0.4061 | 0.4479 |
| v2_continuous_long_heavy | 0.0728 | 0.1667 | 0.243 |
| v2_continuous_multi_step | 0.2616 | 0.3129 | 0.3478 |

## 负载异质性与标定估计器的可达性

服务时间变异系数 CV 描述"分错档位的代价"：CV 越大，用全局均值回退时错得越多。`标定/上限` 接近 1 表示标定估计器已经用尽了准入时信息。

| 配置 | 服务均值 | 服务 CV | 标定 vs 滑动 | 标定/上限 |
| --- | --- | --- | --- | --- |
| v2_continuous_steady | 232.244 | 0.8688 | -8.993% | 1.0382 |
| v2_continuous_overload | 232.244 | 0.8688 | -8.993% | 1.0382 |
| v2_continuous_short_heavy | 188.603 | 1.0512 | -13.004% | 0.9982 |
| v2_continuous_long_heavy | 295.021 | 1.0032 | -9.433% | 1.02 |
| v2_continuous_multi_step | 243.712 | 0.8631 | -8.383% | 1.0389 |

## H1 判定

- H1.1_sliding_vs_constant_le_10pct::v2_continuous_steady: True
- H1.2_ceiling_not_more_than_20pct_better::v2_continuous_steady: True
- H1.2_ceiling_at_least_0.4x_service_mean::v2_continuous_steady: True
- H1.1_sliding_vs_constant_le_10pct::v2_continuous_overload: True
- H1.2_ceiling_not_more_than_20pct_better::v2_continuous_overload: True
- H1.2_ceiling_at_least_0.4x_service_mean::v2_continuous_overload: True
- H1.1_sliding_vs_constant_le_10pct::v2_continuous_short_heavy: True
- H1.2_ceiling_not_more_than_20pct_better::v2_continuous_short_heavy: True
- H1.2_ceiling_at_least_0.4x_service_mean::v2_continuous_short_heavy: True
- H1.1_sliding_vs_constant_le_10pct::v2_continuous_long_heavy: True
- H1.2_ceiling_not_more_than_20pct_better::v2_continuous_long_heavy: True
- H1.2_ceiling_at_least_0.4x_service_mean::v2_continuous_long_heavy: True
- H1.1_sliding_vs_constant_le_10pct::v2_continuous_multi_step: True
- H1.2_ceiling_not_more_than_20pct_better::v2_continuous_multi_step: True
- H1.2_ceiling_at_least_0.4x_service_mean::v2_continuous_multi_step: True

