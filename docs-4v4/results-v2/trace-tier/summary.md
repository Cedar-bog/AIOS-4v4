# E14 trace 上的档位信息：oracle 差距里有多少是准入可见的

预注册：`docs-4v4/results-v2/PREREG_v2.md` §E14（含运行前修订）。
口径：只改 `Request.query.max_new_tokens`，其余与 5.4 完全一致；纯虚拟时间、确定性。

## 一、回归校验（flat 模式 vs 已归档逐种子结果）

- `azure_code.csv`：比对 280 行、缺失 0 行；`mean_response_s` / `p95_response_s` 最大绝对差 0.000e+00（容差 1e-09），其余数值列最大绝对差 0.000e+00（最差 None）；通过=True
- `azure_conv.csv`：比对 280 行、缺失 0 行；`mean_response_s` / `p95_response_s` 最大绝对差 0.000e+00（容差 1e-09），其余数值列最大绝对差 0.000e+00（最差 None）；通过=True

- 档位无关性验证：`fifo` / `oracle_shortest` 在 4 个档位模式下逐位相同，比对 480 次，不一致 0 次。

## 二、预测器诊断（派发时刻预测值 vs 实测服务时间，10 种子均值）

| trace | ρ | 策略 | 模式 | MAE(ms) | Spearman |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | hrrn | flat | 134.361 | 0.2208 |
| azure_code.csv | 0.65 | hrrn | tiered | 78.966 | 0.7962 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_0.3 | 86.87 | 0.7236 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_1.0 | 115.951 | 0.4301 |
| azure_code.csv | 0.65 | shortest | flat | 134.504 | 0.2206 |
| azure_code.csv | 0.65 | shortest | tiered | 78.956 | 0.7966 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_0.3 | 86.883 | 0.7236 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_1.0 | 115.924 | 0.4303 |
| azure_code.csv | 0.85 | hrrn | flat | 133.653 | 0.2215 |
| azure_code.csv | 0.85 | hrrn | tiered | 79.22 | 0.7968 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_0.3 | 87.123 | 0.7238 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_1.0 | 115.783 | 0.4292 |
| azure_code.csv | 0.85 | shortest | flat | 134.128 | 0.219 |
| azure_code.csv | 0.85 | shortest | tiered | 79.165 | 0.7963 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_0.3 | 86.917 | 0.7236 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_1.0 | 115.247 | 0.4294 |
| azure_code.csv | 1.0 | hrrn | flat | 133.322 | 0.2191 |
| azure_code.csv | 1.0 | hrrn | tiered | 79.139 | 0.7964 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_0.3 | 87.134 | 0.721 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_1.0 | 115.903 | 0.429 |
| azure_code.csv | 1.0 | shortest | flat | 134.262 | 0.2193 |
| azure_code.csv | 1.0 | shortest | tiered | 79.248 | 0.7965 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_0.3 | 87.332 | 0.7211 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_1.0 | 116.282 | 0.4275 |
| azure_code.csv | 1.5 | hrrn | flat | 134.132 | 0.2242 |
| azure_code.csv | 1.5 | hrrn | tiered | 80.434 | 0.7901 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_0.3 | 87.808 | 0.7156 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_1.0 | 116.635 | 0.4212 |
| azure_code.csv | 1.5 | shortest | flat | 130.136 | 0.2282 |
| azure_code.csv | 1.5 | shortest | tiered | 81.649 | 0.7804 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_0.3 | 89.078 | 0.7062 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_1.0 | 115.505 | 0.4089 |
| azure_conv.csv | 0.65 | hrrn | flat | 344.88 | 0.6674 |
| azure_conv.csv | 0.65 | hrrn | tiered | 237.543 | 0.8158 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_0.3 | 286.781 | 0.7785 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_1.0 | 383.114 | 0.6612 |
| azure_conv.csv | 0.65 | shortest | flat | 345.191 | 0.6669 |
| azure_conv.csv | 0.65 | shortest | tiered | 237.759 | 0.8155 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_0.3 | 286.416 | 0.7789 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_1.0 | 383.209 | 0.6611 |
| azure_conv.csv | 0.85 | hrrn | flat | 345.408 | 0.6672 |
| azure_conv.csv | 0.85 | hrrn | tiered | 238.035 | 0.8137 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_0.3 | 287.293 | 0.7767 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_1.0 | 383.432 | 0.6588 |
| azure_conv.csv | 0.85 | shortest | flat | 346.045 | 0.6655 |
| azure_conv.csv | 0.85 | shortest | tiered | 238.305 | 0.8137 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_0.3 | 286.935 | 0.7772 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_1.0 | 384.197 | 0.6589 |
| azure_conv.csv | 1.0 | hrrn | flat | 345.977 | 0.6653 |
| azure_conv.csv | 1.0 | hrrn | tiered | 237.585 | 0.8143 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_0.3 | 286.606 | 0.7772 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_1.0 | 382.564 | 0.659 |
| azure_conv.csv | 1.0 | shortest | flat | 346.349 | 0.6651 |
| azure_conv.csv | 1.0 | shortest | tiered | 237.771 | 0.8135 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_0.3 | 286.777 | 0.7775 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_1.0 | 383.19 | 0.6579 |
| azure_conv.csv | 1.5 | hrrn | flat | 344.291 | 0.6647 |
| azure_conv.csv | 1.5 | hrrn | tiered | 231.168 | 0.821 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_0.3 | 280.34 | 0.7823 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_1.0 | 374.264 | 0.6612 |
| azure_conv.csv | 1.5 | shortest | flat | 343.365 | 0.665 |
| azure_conv.csv | 1.5 | shortest | tiered | 227.672 | 0.8283 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_0.3 | 273.687 | 0.7882 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_1.0 | 371.281 | 0.6643 |

## 三、平均响应比（对同种子 FIFO）与可达份额

| trace | ρ | 策略 | 模式 | flat 比 | 该模式比 | oracle 比 | 可达份额 | 逐种子份额中位 | 优于 flat 的种子数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | shortest | tiered | 0.9952 | 0.9676 | 0.9477 | 0.5805 | 0.6142 | 10/10 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_0.3 | 0.9952 | 0.9712 | 0.9477 | 0.5046 | 0.4897 | 10/10 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_1.0 | 0.9952 | 0.982 | 0.9477 | 0.2786 | 0.2059 | 7/10 |
| azure_code.csv | 0.65 | hrrn | tiered | 0.9957 | 0.9811 | 0.9477 | 0.3046 | 0.3137 | 9/10 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_0.3 | 0.9957 | 0.9827 | 0.9477 | 0.2713 | 0.2161 | 8/10 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_1.0 | 0.9957 | 0.991 | 0.9477 | 0.0987 | 0.0 | 4/10 |
| azure_code.csv | 0.85 | shortest | tiered | 0.9459 | 0.842 | 0.7639 | 0.5708 | 0.5807 | 10/10 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_0.3 | 0.9459 | 0.8597 | 0.7639 | 0.4737 | 0.509 | 9/10 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_1.0 | 0.9459 | 0.9033 | 0.7639 | 0.2345 | 0.2567 | 8/10 |
| azure_code.csv | 0.85 | hrrn | tiered | 0.9856 | 0.92 | 0.7639 | 0.2957 | 0.3138 | 10/10 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_0.3 | 0.9856 | 0.9332 | 0.7639 | 0.2362 | 0.2677 | 10/10 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_1.0 | 0.9856 | 0.9579 | 0.7639 | 0.1249 | 0.1102 | 9/10 |
| azure_code.csv | 1.0 | shortest | tiered | 0.9453 | 0.7068 | 0.5362 | 0.583 | 0.634 | 10/10 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_0.3 | 0.9453 | 0.7418 | 0.5362 | 0.4974 | 0.4901 | 10/10 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_1.0 | 0.9453 | 0.8438 | 0.5362 | 0.2482 | 0.2045 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered | 0.9645 | 0.8384 | 0.5362 | 0.2945 | 0.3077 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_0.3 | 0.9645 | 0.8618 | 0.5362 | 0.2397 | 0.2589 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_1.0 | 0.9645 | 0.9188 | 0.5362 | 0.1068 | 0.0851 | 10/10 |
| azure_code.csv | 1.5 | shortest | tiered | 0.9419 | 0.6524 | 0.2811 | 0.4381 | 0.4489 | 10/10 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_0.3 | 0.9419 | 0.6734 | 0.2811 | 0.4064 | 0.3957 | 10/10 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_1.0 | 0.9419 | 0.7876 | 0.2811 | 0.2335 | 0.2848 | 7/10 |
| azure_code.csv | 1.5 | hrrn | tiered | 0.9463 | 0.7536 | 0.2811 | 0.2898 | 0.2952 | 10/10 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_0.3 | 0.9463 | 0.7694 | 0.2811 | 0.2659 | 0.2843 | 10/10 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_1.0 | 0.9463 | 0.8521 | 0.2811 | 0.1416 | 0.1291 | 10/10 |
| azure_conv.csv | 0.65 | shortest | tiered | 0.9648 | 0.9581 | 0.9537 | 0.5972 | 0.5252 | 8/10 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_0.3 | 0.9648 | 0.9625 | 0.9537 | 0.2066 | 0.25 | 6/10 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_1.0 | 0.9648 | 0.9656 | 0.9537 | -0.0752 | 0.0195 | 5/10 |
| azure_conv.csv | 0.65 | hrrn | tiered | 0.9774 | 0.9724 | 0.9537 | 0.2133 | 0.1808 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_0.3 | 0.9774 | 0.9765 | 0.9537 | 0.0403 | -0.0198 | 4/10 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_1.0 | 0.9774 | 0.9774 | 0.9537 | 0.0016 | -0.0119 | 4/10 |
| azure_conv.csv | 0.85 | shortest | tiered | 0.873 | 0.8532 | 0.8354 | 0.5253 | 0.4237 | 10/10 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_0.3 | 0.873 | 0.8709 | 0.8354 | 0.0543 | 0.0789 | 7/10 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_1.0 | 0.873 | 0.8727 | 0.8354 | 0.0089 | 0.0001 | 5/10 |
| azure_conv.csv | 0.85 | hrrn | tiered | 0.918 | 0.9013 | 0.8354 | 0.2021 | 0.2042 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_0.3 | 0.918 | 0.9124 | 0.8354 | 0.0672 | 0.0737 | 7/10 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_1.0 | 0.918 | 0.9201 | 0.8354 | -0.0252 | -0.0559 | 4/10 |
| azure_conv.csv | 1.0 | shortest | tiered | 0.7378 | 0.6824 | 0.643 | 0.5848 | 0.5835 | 10/10 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_0.3 | 0.7378 | 0.7092 | 0.643 | 0.3014 | 0.3342 | 10/10 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_1.0 | 0.7378 | 0.7312 | 0.643 | 0.0693 | 0.0925 | 5/10 |
| azure_conv.csv | 1.0 | hrrn | tiered | 0.8363 | 0.801 | 0.643 | 0.1825 | 0.1869 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_0.3 | 0.8363 | 0.8154 | 0.643 | 0.1079 | 0.1279 | 9/10 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_1.0 | 0.8363 | 0.8345 | 0.643 | 0.0091 | 0.0002 | 5/10 |
| azure_conv.csv | 1.5 | shortest | tiered | 0.586 | 0.5213 | 0.4558 | 0.4966 | 0.4949 | 10/10 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_0.3 | 0.586 | 0.5395 | 0.4558 | 0.3571 | 0.3994 | 10/10 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_1.0 | 0.586 | 0.5702 | 0.4558 | 0.1212 | 0.1348 | 7/10 |
| azure_conv.csv | 1.5 | hrrn | tiered | 0.7103 | 0.6539 | 0.4558 | 0.2216 | 0.2142 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_0.3 | 0.7103 | 0.6731 | 0.4558 | 0.1462 | 0.1534 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_1.0 | 0.7103 | 0.7015 | 0.4558 | 0.0344 | 0.0294 | 7/10 |

## 四、假设判定

- H14.1（探索性）`azure_code.csv` / `shortest`：flat−tiered 的均值比差 ρ=0.65: 0.0276、ρ=0.85: 0.1039、ρ=1.0: 0.2385、ρ=1.5: 0.2895；全部 tiered 更优=True，差距随 ρ 单调增大=True。
- H14.1（探索性）`azure_code.csv` / `hrrn`：flat−tiered 的均值比差 ρ=0.65: 0.0146、ρ=0.85: 0.0656、ρ=1.0: 0.1261、ρ=1.5: 0.1927；全部 tiered 更优=True，差距随 ρ 单调增大=True。
- H14.1（探索性）`azure_conv.csv` / `shortest`：flat−tiered 的均值比差 ρ=0.65: 0.0067、ρ=0.85: 0.0198、ρ=1.0: 0.0554、ρ=1.5: 0.0647；全部 tiered 更优=True，差距随 ρ 单调增大=True。
- H14.1（探索性）`azure_conv.csv` / `hrrn`：flat−tiered 的均值比差 ρ=0.65: 0.005、ρ=0.85: 0.0167、ρ=1.0: 0.0353、ρ=1.5: 0.0564；全部 tiered 更优=True，差距随 ρ 单调增大=True。
- H14.2（验证性）`shortest`：azure_code.csv@ρ=1.0: 0.583（10/10）、azure_code.csv@ρ=1.5: 0.4381（10/10）、azure_conv.csv@ρ=1.0: 0.5848（10/10）、azure_conv.csv@ρ=1.5: 0.4966（10/10）；4 格全部 ≥0.5=False，4 格方向一致性全部 ≥8/10=True。
- H14.2（验证性）`hrrn`：azure_code.csv@ρ=1.0: 0.2945（10/10）、azure_code.csv@ρ=1.5: 0.2898（10/10）、azure_conv.csv@ρ=1.0: 0.1825（10/10）、azure_conv.csv@ρ=1.5: 0.2216（10/10）；4 格全部 ≥0.5=False，4 格方向一致性全部 ≥8/10=True。
- H14.3（探索性）`azure_code.csv` / `shortest` / ρ=0.65：份额 tiered=0.5805、tiered_noisy_1.0=0.2786；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `shortest` / ρ=0.85：份额 tiered=0.5708、tiered_noisy_1.0=0.2345；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `shortest` / ρ=1.0：份额 tiered=0.583、tiered_noisy_1.0=0.2482；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `shortest` / ρ=1.5：份额 tiered=0.4381、tiered_noisy_1.0=0.2335；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `hrrn` / ρ=0.65：份额 tiered=0.3046、tiered_noisy_1.0=0.0987；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `hrrn` / ρ=0.85：份额 tiered=0.2957、tiered_noisy_1.0=0.1249；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `hrrn` / ρ=1.0：份额 tiered=0.2945、tiered_noisy_1.0=0.1068；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_code.csv` / `hrrn` / ρ=1.5：份额 tiered=0.2898、tiered_noisy_1.0=0.1416；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_conv.csv` / `shortest` / ρ=0.65：份额 tiered=0.5972、tiered_noisy_1.0=-0.0752；低于 tiered=True，高于 flat=False。
- H14.3（探索性）`azure_conv.csv` / `shortest` / ρ=0.85：份额 tiered=0.5253、tiered_noisy_1.0=0.0089；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_conv.csv` / `shortest` / ρ=1.0：份额 tiered=0.5848、tiered_noisy_1.0=0.0693；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_conv.csv` / `shortest` / ρ=1.5：份额 tiered=0.4966、tiered_noisy_1.0=0.1212；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_conv.csv` / `hrrn` / ρ=0.65：份额 tiered=0.2133、tiered_noisy_1.0=0.0016；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_conv.csv` / `hrrn` / ρ=0.85：份额 tiered=0.2021、tiered_noisy_1.0=-0.0252；低于 tiered=True，高于 flat=False。
- H14.3（探索性）`azure_conv.csv` / `hrrn` / ρ=1.0：份额 tiered=0.1825、tiered_noisy_1.0=0.0091；低于 tiered=True，高于 flat=True。
- H14.3（探索性）`azure_conv.csv` / `hrrn` / ρ=1.5：份额 tiered=0.2216、tiered_noisy_1.0=0.0344；低于 tiered=True，高于 flat=True。
- H14.4（探索性）`azure_code.csv` / ρ=0.65：tiered 最短优先的长请求 P99 排队 0.624 s 对 FIFO 0.4121 s（比 1.5143），Jain 0.8056 对 0.7246（差 0.081）；尾部劣于 FIFO=True，公平性劣于 FIFO=False。
- H14.4（探索性）`azure_code.csv` / ρ=0.85：tiered 最短优先的长请求 P99 排队 2.27 s 对 FIFO 0.8714 s（比 2.6049），Jain 0.5769 对 0.5609（差 0.0159）；尾部劣于 FIFO=True，公平性劣于 FIFO=False。
- H14.4（探索性）`azure_code.csv` / ρ=1.0：tiered 最短优先的长请求 P99 排队 5.7605 s 对 FIFO 1.6914 s（比 3.4058），Jain 0.4224 对 0.5559（差 -0.1335）；尾部劣于 FIFO=True，公平性劣于 FIFO=True。
- H14.4（探索性）`azure_code.csv` / ρ=1.5：tiered 最短优先的长请求 P99 排队 19.3222 s 对 FIFO 7.8394 s（比 2.4648），Jain 0.2766 对 0.5925（差 -0.3158）；尾部劣于 FIFO=True，公平性劣于 FIFO=True。
- H14.4（探索性）`azure_conv.csv` / ρ=0.65：tiered 最短优先的长请求 P99 排队 2.391 s 对 FIFO 2.1056 s（比 1.1355），Jain 0.7925 对 0.6028（差 0.1896）；尾部劣于 FIFO=True，公平性劣于 FIFO=False。
- H14.4（探索性）`azure_conv.csv` / ρ=0.85：tiered 最短优先的长请求 P99 排队 8.1049 s 对 FIFO 3.7163 s（比 2.1809），Jain 0.6695 对 0.443（差 0.2265）；尾部劣于 FIFO=True，公平性劣于 FIFO=False。
- H14.4（探索性）`azure_conv.csv` / ρ=1.0：tiered 最短优先的长请求 P99 排队 29.7841 s 对 FIFO 7.5265 s（比 3.9572），Jain 0.5753 对 0.4408（差 0.1345）；尾部劣于 FIFO=True，公平性劣于 FIFO=False。
- H14.4（探索性）`azure_conv.csv` / ρ=1.5：tiered 最短优先的长请求 P99 排队 98.3696 s 对 FIFO 45.5532 s（比 2.1594），Jain 0.3484 对 0.4033（差 -0.0548）；尾部劣于 FIFO=True，公平性劣于 FIFO=True。

