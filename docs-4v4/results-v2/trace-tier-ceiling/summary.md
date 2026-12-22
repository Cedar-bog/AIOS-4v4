# E15 trace 上的信息上界与估计器实现损失

预注册：`docs-4v4/results-v2/PREREG_v2.md` §E15。
口径：场景、档位语义与噪声随机源复用 E14，只在预测器这一维上变化；纯虚拟时间、确定性。

## 一、与 E14 的逐位一致性校验

- 逐行比对 800 行、18240 个数值；缺失 0 行、类型/文本不一致 0 处；最大绝对差 0.000e+00（最差 None，容差 1e-09）；通过=True
- 份额口径比对：48 格、240 个数值；最大绝对差 0.000e+00；不一致 0 处；通过=True

## 二、构造自检

- 档位桶恒等式 `_max_tokens_bucket(n) == ceil_pow2(n)`：比对 28185 个样本，违例 0 个；通过=True
- 解析预测无偏性：80 个场景上 `mean(analytic/service)` 的均值 1.023401，单场景最大偏离 0.031361（最差 ['azure_conv.csv', 0.65, 3]，容差 0.05）；通过=True。注：`E[exp(σ²/2)/exp(σZ)] = exp(σ²) = 1.022755`，因此均值比略大于 1 才是理论值，不是偏差。
- 分解恒等式 `share_info × share_impl == share_tiered`：最大差 1.110e-16，违例 0 格；通过=True
- `tiered_slack1` 与 `tiered` 的等价性：比对 160 行、5440 个数值，不一致 0 处；逐位相同=True（只报告、不中止）。若逐位相同，则 H15.4 的判据退化为 `share(tiered) ≥ share(noisy_0.3)`，不是预注册要问的问题，记为不可判定。

## 三、份额分解（10 种子均值比）

| trace | ρ | 策略 | flat 比 | tiered 比 | analytic 比 | oracle 比 | share_tiered | share_info | share_impl |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | shortest | 0.9952 | 0.9676 | 0.9525 | 0.9477 | 0.5805 | 0.8989 | 0.6458 |
| azure_code.csv | 0.65 | hrrn | 0.9957 | 0.9811 | 0.9669 | 0.9477 | 0.3046 | 0.6002 | 0.5075 |
| azure_code.csv | 0.85 | shortest | 0.9459 | 0.842 | 0.7695 | 0.7639 | 0.5708 | 0.9693 | 0.5889 |
| azure_code.csv | 0.85 | hrrn | 0.9856 | 0.92 | 0.8411 | 0.7639 | 0.2957 | 0.6516 | 0.4538 |
| azure_code.csv | 1.0 | shortest | 0.9453 | 0.7068 | 0.5399 | 0.5362 | 0.583 | 0.991 | 0.5883 |
| azure_code.csv | 1.0 | hrrn | 0.9645 | 0.8384 | 0.6739 | 0.5362 | 0.2945 | 0.6786 | 0.4339 |
| azure_code.csv | 1.5 | shortest | 0.9419 | 0.6524 | 0.2856 | 0.2811 | 0.4381 | 0.9932 | 0.4411 |
| azure_code.csv | 1.5 | hrrn | 0.9463 | 0.7536 | 0.4406 | 0.2811 | 0.2898 | 0.7602 | 0.3812 |
| azure_conv.csv | 0.65 | shortest | 0.9648 | 0.9581 | 0.9567 | 0.9537 | 0.5972 | 0.7237 | 0.8252 |
| azure_conv.csv | 0.65 | hrrn | 0.9774 | 0.9724 | 0.9708 | 0.9537 | 0.2133 | 0.2795 | 0.7631 |
| azure_conv.csv | 0.85 | shortest | 0.873 | 0.8532 | 0.8418 | 0.8354 | 0.5253 | 0.8303 | 0.6327 |
| azure_conv.csv | 0.85 | hrrn | 0.918 | 0.9013 | 0.8951 | 0.8354 | 0.2021 | 0.2767 | 0.7302 |
| azure_conv.csv | 1.0 | shortest | 0.7378 | 0.6824 | 0.6569 | 0.643 | 0.5848 | 0.8535 | 0.6852 |
| azure_conv.csv | 1.0 | hrrn | 0.8363 | 0.801 | 0.7882 | 0.643 | 0.1825 | 0.249 | 0.733 |
| azure_conv.csv | 1.5 | shortest | 0.586 | 0.5213 | 0.4893 | 0.4558 | 0.4966 | 0.7428 | 0.6685 |
| azure_conv.csv | 1.5 | hrrn | 0.7103 | 0.6539 | 0.6299 | 0.4558 | 0.2216 | 0.3157 | 0.7019 |

## 四、各模式可达份额

| trace | ρ | 策略 | 模式 | flat 比 | 该模式比 | oracle 比 | 可达份额 | 逐种子份额中位 | 优于 flat 的种子数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | shortest | flat | 0.9952 | 0.9952 | 0.9477 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 0.65 | shortest | tiered | 0.9952 | 0.9676 | 0.9477 | 0.5805 | 0.6142 | 10/10 |
| azure_code.csv | 0.65 | shortest | tiered_slack1 | 0.9952 | 0.9676 | 0.9477 | 0.5805 | 0.6142 | 10/10 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_0.3 | 0.9952 | 0.9712 | 0.9477 | 0.5046 | 0.4897 | 10/10 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_1.0 | 0.9952 | 0.982 | 0.9477 | 0.2786 | 0.2059 | 7/10 |
| azure_code.csv | 0.65 | shortest | tiered_analytic | 0.9952 | 0.9525 | 0.9477 | 0.8989 | 0.9641 | 10/10 |
| azure_code.csv | 0.65 | hrrn | flat | 0.9957 | 0.9957 | 0.9477 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 0.65 | hrrn | tiered | 0.9957 | 0.9811 | 0.9477 | 0.3046 | 0.3137 | 9/10 |
| azure_code.csv | 0.65 | hrrn | tiered_slack1 | 0.9957 | 0.9811 | 0.9477 | 0.3046 | 0.3137 | 9/10 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_0.3 | 0.9957 | 0.9827 | 0.9477 | 0.2713 | 0.2161 | 8/10 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_1.0 | 0.9957 | 0.991 | 0.9477 | 0.0987 | 0.0 | 4/10 |
| azure_code.csv | 0.65 | hrrn | tiered_analytic | 0.9957 | 0.9669 | 0.9477 | 0.6002 | 0.469 | 9/10 |
| azure_code.csv | 0.85 | shortest | flat | 0.9459 | 0.9459 | 0.7639 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 0.85 | shortest | tiered | 0.9459 | 0.842 | 0.7639 | 0.5708 | 0.5807 | 10/10 |
| azure_code.csv | 0.85 | shortest | tiered_slack1 | 0.9459 | 0.842 | 0.7639 | 0.5708 | 0.5807 | 10/10 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_0.3 | 0.9459 | 0.8597 | 0.7639 | 0.4737 | 0.509 | 9/10 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_1.0 | 0.9459 | 0.9033 | 0.7639 | 0.2345 | 0.2567 | 8/10 |
| azure_code.csv | 0.85 | shortest | tiered_analytic | 0.9459 | 0.7695 | 0.7639 | 0.9693 | 0.9756 | 10/10 |
| azure_code.csv | 0.85 | hrrn | flat | 0.9856 | 0.9856 | 0.7639 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 0.85 | hrrn | tiered | 0.9856 | 0.92 | 0.7639 | 0.2957 | 0.3138 | 10/10 |
| azure_code.csv | 0.85 | hrrn | tiered_slack1 | 0.9856 | 0.92 | 0.7639 | 0.2957 | 0.3138 | 10/10 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_0.3 | 0.9856 | 0.9332 | 0.7639 | 0.2362 | 0.2677 | 10/10 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_1.0 | 0.9856 | 0.9579 | 0.7639 | 0.1249 | 0.1102 | 9/10 |
| azure_code.csv | 0.85 | hrrn | tiered_analytic | 0.9856 | 0.8411 | 0.7639 | 0.6516 | 0.6069 | 10/10 |
| azure_code.csv | 1.0 | shortest | flat | 0.9453 | 0.9453 | 0.5362 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 1.0 | shortest | tiered | 0.9453 | 0.7068 | 0.5362 | 0.583 | 0.634 | 10/10 |
| azure_code.csv | 1.0 | shortest | tiered_slack1 | 0.9453 | 0.7068 | 0.5362 | 0.583 | 0.634 | 10/10 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_0.3 | 0.9453 | 0.7418 | 0.5362 | 0.4974 | 0.4901 | 10/10 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_1.0 | 0.9453 | 0.8438 | 0.5362 | 0.2482 | 0.2045 | 10/10 |
| azure_code.csv | 1.0 | shortest | tiered_analytic | 0.9453 | 0.5399 | 0.5362 | 0.991 | 0.99 | 10/10 |
| azure_code.csv | 1.0 | hrrn | flat | 0.9645 | 0.9645 | 0.5362 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 1.0 | hrrn | tiered | 0.9645 | 0.8384 | 0.5362 | 0.2945 | 0.3077 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered_slack1 | 0.9645 | 0.8384 | 0.5362 | 0.2945 | 0.3077 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_0.3 | 0.9645 | 0.8618 | 0.5362 | 0.2397 | 0.2589 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_1.0 | 0.9645 | 0.9188 | 0.5362 | 0.1068 | 0.0851 | 10/10 |
| azure_code.csv | 1.0 | hrrn | tiered_analytic | 0.9645 | 0.6739 | 0.5362 | 0.6786 | 0.6395 | 10/10 |
| azure_code.csv | 1.5 | shortest | flat | 0.9419 | 0.9419 | 0.2811 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 1.5 | shortest | tiered | 0.9419 | 0.6524 | 0.2811 | 0.4381 | 0.4489 | 10/10 |
| azure_code.csv | 1.5 | shortest | tiered_slack1 | 0.9419 | 0.6524 | 0.2811 | 0.4381 | 0.4489 | 10/10 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_0.3 | 0.9419 | 0.6734 | 0.2811 | 0.4064 | 0.3957 | 10/10 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_1.0 | 0.9419 | 0.7876 | 0.2811 | 0.2335 | 0.2848 | 7/10 |
| azure_code.csv | 1.5 | shortest | tiered_analytic | 0.9419 | 0.2856 | 0.2811 | 0.9932 | 0.9928 | 10/10 |
| azure_code.csv | 1.5 | hrrn | flat | 0.9463 | 0.9463 | 0.2811 | 0.0 | 0.0 | 0/10 |
| azure_code.csv | 1.5 | hrrn | tiered | 0.9463 | 0.7536 | 0.2811 | 0.2898 | 0.2952 | 10/10 |
| azure_code.csv | 1.5 | hrrn | tiered_slack1 | 0.9463 | 0.7536 | 0.2811 | 0.2898 | 0.2952 | 10/10 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_0.3 | 0.9463 | 0.7694 | 0.2811 | 0.2659 | 0.2843 | 10/10 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_1.0 | 0.9463 | 0.8521 | 0.2811 | 0.1416 | 0.1291 | 10/10 |
| azure_code.csv | 1.5 | hrrn | tiered_analytic | 0.9463 | 0.4406 | 0.2811 | 0.7602 | 0.7576 | 10/10 |
| azure_conv.csv | 0.65 | shortest | flat | 0.9648 | 0.9648 | 0.9537 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 0.65 | shortest | tiered | 0.9648 | 0.9581 | 0.9537 | 0.5972 | 0.5252 | 8/10 |
| azure_conv.csv | 0.65 | shortest | tiered_slack1 | 0.9648 | 0.9581 | 0.9537 | 0.5972 | 0.5252 | 8/10 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_0.3 | 0.9648 | 0.9625 | 0.9537 | 0.2066 | 0.25 | 6/10 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_1.0 | 0.9648 | 0.9656 | 0.9537 | -0.0752 | 0.0195 | 5/10 |
| azure_conv.csv | 0.65 | shortest | tiered_analytic | 0.9648 | 0.9567 | 0.9537 | 0.7237 | 0.6613 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | flat | 0.9774 | 0.9774 | 0.9537 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 0.65 | hrrn | tiered | 0.9774 | 0.9724 | 0.9537 | 0.2133 | 0.1808 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | tiered_slack1 | 0.9774 | 0.9724 | 0.9537 | 0.2133 | 0.1808 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_0.3 | 0.9774 | 0.9765 | 0.9537 | 0.0403 | -0.0198 | 4/10 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_1.0 | 0.9774 | 0.9774 | 0.9537 | 0.0016 | -0.0119 | 4/10 |
| azure_conv.csv | 0.65 | hrrn | tiered_analytic | 0.9774 | 0.9708 | 0.9537 | 0.2795 | 0.2647 | 10/10 |
| azure_conv.csv | 0.85 | shortest | flat | 0.873 | 0.873 | 0.8354 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 0.85 | shortest | tiered | 0.873 | 0.8532 | 0.8354 | 0.5253 | 0.4237 | 10/10 |
| azure_conv.csv | 0.85 | shortest | tiered_slack1 | 0.873 | 0.8532 | 0.8354 | 0.5253 | 0.4237 | 10/10 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_0.3 | 0.873 | 0.8709 | 0.8354 | 0.0543 | 0.0789 | 7/10 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_1.0 | 0.873 | 0.8727 | 0.8354 | 0.0089 | 0.0001 | 5/10 |
| azure_conv.csv | 0.85 | shortest | tiered_analytic | 0.873 | 0.8418 | 0.8354 | 0.8303 | 0.7352 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | flat | 0.918 | 0.918 | 0.8354 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 0.85 | hrrn | tiered | 0.918 | 0.9013 | 0.8354 | 0.2021 | 0.2042 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | tiered_slack1 | 0.918 | 0.9013 | 0.8354 | 0.2021 | 0.2042 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_0.3 | 0.918 | 0.9124 | 0.8354 | 0.0672 | 0.0737 | 7/10 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_1.0 | 0.918 | 0.9201 | 0.8354 | -0.0252 | -0.0559 | 4/10 |
| azure_conv.csv | 0.85 | hrrn | tiered_analytic | 0.918 | 0.8951 | 0.8354 | 0.2767 | 0.2837 | 10/10 |
| azure_conv.csv | 1.0 | shortest | flat | 0.7378 | 0.7378 | 0.643 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 1.0 | shortest | tiered | 0.7378 | 0.6824 | 0.643 | 0.5848 | 0.5835 | 10/10 |
| azure_conv.csv | 1.0 | shortest | tiered_slack1 | 0.7378 | 0.6824 | 0.643 | 0.5848 | 0.5835 | 10/10 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_0.3 | 0.7378 | 0.7092 | 0.643 | 0.3014 | 0.3342 | 10/10 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_1.0 | 0.7378 | 0.7312 | 0.643 | 0.0693 | 0.0925 | 5/10 |
| azure_conv.csv | 1.0 | shortest | tiered_analytic | 0.7378 | 0.6569 | 0.643 | 0.8535 | 0.8613 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | flat | 0.8363 | 0.8363 | 0.643 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 1.0 | hrrn | tiered | 0.8363 | 0.801 | 0.643 | 0.1825 | 0.1869 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | tiered_slack1 | 0.8363 | 0.801 | 0.643 | 0.1825 | 0.1869 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_0.3 | 0.8363 | 0.8154 | 0.643 | 0.1079 | 0.1279 | 9/10 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_1.0 | 0.8363 | 0.8345 | 0.643 | 0.0091 | 0.0002 | 5/10 |
| azure_conv.csv | 1.0 | hrrn | tiered_analytic | 0.8363 | 0.7882 | 0.643 | 0.249 | 0.2498 | 10/10 |
| azure_conv.csv | 1.5 | shortest | flat | 0.586 | 0.586 | 0.4558 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 1.5 | shortest | tiered | 0.586 | 0.5213 | 0.4558 | 0.4966 | 0.4949 | 10/10 |
| azure_conv.csv | 1.5 | shortest | tiered_slack1 | 0.586 | 0.5213 | 0.4558 | 0.4966 | 0.4949 | 10/10 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_0.3 | 0.586 | 0.5395 | 0.4558 | 0.3571 | 0.3994 | 10/10 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_1.0 | 0.586 | 0.5702 | 0.4558 | 0.1212 | 0.1348 | 7/10 |
| azure_conv.csv | 1.5 | shortest | tiered_analytic | 0.586 | 0.4893 | 0.4558 | 0.7428 | 0.7424 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | flat | 0.7103 | 0.7103 | 0.4558 | 0.0 | 0.0 | 0/10 |
| azure_conv.csv | 1.5 | hrrn | tiered | 0.7103 | 0.6539 | 0.4558 | 0.2216 | 0.2142 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | tiered_slack1 | 0.7103 | 0.6539 | 0.4558 | 0.2216 | 0.2142 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_0.3 | 0.7103 | 0.6731 | 0.4558 | 0.1462 | 0.1534 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_1.0 | 0.7103 | 0.7015 | 0.4558 | 0.0344 | 0.0294 | 7/10 |
| azure_conv.csv | 1.5 | hrrn | tiered_analytic | 0.7103 | 0.6299 | 0.4558 | 0.3157 | 0.3152 | 10/10 |

## 五、预测器诊断（派发时刻预测值 vs 实测服务时间）

| trace | ρ | 策略 | 模式 | MAE(ms) | Spearman |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | hrrn | flat | 134.361 | 0.2208 |
| azure_code.csv | 0.65 | hrrn | tiered | 78.966 | 0.7962 |
| azure_code.csv | 0.65 | hrrn | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_0.3 | 86.87 | 0.7236 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_1.0 | 115.951 | 0.4301 |
| azure_code.csv | 0.65 | hrrn | tiered_slack1 | 78.966 | 0.7962 |
| azure_code.csv | 0.65 | shortest | flat | 134.504 | 0.2206 |
| azure_code.csv | 0.65 | shortest | tiered | 78.956 | 0.7966 |
| azure_code.csv | 0.65 | shortest | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_0.3 | 86.883 | 0.7236 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_1.0 | 115.924 | 0.4303 |
| azure_code.csv | 0.65 | shortest | tiered_slack1 | 78.956 | 0.7966 |
| azure_code.csv | 0.85 | hrrn | flat | 133.653 | 0.2215 |
| azure_code.csv | 0.85 | hrrn | tiered | 79.22 | 0.7968 |
| azure_code.csv | 0.85 | hrrn | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_0.3 | 87.123 | 0.7238 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_1.0 | 115.783 | 0.4292 |
| azure_code.csv | 0.85 | hrrn | tiered_slack1 | 79.22 | 0.7968 |
| azure_code.csv | 0.85 | shortest | flat | 134.128 | 0.219 |
| azure_code.csv | 0.85 | shortest | tiered | 79.165 | 0.7963 |
| azure_code.csv | 0.85 | shortest | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_0.3 | 86.917 | 0.7236 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_1.0 | 115.247 | 0.4294 |
| azure_code.csv | 0.85 | shortest | tiered_slack1 | 79.165 | 0.7963 |
| azure_code.csv | 1.0 | hrrn | flat | 133.322 | 0.2191 |
| azure_code.csv | 1.0 | hrrn | tiered | 79.139 | 0.7964 |
| azure_code.csv | 1.0 | hrrn | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_0.3 | 87.134 | 0.721 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_1.0 | 115.903 | 0.429 |
| azure_code.csv | 1.0 | hrrn | tiered_slack1 | 79.139 | 0.7964 |
| azure_code.csv | 1.0 | shortest | flat | 134.262 | 0.2193 |
| azure_code.csv | 1.0 | shortest | tiered | 79.248 | 0.7965 |
| azure_code.csv | 1.0 | shortest | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_0.3 | 87.332 | 0.7211 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_1.0 | 116.282 | 0.4275 |
| azure_code.csv | 1.0 | shortest | tiered_slack1 | 79.248 | 0.7965 |
| azure_code.csv | 1.5 | hrrn | flat | 134.132 | 0.2242 |
| azure_code.csv | 1.5 | hrrn | tiered | 80.434 | 0.7901 |
| azure_code.csv | 1.5 | hrrn | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_0.3 | 87.808 | 0.7156 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_1.0 | 116.635 | 0.4212 |
| azure_code.csv | 1.5 | hrrn | tiered_slack1 | 80.434 | 0.7901 |
| azure_code.csv | 1.5 | shortest | flat | 130.136 | 0.2282 |
| azure_code.csv | 1.5 | shortest | tiered | 81.649 | 0.7804 |
| azure_code.csv | 1.5 | shortest | tiered_analytic | 23.852 | 0.9565 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_0.3 | 89.078 | 0.7062 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_1.0 | 115.505 | 0.4089 |
| azure_code.csv | 1.5 | shortest | tiered_slack1 | 81.649 | 0.7804 |
| azure_conv.csv | 0.65 | hrrn | flat | 344.88 | 0.6674 |
| azure_conv.csv | 0.65 | hrrn | tiered | 237.543 | 0.8158 |
| azure_conv.csv | 0.65 | hrrn | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_0.3 | 286.781 | 0.7785 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_1.0 | 383.114 | 0.6612 |
| azure_conv.csv | 0.65 | hrrn | tiered_slack1 | 237.543 | 0.8158 |
| azure_conv.csv | 0.65 | shortest | flat | 345.191 | 0.6669 |
| azure_conv.csv | 0.65 | shortest | tiered | 237.759 | 0.8155 |
| azure_conv.csv | 0.65 | shortest | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_0.3 | 286.416 | 0.7789 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_1.0 | 383.209 | 0.6611 |
| azure_conv.csv | 0.65 | shortest | tiered_slack1 | 237.759 | 0.8155 |
| azure_conv.csv | 0.85 | hrrn | flat | 345.408 | 0.6672 |
| azure_conv.csv | 0.85 | hrrn | tiered | 238.035 | 0.8137 |
| azure_conv.csv | 0.85 | hrrn | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_0.3 | 287.293 | 0.7767 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_1.0 | 383.432 | 0.6588 |
| azure_conv.csv | 0.85 | hrrn | tiered_slack1 | 238.035 | 0.8137 |
| azure_conv.csv | 0.85 | shortest | flat | 346.045 | 0.6655 |
| azure_conv.csv | 0.85 | shortest | tiered | 238.305 | 0.8137 |
| azure_conv.csv | 0.85 | shortest | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_0.3 | 286.935 | 0.7772 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_1.0 | 384.197 | 0.6589 |
| azure_conv.csv | 0.85 | shortest | tiered_slack1 | 238.305 | 0.8137 |
| azure_conv.csv | 1.0 | hrrn | flat | 345.977 | 0.6653 |
| azure_conv.csv | 1.0 | hrrn | tiered | 237.585 | 0.8143 |
| azure_conv.csv | 1.0 | hrrn | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_0.3 | 286.606 | 0.7772 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_1.0 | 382.564 | 0.659 |
| azure_conv.csv | 1.0 | hrrn | tiered_slack1 | 237.585 | 0.8143 |
| azure_conv.csv | 1.0 | shortest | flat | 346.349 | 0.6651 |
| azure_conv.csv | 1.0 | shortest | tiered | 237.771 | 0.8135 |
| azure_conv.csv | 1.0 | shortest | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_0.3 | 286.777 | 0.7775 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_1.0 | 383.19 | 0.6579 |
| azure_conv.csv | 1.0 | shortest | tiered_slack1 | 237.771 | 0.8135 |
| azure_conv.csv | 1.5 | hrrn | flat | 344.291 | 0.6647 |
| azure_conv.csv | 1.5 | hrrn | tiered | 231.168 | 0.821 |
| azure_conv.csv | 1.5 | hrrn | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_0.3 | 280.34 | 0.7823 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_1.0 | 374.264 | 0.6612 |
| azure_conv.csv | 1.5 | hrrn | tiered_slack1 | 231.168 | 0.821 |
| azure_conv.csv | 1.5 | shortest | flat | 343.365 | 0.665 |
| azure_conv.csv | 1.5 | shortest | tiered | 227.672 | 0.8283 |
| azure_conv.csv | 1.5 | shortest | tiered_analytic | 132.354 | 0.9588 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_0.3 | 273.687 | 0.7882 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_1.0 | 371.281 | 0.6643 |
| azure_conv.csv | 1.5 | shortest | tiered_slack1 | 227.672 | 0.8283 |

## 六、预测器计数（键空间与回退）

| trace | ρ | 策略 | 模式 | predict 调用 | distinct_keys | 分组命中率 | 全局回退率 | 冷启动率 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | hrrn | flat | 1282.2 | 29.1 | 0.941994 | 0.053978 | 0.004028 |
| azure_code.csv | 0.65 | hrrn | tiered | 1258.3 | 116.6 | 0.756457 | 0.239461 | 0.004082 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_0.3 | 1259.7 | 127.1 | 0.735355 | 0.260573 | 0.004072 |
| azure_code.csv | 0.65 | hrrn | tiered_noisy_1.0 | 1271.9 | 166.4 | 0.657341 | 0.338614 | 0.004045 |
| azure_code.csv | 0.65 | hrrn | tiered_slack1 | 1258.3 | 116.6 | 0.756457 | 0.239461 | 0.004082 |
| azure_code.csv | 0.65 | shortest | flat | 1284.7 | 29.1 | 0.940561 | 0.055417 | 0.004022 |
| azure_code.csv | 0.65 | shortest | tiered | 1237.7 | 116.6 | 0.749486 | 0.246371 | 0.004143 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_0.3 | 1241.3 | 127.1 | 0.721952 | 0.273926 | 0.004122 |
| azure_code.csv | 0.65 | shortest | tiered_noisy_1.0 | 1256.5 | 166.4 | 0.651046 | 0.344868 | 0.004087 |
| azure_code.csv | 0.65 | shortest | tiered_slack1 | 1237.7 | 116.6 | 0.749486 | 0.246371 | 0.004143 |
| azure_code.csv | 0.85 | hrrn | flat | 2687.3 | 29.1 | 0.948564 | 0.049005 | 0.00243 |
| azure_code.csv | 0.85 | hrrn | tiered | 2439.6 | 116.6 | 0.750827 | 0.246548 | 0.002625 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_0.3 | 2489.3 | 127.1 | 0.725138 | 0.272277 | 0.002585 |
| azure_code.csv | 0.85 | hrrn | tiered_noisy_1.0 | 2577.0 | 166.4 | 0.650456 | 0.34706 | 0.002484 |
| azure_code.csv | 0.85 | hrrn | tiered_slack1 | 2439.6 | 116.6 | 0.750827 | 0.246548 | 0.002625 |
| azure_code.csv | 0.85 | shortest | flat | 2512.6 | 29.1 | 0.948673 | 0.048829 | 0.002497 |
| azure_code.csv | 0.85 | shortest | tiered | 2132.2 | 116.6 | 0.731854 | 0.265253 | 0.002893 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_0.3 | 2205.7 | 127.1 | 0.719721 | 0.277477 | 0.002803 |
| azure_code.csv | 0.85 | shortest | tiered_noisy_1.0 | 2360.8 | 166.4 | 0.636971 | 0.360373 | 0.002656 |
| azure_code.csv | 0.85 | shortest | tiered_slack1 | 2132.2 | 116.6 | 0.731854 | 0.265253 | 0.002893 |
| azure_code.csv | 1.0 | hrrn | flat | 6320.7 | 29.1 | 0.962227 | 0.036685 | 0.001087 |
| azure_code.csv | 1.0 | hrrn | tiered | 5384.9 | 116.6 | 0.769951 | 0.228786 | 0.001264 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_0.3 | 5562.8 | 127.1 | 0.742063 | 0.256715 | 0.001221 |
| azure_code.csv | 1.0 | hrrn | tiered_noisy_1.0 | 5956.9 | 166.4 | 0.667945 | 0.330918 | 0.001137 |
| azure_code.csv | 1.0 | hrrn | tiered_slack1 | 5384.9 | 116.6 | 0.769951 | 0.228786 | 0.001264 |
| azure_code.csv | 1.0 | shortest | flat | 6083.6 | 29.1 | 0.961415 | 0.037484 | 0.001101 |
| azure_code.csv | 1.0 | shortest | tiered | 4355.2 | 116.6 | 0.751738 | 0.246712 | 0.00155 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_0.3 | 4626.6 | 127.1 | 0.730873 | 0.267671 | 0.001456 |
| azure_code.csv | 1.0 | shortest | tiered_noisy_1.0 | 5301.2 | 166.4 | 0.675805 | 0.322949 | 0.001246 |
| azure_code.csv | 1.0 | shortest | tiered_slack1 | 4355.2 | 116.6 | 0.751738 | 0.246712 | 0.00155 |
| azure_code.csv | 1.5 | hrrn | flat | 37363.7 | 29.1 | 0.979039 | 0.020782 | 0.000179 |
| azure_code.csv | 1.5 | hrrn | tiered | 31420.2 | 116.6 | 0.787987 | 0.211799 | 0.000214 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_0.3 | 31852.4 | 127.1 | 0.760475 | 0.239316 | 0.000209 |
| azure_code.csv | 1.5 | hrrn | tiered_noisy_1.0 | 34897.1 | 166.4 | 0.680096 | 0.319713 | 0.000191 |
| azure_code.csv | 1.5 | hrrn | tiered_slack1 | 31420.2 | 116.6 | 0.787987 | 0.211799 | 0.000214 |
| azure_code.csv | 1.5 | shortest | flat | 36984.3 | 29.1 | 0.969609 | 0.030209 | 0.000183 |
| azure_code.csv | 1.5 | shortest | tiered | 26149.5 | 116.6 | 0.756608 | 0.243137 | 0.000254 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_0.3 | 27209.3 | 127.1 | 0.732664 | 0.267092 | 0.000244 |
| azure_code.csv | 1.5 | shortest | tiered_noisy_1.0 | 31493.2 | 166.4 | 0.635618 | 0.364172 | 0.00021 |
| azure_code.csv | 1.5 | shortest | tiered_slack1 | 26149.5 | 116.6 | 0.756608 | 0.243137 | 0.000254 |
| azure_conv.csv | 0.65 | hrrn | flat | 1242.6 | 18.5 | 0.959289 | 0.036925 | 0.003785 |
| azure_conv.csv | 0.65 | hrrn | tiered | 1232.5 | 52.1 | 0.892203 | 0.103987 | 0.003811 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_0.3 | 1241.8 | 60.4 | 0.872199 | 0.124016 | 0.003785 |
| azure_conv.csv | 0.65 | hrrn | tiered_noisy_1.0 | 1241.0 | 89.7 | 0.814892 | 0.181321 | 0.003787 |
| azure_conv.csv | 0.65 | hrrn | tiered_slack1 | 1232.5 | 52.1 | 0.892203 | 0.103987 | 0.003811 |
| azure_conv.csv | 0.65 | shortest | flat | 1224.6 | 18.5 | 0.962234 | 0.033939 | 0.003827 |
| azure_conv.csv | 0.65 | shortest | tiered | 1211.6 | 52.1 | 0.894938 | 0.101196 | 0.003866 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_0.3 | 1220.6 | 60.4 | 0.875434 | 0.120726 | 0.00384 |
| azure_conv.csv | 0.65 | shortest | tiered_noisy_1.0 | 1226.3 | 89.7 | 0.819851 | 0.176326 | 0.003823 |
| azure_conv.csv | 0.65 | shortest | tiered_slack1 | 1211.6 | 52.1 | 0.894938 | 0.101196 | 0.003866 |
| azure_conv.csv | 0.85 | hrrn | flat | 2065.5 | 18.5 | 0.965676 | 0.031344 | 0.00298 |
| azure_conv.csv | 0.85 | hrrn | tiered | 2001.4 | 52.1 | 0.899784 | 0.097172 | 0.003044 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_0.3 | 2045.8 | 60.4 | 0.882251 | 0.114756 | 0.002993 |
| azure_conv.csv | 0.85 | hrrn | tiered_noisy_1.0 | 2067.2 | 89.7 | 0.820072 | 0.176966 | 0.002962 |
| azure_conv.csv | 0.85 | hrrn | tiered_slack1 | 2001.4 | 52.1 | 0.899784 | 0.097172 | 0.003044 |
| azure_conv.csv | 0.85 | shortest | flat | 1916.2 | 18.5 | 0.969072 | 0.027778 | 0.003149 |
| azure_conv.csv | 0.85 | shortest | tiered | 1840.8 | 52.1 | 0.90945 | 0.087311 | 0.003239 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_0.3 | 1903.4 | 60.4 | 0.892222 | 0.10461 | 0.003168 |
| azure_conv.csv | 0.85 | shortest | tiered_noisy_1.0 | 1915.3 | 89.7 | 0.842621 | 0.154247 | 0.003132 |
| azure_conv.csv | 0.85 | shortest | tiered_slack1 | 1840.8 | 52.1 | 0.90945 | 0.087311 | 0.003239 |
| azure_conv.csv | 1.0 | hrrn | flat | 5330.4 | 18.5 | 0.973706 | 0.024852 | 0.001442 |
| azure_conv.csv | 1.0 | hrrn | tiered | 5052.8 | 52.1 | 0.915406 | 0.083096 | 0.001497 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_0.3 | 5155.0 | 60.4 | 0.899175 | 0.099357 | 0.001468 |
| azure_conv.csv | 1.0 | hrrn | tiered_noisy_1.0 | 5329.7 | 89.7 | 0.848345 | 0.150214 | 0.001441 |
| azure_conv.csv | 1.0 | hrrn | tiered_slack1 | 5052.8 | 52.1 | 0.915406 | 0.083096 | 0.001497 |
| azure_conv.csv | 1.0 | shortest | flat | 4476.4 | 18.5 | 0.978789 | 0.019567 | 0.001644 |
| azure_conv.csv | 1.0 | shortest | tiered | 4017.9 | 52.1 | 0.937131 | 0.061119 | 0.00175 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_0.3 | 4275.1 | 60.4 | 0.927766 | 0.070537 | 0.001697 |
| azure_conv.csv | 1.0 | shortest | tiered_noisy_1.0 | 4463.4 | 89.7 | 0.89695 | 0.101389 | 0.001661 |
| azure_conv.csv | 1.0 | shortest | tiered_slack1 | 4017.9 | 52.1 | 0.937131 | 0.061119 | 0.00175 |
| azure_conv.csv | 1.5 | hrrn | flat | 31482.2 | 18.5 | 0.985308 | 0.014481 | 0.000211 |
| azure_conv.csv | 1.5 | hrrn | tiered | 29308.6 | 52.1 | 0.94421 | 0.055565 | 0.000225 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_0.3 | 30065.3 | 60.4 | 0.934541 | 0.065239 | 0.000219 |
| azure_conv.csv | 1.5 | hrrn | tiered_noisy_1.0 | 31301.1 | 89.7 | 0.895948 | 0.10384 | 0.000211 |
| azure_conv.csv | 1.5 | hrrn | tiered_slack1 | 29308.6 | 52.1 | 0.94421 | 0.055565 | 0.000225 |
| azure_conv.csv | 1.5 | shortest | flat | 24683.9 | 18.5 | 0.994584 | 0.005152 | 0.000264 |
| azure_conv.csv | 1.5 | shortest | tiered | 22403.8 | 52.1 | 0.986013 | 0.013693 | 0.000294 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_0.3 | 23005.2 | 60.4 | 0.981661 | 0.018051 | 0.000288 |
| azure_conv.csv | 1.5 | shortest | tiered_noisy_1.0 | 24046.9 | 89.7 | 0.968337 | 0.031389 | 0.000274 |
| azure_conv.csv | 1.5 | shortest | tiered_slack1 | 22403.8 | 52.1 | 0.986013 | 0.013693 | 0.000294 |

## 七、假设判定

- H15.1（验证性）`shortest`：share_info azure_code.csv@ρ=1.0: 0.991、azure_code.csv@ρ=1.5: 0.9932、azure_conv.csv@ρ=1.0: 0.8535、azure_conv.csv@ρ=1.5: 0.7428；4 格全部 ≥0.8=False。
- H15.1（验证性）`hrrn`：share_info azure_code.csv@ρ=1.0: 0.6786、azure_code.csv@ρ=1.5: 0.7602、azure_conv.csv@ρ=1.0: 0.249、azure_conv.csv@ρ=1.5: 0.3157；4 格全部 ≥0.8=False。
- H15.2（探索性）`shortest`：share_impl azure_code.csv@ρ=1.0: 0.5883、azure_code.csv@ρ=1.5: 0.4411、azure_conv.csv@ρ=1.0: 0.6852、azure_conv.csv@ρ=1.5: 0.6685；4 格全部 ≥0.7=False。
- H15.2（探索性）`hrrn`：share_impl azure_code.csv@ρ=1.0: 0.4339、azure_code.csv@ρ=1.5: 0.3812、azure_conv.csv@ρ=1.0: 0.733、azure_conv.csv@ρ=1.5: 0.7019；4 格全部 ≥0.7=False。
- H15.3（探索性，机制）键空间碎片化：1/16 格同时满足 distinct_keys 比 ≥1.5 且回退率 ≥2.0 倍（门槛 12/16）；通过=False。
  - `azure_code.csv` / `shortest` / ρ=0.65：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.246371 → 0.344868（比 1.3998）；满足=False
  - `azure_code.csv` / `shortest` / ρ=0.85：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.265253 → 0.360373（比 1.3586）；满足=False
  - `azure_code.csv` / `shortest` / ρ=1.0：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.246712 → 0.322949（比 1.309）；满足=False
  - `azure_code.csv` / `shortest` / ρ=1.5：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.243137 → 0.364172（比 1.4978）；满足=False
  - `azure_code.csv` / `hrrn` / ρ=0.65：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.239461 → 0.338614（比 1.4141）；满足=False
  - `azure_code.csv` / `hrrn` / ρ=0.85：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.246548 → 0.34706（比 1.4077）；满足=False
  - `azure_code.csv` / `hrrn` / ρ=1.0：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.228786 → 0.330918（比 1.4464）；满足=False
  - `azure_code.csv` / `hrrn` / ρ=1.5：distinct_keys 116.6 → 166.4（比 1.4271），回退率 0.211799 → 0.319713（比 1.5095）；满足=False
  - `azure_conv.csv` / `shortest` / ρ=0.65：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.101196 → 0.176326（比 1.7424）；满足=False
  - `azure_conv.csv` / `shortest` / ρ=0.85：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.087311 → 0.154247（比 1.7666）；满足=False
  - `azure_conv.csv` / `shortest` / ρ=1.0：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.061119 → 0.101389（比 1.6589）；满足=False
  - `azure_conv.csv` / `shortest` / ρ=1.5：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.013693 → 0.031389（比 2.2923）；满足=True
  - `azure_conv.csv` / `hrrn` / ρ=0.65：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.103987 → 0.181321（比 1.7437）；满足=False
  - `azure_conv.csv` / `hrrn` / ρ=0.85：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.097172 → 0.176966（比 1.8212）；满足=False
  - `azure_conv.csv` / `hrrn` / ρ=1.0：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.083096 → 0.150214（比 1.8077）；满足=False
  - `azure_conv.csv` / `hrrn` / ρ=1.5：distinct_keys 52.1 → 89.7（比 1.7217），回退率 0.055565 → 0.10384（比 1.8688）；满足=False
- H15.4（探索性，机制）`tiered_slack1` 对 `tiered_noisy_0.3`：16/16 格满足 slack1 份额 ≥ noisy_0.3 份额（门槛 12/16）；通过=None；构造退化=True；判定=不可判定（构造退化）。退化后该计数等价于 `share(tiered) ≥ share(noisy_0.3)`，不构成预注册问题的答案。
  - `azure_code.csv` / `shortest` / ρ=0.65：slack1=0.5805、noisy_0.3=0.5046；满足=True
  - `azure_code.csv` / `shortest` / ρ=0.85：slack1=0.5708、noisy_0.3=0.4737；满足=True
  - `azure_code.csv` / `shortest` / ρ=1.0：slack1=0.583、noisy_0.3=0.4974；满足=True
  - `azure_code.csv` / `shortest` / ρ=1.5：slack1=0.4381、noisy_0.3=0.4064；满足=True
  - `azure_code.csv` / `hrrn` / ρ=0.65：slack1=0.3046、noisy_0.3=0.2713；满足=True
  - `azure_code.csv` / `hrrn` / ρ=0.85：slack1=0.2957、noisy_0.3=0.2362；满足=True
  - `azure_code.csv` / `hrrn` / ρ=1.0：slack1=0.2945、noisy_0.3=0.2397；满足=True
  - `azure_code.csv` / `hrrn` / ρ=1.5：slack1=0.2898、noisy_0.3=0.2659；满足=True
  - `azure_conv.csv` / `shortest` / ρ=0.65：slack1=0.5972、noisy_0.3=0.2066；满足=True
  - `azure_conv.csv` / `shortest` / ρ=0.85：slack1=0.5253、noisy_0.3=0.0543；满足=True
  - `azure_conv.csv` / `shortest` / ρ=1.0：slack1=0.5848、noisy_0.3=0.3014；满足=True
  - `azure_conv.csv` / `shortest` / ρ=1.5：slack1=0.4966、noisy_0.3=0.3571；满足=True
  - `azure_conv.csv` / `hrrn` / ρ=0.65：slack1=0.2133、noisy_0.3=0.0403；满足=True
  - `azure_conv.csv` / `hrrn` / ρ=0.85：slack1=0.2021、noisy_0.3=0.0672；满足=True
  - `azure_conv.csv` / `hrrn` / ρ=1.0：slack1=0.1825、noisy_0.3=0.1079；满足=True
  - `azure_conv.csv` / `hrrn` / ρ=1.5：slack1=0.2216、noisy_0.3=0.1462；满足=True
- H15.5（探索性）share_info 随过载下降：azure_code.csv: 0.991 → 0.9932、azure_conv.csv: 0.8535 → 0.7428；两条 trace 都成立=False。

