# E16 trace 上的粗档位：标签分辨率与键空间密度哪个占优

预注册：`docs-4v4/results-v2/PREREG_v2.md` §E16（写于实现之前、运行之前）。
口径：与 E14/E15/E18 完全相同的 80 个场景；只在“声明的 `max_new_tokens`”与“预测器分桶”两维变化；纯虚拟时间、确定性。

## 一、设计与构造

- 场景：80 个（2 条 trace × ρ∈[0.65, 0.85, 1.0, 1.5] × 10 种子），每场景 500 请求、capacity 4。
- 模式（6）：`flat`、`tiered`、`tiered_noisy_0.3`、`tiered_noisy_1.0`、`coarse3`、`coarse3_perm`；前 4 个直接复用 E14 的 `with_mode`。
- 臂（2）：`default` = `CountingPredictor(cold_start_ms=500.0, token_bucket=256, window=32)`；`b1024` = `CountingPredictor(cold_start_ms=500.0, token_bucket=1024, window=32)`。
- 运行数：2080 = 80 场景 × （2 参照 + 2 臂 × 6 模式 × 2 策略）。

### 1.1 coarse3 的 caps（来自过滤后全 trace 输出长度的三分位）

| trace | n | c1 | c2 | c3 |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 8819 | 10 | 18 | 1899 |
| `azure_conv.csv` | 19366 | 94 | 357 | 1000 |

### 1.2 coarse3_perm 的置换抽取（按 (trace, seed)，与 ρ 无关）

- 候选：5 个非恒等置换；恒等置换出现次数 = 0。
- 抽到的置换分布：`021`×6，`102`×4，`120`×3，`201`×2，`210`×5。

## 二、校验（不通过即中止）

| 1 E14 逐位复现（default 臂 4 模式 + 参照行） | True | rows=800 values=18240 missing=0 mismatched=0 max_abs_diff=0.000e+00 |
| 2 E18 逐位复现（b1024 臂 tiered 行 vs `dur_b1024_w32`） | True | rows=160 values=5440 missing=0 mismatched=0 max_abs_diff=0.000e+00 |
| 3 档位无关性（fifo：6 模式 × 2 臂；oracle_shortest：6 模式） | True | comparisons=1200 mismatches=0 |
| 4 coarse3 是上界且只有 3 个声明值 | True | requests=40000 violations=0 distinct=3–3 |
| 5 匹配键空间（取值集合相同 + 计数向量是置换；见运行前修订） | True | support_mismatches=0 count_mismatches=0 max_count_delta=52 |
| 6 置换抽取（恒等置换必须为 0） | True | drawn=20 identity=0 |
| 7 配置数与运行数（以运行时为准） | True | modes=6 arms=2 runs=2080 rows_written=2080 |

只报告的补充量：`coarse3_perm` 中声明值低于真实输出的请求数 = 14232（占 40000 的 35.6%）；标签仍与 `coarse3` 相同的请求数 = 9964（实测 24.9%，预注册手算值 13% 有误、正确期望为 20%，见运行前修订）；两个模式计数向量的最大差 = 52（共 40000 请求）。这些都是事后补充的诊断，不参与任何判定。

## 三、份额明细（share = (flat − mode)/(flat − oracle)）

### 3.1 臂 `default`

| trace | ρ | policy | mode | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | share | share_seed_median | seeds_better_than_flat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | tiered | 0.9952 | 0.9676 | 0.9477 | 0.0475 | 0.5805 | 0.6142 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | tiered_noisy_0.3 | 0.9952 | 0.9712 | 0.9477 | 0.0475 | 0.5046 | 0.4897 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | tiered_noisy_1.0 | 0.9952 | 0.982 | 0.9477 | 0.0475 | 0.2786 | 0.2059 | 7/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3 | 0.9952 | 0.9657 | 0.9477 | 0.0475 | 0.6204 | 0.6246 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3_perm | 0.9952 | 0.9657 | 0.9477 | 0.0475 | 0.6204 | 0.6246 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | tiered | 0.9957 | 0.9811 | 0.9477 | 0.048 | 0.3046 | 0.3137 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | tiered_noisy_0.3 | 0.9957 | 0.9827 | 0.9477 | 0.048 | 0.2713 | 0.2161 | 8/10 |
| `azure_code.csv` | 0.65 | hrrn | tiered_noisy_1.0 | 0.9957 | 0.991 | 0.9477 | 0.048 | 0.0987 | 0.0 | 4/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3 | 0.9957 | 0.9782 | 0.9477 | 0.048 | 0.3653 | 0.3716 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_perm | 0.9957 | 0.9782 | 0.9477 | 0.048 | 0.3653 | 0.3716 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | tiered | 0.9459 | 0.842 | 0.7639 | 0.182 | 0.5708 | 0.5807 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | tiered_noisy_0.3 | 0.9459 | 0.8597 | 0.7639 | 0.182 | 0.4737 | 0.509 | 9/10 |
| `azure_code.csv` | 0.85 | shortest | tiered_noisy_1.0 | 0.9459 | 0.9033 | 0.7639 | 0.182 | 0.2345 | 0.2567 | 8/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3 | 0.9459 | 0.8375 | 0.7639 | 0.182 | 0.5958 | 0.5872 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3_perm | 0.9459 | 0.8375 | 0.7639 | 0.182 | 0.5958 | 0.5872 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | tiered | 0.9856 | 0.92 | 0.7639 | 0.2217 | 0.2957 | 0.3138 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | tiered_noisy_0.3 | 0.9856 | 0.9332 | 0.7639 | 0.2217 | 0.2362 | 0.2677 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | tiered_noisy_1.0 | 0.9856 | 0.9579 | 0.7639 | 0.2217 | 0.1249 | 0.1102 | 9/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3 | 0.9856 | 0.9144 | 0.7639 | 0.2217 | 0.3209 | 0.3304 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_perm | 0.9856 | 0.9144 | 0.7639 | 0.2217 | 0.3209 | 0.3304 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | tiered | 0.9453 | 0.7068 | 0.5362 | 0.4091 | 0.583 | 0.634 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | tiered_noisy_0.3 | 0.9453 | 0.7418 | 0.5362 | 0.4091 | 0.4974 | 0.4901 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | tiered_noisy_1.0 | 0.9453 | 0.8438 | 0.5362 | 0.4091 | 0.2482 | 0.2045 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3 | 0.9453 | 0.7364 | 0.5362 | 0.4091 | 0.5108 | 0.4873 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3_perm | 0.9453 | 0.7364 | 0.5362 | 0.4091 | 0.5108 | 0.4873 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | tiered | 0.9645 | 0.8384 | 0.5362 | 0.4283 | 0.2945 | 0.3077 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | tiered_noisy_0.3 | 0.9645 | 0.8618 | 0.5362 | 0.4283 | 0.2397 | 0.2589 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | tiered_noisy_1.0 | 0.9645 | 0.9188 | 0.5362 | 0.4283 | 0.1068 | 0.0851 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3 | 0.9645 | 0.8391 | 0.5362 | 0.4283 | 0.2927 | 0.3093 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_perm | 0.9645 | 0.8391 | 0.5362 | 0.4283 | 0.2927 | 0.3093 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | tiered | 0.9419 | 0.6524 | 0.2811 | 0.6608 | 0.4381 | 0.4489 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | tiered_noisy_0.3 | 0.9419 | 0.6734 | 0.2811 | 0.6608 | 0.4064 | 0.3957 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | tiered_noisy_1.0 | 0.9419 | 0.7876 | 0.2811 | 0.6608 | 0.2335 | 0.2848 | 7/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3 | 0.9419 | 0.561 | 0.2811 | 0.6608 | 0.5764 | 0.5893 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3_perm | 0.9419 | 0.561 | 0.2811 | 0.6608 | 0.5764 | 0.5893 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | tiered | 0.9463 | 0.7536 | 0.2811 | 0.6652 | 0.2898 | 0.2952 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | tiered_noisy_0.3 | 0.9463 | 0.7694 | 0.2811 | 0.6652 | 0.2659 | 0.2843 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | tiered_noisy_1.0 | 0.9463 | 0.8521 | 0.2811 | 0.6652 | 0.1416 | 0.1291 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3 | 0.9463 | 0.7125 | 0.2811 | 0.6652 | 0.3515 | 0.3418 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_perm | 0.9463 | 0.7125 | 0.2811 | 0.6652 | 0.3515 | 0.3418 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | tiered | 0.9648 | 0.9581 | 0.9537 | 0.0111 | 0.5972 | 0.5252 | 8/10 |
| `azure_conv.csv` | 0.65 | shortest | tiered_noisy_0.3 | 0.9648 | 0.9625 | 0.9537 | 0.0111 | 0.2066 | 0.25 | 6/10 |
| `azure_conv.csv` | 0.65 | shortest | tiered_noisy_1.0 | 0.9648 | 0.9656 | 0.9537 | 0.0111 | -0.0752 | 0.0195 | 5/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3 | 0.9648 | 0.9597 | 0.9537 | 0.0111 | 0.452 | 0.4207 | 9/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_perm | 0.9648 | 0.9597 | 0.9537 | 0.0111 | 0.452 | 0.4207 | 9/10 |
| `azure_conv.csv` | 0.65 | hrrn | tiered | 0.9774 | 0.9724 | 0.9537 | 0.0238 | 0.2133 | 0.1808 | 9/10 |
| `azure_conv.csv` | 0.65 | hrrn | tiered_noisy_0.3 | 0.9774 | 0.9765 | 0.9537 | 0.0238 | 0.0403 | -0.0198 | 4/10 |
| `azure_conv.csv` | 0.65 | hrrn | tiered_noisy_1.0 | 0.9774 | 0.9774 | 0.9537 | 0.0238 | 0.0016 | -0.0119 | 4/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3 | 0.9774 | 0.9749 | 0.9537 | 0.0238 | 0.1078 | 0.0898 | 8/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_perm | 0.9774 | 0.9749 | 0.9537 | 0.0238 | 0.1078 | 0.0898 | 8/10 |
| `azure_conv.csv` | 0.85 | shortest | tiered | 0.873 | 0.8532 | 0.8354 | 0.0376 | 0.5253 | 0.4237 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | tiered_noisy_0.3 | 0.873 | 0.8709 | 0.8354 | 0.0376 | 0.0543 | 0.0789 | 7/10 |
| `azure_conv.csv` | 0.85 | shortest | tiered_noisy_1.0 | 0.873 | 0.8727 | 0.8354 | 0.0376 | 0.0089 | 0.0001 | 5/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3 | 0.873 | 0.8651 | 0.8354 | 0.0376 | 0.2088 | 0.2229 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_perm | 0.873 | 0.8651 | 0.8354 | 0.0376 | 0.2088 | 0.2229 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | tiered | 0.918 | 0.9013 | 0.8354 | 0.0826 | 0.2021 | 0.2042 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | tiered_noisy_0.3 | 0.918 | 0.9124 | 0.8354 | 0.0826 | 0.0672 | 0.0737 | 7/10 |
| `azure_conv.csv` | 0.85 | hrrn | tiered_noisy_1.0 | 0.918 | 0.9201 | 0.8354 | 0.0826 | -0.0252 | -0.0559 | 4/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3 | 0.918 | 0.9027 | 0.8354 | 0.0826 | 0.1856 | 0.1864 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_perm | 0.918 | 0.9027 | 0.8354 | 0.0826 | 0.1856 | 0.1864 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | tiered | 0.7378 | 0.6824 | 0.643 | 0.0948 | 0.5848 | 0.5835 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | tiered_noisy_0.3 | 0.7378 | 0.7092 | 0.643 | 0.0948 | 0.3014 | 0.3342 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | tiered_noisy_1.0 | 0.7378 | 0.7312 | 0.643 | 0.0948 | 0.0693 | 0.0925 | 5/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3 | 0.7378 | 0.7105 | 0.643 | 0.0948 | 0.2885 | 0.2953 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_perm | 0.7378 | 0.7105 | 0.643 | 0.0948 | 0.2885 | 0.2953 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | tiered | 0.8363 | 0.801 | 0.643 | 0.1933 | 0.1825 | 0.1869 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | tiered_noisy_0.3 | 0.8363 | 0.8154 | 0.643 | 0.1933 | 0.1079 | 0.1279 | 9/10 |
| `azure_conv.csv` | 1.0 | hrrn | tiered_noisy_1.0 | 0.8363 | 0.8345 | 0.643 | 0.1933 | 0.0091 | 0.0002 | 5/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3 | 0.8363 | 0.8057 | 0.643 | 0.1933 | 0.1583 | 0.1645 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_perm | 0.8363 | 0.8057 | 0.643 | 0.1933 | 0.1583 | 0.1645 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | tiered | 0.586 | 0.5213 | 0.4558 | 0.1302 | 0.4966 | 0.4949 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | tiered_noisy_0.3 | 0.586 | 0.5395 | 0.4558 | 0.1302 | 0.3571 | 0.3994 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | tiered_noisy_1.0 | 0.586 | 0.5702 | 0.4558 | 0.1302 | 0.1212 | 0.1348 | 7/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3 | 0.586 | 0.5409 | 0.4558 | 0.1302 | 0.3462 | 0.329 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_perm | 0.586 | 0.5409 | 0.4558 | 0.1302 | 0.3462 | 0.329 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | tiered | 0.7103 | 0.6539 | 0.4558 | 0.2545 | 0.2216 | 0.2142 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | tiered_noisy_0.3 | 0.7103 | 0.6731 | 0.4558 | 0.2545 | 0.1462 | 0.1534 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | tiered_noisy_1.0 | 0.7103 | 0.7015 | 0.4558 | 0.2545 | 0.0344 | 0.0294 | 7/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3 | 0.7103 | 0.6578 | 0.4558 | 0.2545 | 0.2062 | 0.201 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_perm | 0.7103 | 0.6578 | 0.4558 | 0.2545 | 0.2062 | 0.201 | 10/10 |

### 3.2 臂 `b1024`

| trace | ρ | policy | mode | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | share | share_seed_median | seeds_better_than_flat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | tiered | 0.9925 | 0.9594 | 0.9477 | 0.0449 | 0.738 | 0.8389 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | tiered_noisy_0.3 | 0.9925 | 0.96 | 0.9477 | 0.0449 | 0.7259 | 0.7028 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | tiered_noisy_1.0 | 0.9925 | 0.9765 | 0.9477 | 0.0449 | 0.3569 | 0.4512 | 9/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3 | 0.9925 | 0.9634 | 0.9477 | 0.0449 | 0.6504 | 0.7127 | 9/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3_perm | 0.9925 | 0.9634 | 0.9477 | 0.0449 | 0.6504 | 0.7127 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | tiered | 0.9982 | 0.9748 | 0.9477 | 0.0505 | 0.464 | 0.4238 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | tiered_noisy_0.3 | 0.9982 | 0.9743 | 0.9477 | 0.0505 | 0.4734 | 0.4167 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | tiered_noisy_1.0 | 0.9982 | 0.9895 | 0.9477 | 0.0505 | 0.1731 | 0.1064 | 8/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3 | 0.9982 | 0.9761 | 0.9477 | 0.0505 | 0.4385 | 0.4325 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_perm | 0.9982 | 0.9761 | 0.9477 | 0.0505 | 0.4385 | 0.4325 | 9/10 |
| `azure_code.csv` | 0.85 | shortest | tiered | 0.9309 | 0.8065 | 0.7639 | 0.167 | 0.7451 | 0.7996 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | tiered_noisy_0.3 | 0.9309 | 0.8147 | 0.7639 | 0.167 | 0.696 | 0.7317 | 9/10 |
| `azure_code.csv` | 0.85 | shortest | tiered_noisy_1.0 | 0.9309 | 0.8685 | 0.7639 | 0.167 | 0.3736 | 0.3528 | 8/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3 | 0.9309 | 0.8287 | 0.7639 | 0.167 | 0.6121 | 0.6473 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3_perm | 0.9309 | 0.8287 | 0.7639 | 0.167 | 0.6121 | 0.6473 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | tiered | 0.9889 | 0.891 | 0.7639 | 0.2251 | 0.4352 | 0.4435 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | tiered_noisy_0.3 | 0.9889 | 0.9028 | 0.7639 | 0.2251 | 0.3828 | 0.3886 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | tiered_noisy_1.0 | 0.9889 | 0.9438 | 0.7639 | 0.2251 | 0.2006 | 0.2099 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3 | 0.9889 | 0.9051 | 0.7639 | 0.2251 | 0.3724 | 0.3449 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_perm | 0.9889 | 0.9051 | 0.7639 | 0.2251 | 0.3724 | 0.3449 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | tiered | 0.881 | 0.6366 | 0.5362 | 0.3447 | 0.7089 | 0.7827 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | tiered_noisy_0.3 | 0.881 | 0.664 | 0.5362 | 0.3447 | 0.6293 | 0.6852 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | tiered_noisy_1.0 | 0.881 | 0.781 | 0.5362 | 0.3447 | 0.2901 | 0.261 | 9/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3 | 0.881 | 0.6919 | 0.5362 | 0.3447 | 0.5484 | 0.5461 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3_perm | 0.881 | 0.6919 | 0.5362 | 0.3447 | 0.5484 | 0.5461 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | tiered | 0.9708 | 0.7962 | 0.5362 | 0.4346 | 0.4018 | 0.4266 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | tiered_noisy_0.3 | 0.9708 | 0.814 | 0.5362 | 0.4346 | 0.3608 | 0.3718 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | tiered_noisy_1.0 | 0.9708 | 0.8904 | 0.5362 | 0.4346 | 0.1851 | 0.1971 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3 | 0.9708 | 0.8253 | 0.5362 | 0.4346 | 0.335 | 0.3313 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_perm | 0.9708 | 0.8253 | 0.5362 | 0.4346 | 0.335 | 0.3313 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | tiered | 0.8945 | 0.5739 | 0.2811 | 0.6134 | 0.5227 | 0.518 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | tiered_noisy_0.3 | 0.8945 | 0.5687 | 0.2811 | 0.6134 | 0.5311 | 0.5406 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | tiered_noisy_1.0 | 0.8945 | 0.7457 | 0.2811 | 0.6134 | 0.2426 | 0.2603 | 8/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3 | 0.8945 | 0.5519 | 0.2811 | 0.6134 | 0.5586 | 0.5728 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3_perm | 0.8945 | 0.5519 | 0.2811 | 0.6134 | 0.5586 | 0.5728 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | tiered | 0.95 | 0.6837 | 0.2811 | 0.6689 | 0.3981 | 0.3942 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | tiered_noisy_0.3 | 0.95 | 0.6861 | 0.2811 | 0.6689 | 0.3945 | 0.3908 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | tiered_noisy_1.0 | 0.95 | 0.8108 | 0.2811 | 0.6689 | 0.2081 | 0.1871 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3 | 0.95 | 0.6974 | 0.2811 | 0.6689 | 0.3776 | 0.3777 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_perm | 0.95 | 0.6974 | 0.2811 | 0.6689 | 0.3776 | 0.3777 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | tiered | 0.9698 | 0.9576 | 0.9537 | 0.0161 | 0.7534 | 0.7497 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | tiered_noisy_0.3 | 0.9698 | 0.9604 | 0.9537 | 0.0161 | 0.5818 | 0.6286 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | tiered_noisy_1.0 | 0.9698 | 0.968 | 0.9537 | 0.0161 | 0.1103 | 0.2157 | 7/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3 | 0.9698 | 0.9598 | 0.9537 | 0.0161 | 0.6223 | 0.5547 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_perm | 0.9698 | 0.9598 | 0.9537 | 0.0161 | 0.6223 | 0.5547 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | tiered | 0.9823 | 0.9711 | 0.9537 | 0.0286 | 0.3918 | 0.4119 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | tiered_noisy_0.3 | 0.9823 | 0.9755 | 0.9537 | 0.0286 | 0.2372 | 0.2158 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | tiered_noisy_1.0 | 0.9823 | 0.98 | 0.9537 | 0.0286 | 0.0782 | 0.0937 | 8/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3 | 0.9823 | 0.9723 | 0.9537 | 0.0286 | 0.3499 | 0.3482 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_perm | 0.9823 | 0.9723 | 0.9537 | 0.0286 | 0.3499 | 0.3482 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | tiered | 0.8996 | 0.8539 | 0.8354 | 0.0642 | 0.7122 | 0.6635 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | tiered_noisy_0.3 | 0.8996 | 0.8646 | 0.8354 | 0.0642 | 0.5442 | 0.568 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | tiered_noisy_1.0 | 0.8996 | 0.8778 | 0.8354 | 0.0642 | 0.3391 | 0.2925 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3 | 0.8996 | 0.8633 | 0.8354 | 0.0642 | 0.5644 | 0.5612 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_perm | 0.8996 | 0.8633 | 0.8354 | 0.0642 | 0.5644 | 0.5612 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | tiered | 0.9504 | 0.8996 | 0.8354 | 0.115 | 0.441 | 0.4542 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | tiered_noisy_0.3 | 0.9504 | 0.907 | 0.8354 | 0.115 | 0.3767 | 0.3928 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | tiered_noisy_1.0 | 0.9504 | 0.938 | 0.8354 | 0.115 | 0.1073 | 0.122 | 8/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3 | 0.9504 | 0.9033 | 0.8354 | 0.115 | 0.4096 | 0.4064 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_perm | 0.9504 | 0.9033 | 0.8354 | 0.115 | 0.4096 | 0.4064 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | tiered | 0.7853 | 0.6783 | 0.643 | 0.1423 | 0.752 | 0.7106 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | tiered_noisy_0.3 | 0.7853 | 0.7047 | 0.643 | 0.1423 | 0.5666 | 0.5826 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | tiered_noisy_1.0 | 0.7853 | 0.7388 | 0.643 | 0.1423 | 0.327 | 0.3466 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3 | 0.7853 | 0.712 | 0.643 | 0.1423 | 0.515 | 0.5028 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_perm | 0.7853 | 0.712 | 0.643 | 0.1423 | 0.515 | 0.5028 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | tiered | 0.8996 | 0.7948 | 0.643 | 0.2566 | 0.4083 | 0.4132 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | tiered_noisy_0.3 | 0.8996 | 0.8124 | 0.643 | 0.2566 | 0.3399 | 0.3521 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | tiered_noisy_1.0 | 0.8996 | 0.8652 | 0.643 | 0.2566 | 0.1338 | 0.1573 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3 | 0.8996 | 0.8031 | 0.643 | 0.2566 | 0.3759 | 0.3717 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_perm | 0.8996 | 0.8031 | 0.643 | 0.2566 | 0.3759 | 0.3717 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | tiered | 0.6617 | 0.5205 | 0.4558 | 0.2059 | 0.686 | 0.6918 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | tiered_noisy_0.3 | 0.6617 | 0.5394 | 0.4558 | 0.2059 | 0.5941 | 0.5904 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | tiered_noisy_1.0 | 0.6617 | 0.6321 | 0.4558 | 0.2059 | 0.1438 | 0.2198 | 8/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3 | 0.6617 | 0.5402 | 0.4558 | 0.2059 | 0.59 | 0.5849 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_perm | 0.6617 | 0.5402 | 0.4558 | 0.2059 | 0.59 | 0.5849 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | tiered | 0.8191 | 0.6459 | 0.4558 | 0.3633 | 0.4769 | 0.473 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | tiered_noisy_0.3 | 0.8191 | 0.6734 | 0.4558 | 0.3633 | 0.401 | 0.4042 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | tiered_noisy_1.0 | 0.8191 | 0.7567 | 0.4558 | 0.3633 | 0.1719 | 0.1649 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3 | 0.8191 | 0.6555 | 0.4558 | 0.3633 | 0.4503 | 0.4576 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_perm | 0.8191 | 0.6555 | 0.4558 | 0.3633 | 0.4503 | 0.4576 | 10/10 |

## 四、判定

### H16.1（验证性）

- 命中 10/16 格，门槛 12/16，**未通过**。
- 只报告的敏感性：shortest 单策略 5/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | share_coarse3=0.3653；share_tiered=0.3046 | False |
| `azure_code.csv` | 0.65 | shortest | share_coarse3=0.6204；share_tiered=0.5805 | False |
| `azure_code.csv` | 0.85 | hrrn | share_coarse3=0.3209；share_tiered=0.2957 | False |
| `azure_code.csv` | 0.85 | shortest | share_coarse3=0.5958；share_tiered=0.5708 | False |
| `azure_code.csv` | 1.0 | hrrn | share_coarse3=0.2927；share_tiered=0.2945 | True |
| `azure_code.csv` | 1.0 | shortest | share_coarse3=0.5108；share_tiered=0.583 | True |
| `azure_code.csv` | 1.5 | hrrn | share_coarse3=0.3515；share_tiered=0.2898 | False |
| `azure_code.csv` | 1.5 | shortest | share_coarse3=0.5764；share_tiered=0.4381 | False |
| `azure_conv.csv` | 0.65 | hrrn | share_coarse3=0.1078；share_tiered=0.2133 | True |
| `azure_conv.csv` | 0.65 | shortest | share_coarse3=0.452；share_tiered=0.5972 | True |
| `azure_conv.csv` | 0.85 | hrrn | share_coarse3=0.1856；share_tiered=0.2021 | True |
| `azure_conv.csv` | 0.85 | shortest | share_coarse3=0.2088；share_tiered=0.5253 | True |
| `azure_conv.csv` | 1.0 | hrrn | share_coarse3=0.1583；share_tiered=0.1825 | True |
| `azure_conv.csv` | 1.0 | shortest | share_coarse3=0.2885；share_tiered=0.5848 | True |
| `azure_conv.csv` | 1.5 | hrrn | share_coarse3=0.2062；share_tiered=0.2216 | True |
| `azure_conv.csv` | 1.5 | shortest | share_coarse3=0.3462；share_tiered=0.4966 | True |

### H16.2（验证性）

- 命中 0/16 格，门槛 12/16，**未通过**。
- 只报告的敏感性：shortest 单策略 0/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | share_coarse3=0.3653；share_coarse3_perm=0.3653 | False |
| `azure_code.csv` | 0.65 | shortest | share_coarse3=0.6204；share_coarse3_perm=0.6204 | False |
| `azure_code.csv` | 0.85 | hrrn | share_coarse3=0.3209；share_coarse3_perm=0.3209 | False |
| `azure_code.csv` | 0.85 | shortest | share_coarse3=0.5958；share_coarse3_perm=0.5958 | False |
| `azure_code.csv` | 1.0 | hrrn | share_coarse3=0.2927；share_coarse3_perm=0.2927 | False |
| `azure_code.csv` | 1.0 | shortest | share_coarse3=0.5108；share_coarse3_perm=0.5108 | False |
| `azure_code.csv` | 1.5 | hrrn | share_coarse3=0.3515；share_coarse3_perm=0.3515 | False |
| `azure_code.csv` | 1.5 | shortest | share_coarse3=0.5764；share_coarse3_perm=0.5764 | False |
| `azure_conv.csv` | 0.65 | hrrn | share_coarse3=0.1078；share_coarse3_perm=0.1078 | False |
| `azure_conv.csv` | 0.65 | shortest | share_coarse3=0.452；share_coarse3_perm=0.452 | False |
| `azure_conv.csv` | 0.85 | hrrn | share_coarse3=0.1856；share_coarse3_perm=0.1856 | False |
| `azure_conv.csv` | 0.85 | shortest | share_coarse3=0.2088；share_coarse3_perm=0.2088 | False |
| `azure_conv.csv` | 1.0 | hrrn | share_coarse3=0.1583；share_coarse3_perm=0.1583 | False |
| `azure_conv.csv` | 1.0 | shortest | share_coarse3=0.2885；share_coarse3_perm=0.2885 | False |
| `azure_conv.csv` | 1.5 | hrrn | share_coarse3=0.2062；share_coarse3_perm=0.2062 | False |
| `azure_conv.csv` | 1.5 | shortest | share_coarse3=0.3462；share_coarse3_perm=0.3462 | False |

### H16.3（探索性）

- 命中 11/16 格，门槛 8/16，**通过**。
- 只报告的敏感性：shortest 单策略 4/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | delta_default=-0.0607；delta_b1024=0.0255 | True |
| `azure_code.csv` | 0.65 | shortest | delta_default=-0.0399；delta_b1024=0.0877 | True |
| `azure_code.csv` | 0.85 | hrrn | delta_default=-0.0252；delta_b1024=0.0628 | True |
| `azure_code.csv` | 0.85 | shortest | delta_default=-0.025；delta_b1024=0.1329 | True |
| `azure_code.csv` | 1.0 | hrrn | delta_default=0.0017；delta_b1024=0.0668 | True |
| `azure_code.csv` | 1.0 | shortest | delta_default=0.0722；delta_b1024=0.1605 | True |
| `azure_code.csv` | 1.5 | hrrn | delta_default=-0.0617；delta_b1024=0.0205 | True |
| `azure_code.csv` | 1.5 | shortest | delta_default=-0.1384；delta_b1024=-0.0359 | True |
| `azure_conv.csv` | 0.65 | hrrn | delta_default=0.1054；delta_b1024=0.0419 | False |
| `azure_conv.csv` | 0.65 | shortest | delta_default=0.1452；delta_b1024=0.1311 | False |
| `azure_conv.csv` | 0.85 | hrrn | delta_default=0.0164；delta_b1024=0.0315 | True |
| `azure_conv.csv` | 0.85 | shortest | delta_default=0.3165；delta_b1024=0.1477 | False |
| `azure_conv.csv` | 1.0 | hrrn | delta_default=0.0242；delta_b1024=0.0324 | True |
| `azure_conv.csv` | 1.0 | shortest | delta_default=0.2964；delta_b1024=0.237 | False |
| `azure_conv.csv` | 1.5 | hrrn | delta_default=0.0154；delta_b1024=0.0266 | True |
| `azure_conv.csv` | 1.5 | shortest | delta_default=0.1503；delta_b1024=0.096 | False |

### H16.4（探索性）

- 命中 0/16 格，门槛 8/16，**未通过**。
- 只报告的敏感性：shortest 单策略 0/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | share_coarse3_perm=0.3653 | False |
| `azure_code.csv` | 0.65 | shortest | share_coarse3_perm=0.6204 | False |
| `azure_code.csv` | 0.85 | hrrn | share_coarse3_perm=0.3209 | False |
| `azure_code.csv` | 0.85 | shortest | share_coarse3_perm=0.5958 | False |
| `azure_code.csv` | 1.0 | hrrn | share_coarse3_perm=0.2927 | False |
| `azure_code.csv` | 1.0 | shortest | share_coarse3_perm=0.5108 | False |
| `azure_code.csv` | 1.5 | hrrn | share_coarse3_perm=0.3515 | False |
| `azure_code.csv` | 1.5 | shortest | share_coarse3_perm=0.5764 | False |
| `azure_conv.csv` | 0.65 | hrrn | share_coarse3_perm=0.1078 | False |
| `azure_conv.csv` | 0.65 | shortest | share_coarse3_perm=0.452 | False |
| `azure_conv.csv` | 0.85 | hrrn | share_coarse3_perm=0.1856 | False |
| `azure_conv.csv` | 0.85 | shortest | share_coarse3_perm=0.2088 | False |
| `azure_conv.csv` | 1.0 | hrrn | share_coarse3_perm=0.1583 | False |
| `azure_conv.csv` | 1.0 | shortest | share_coarse3_perm=0.2885 | False |
| `azure_conv.csv` | 1.5 | hrrn | share_coarse3_perm=0.2062 | False |
| `azure_conv.csv` | 1.5 | shortest | share_coarse3_perm=0.3462 | False |

### H16.5（探索性）

- 命中 16/16 格，门槛 12/16，**通过**。
- 只报告的敏感性：shortest 单策略 8/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | key_hit_rate_coarse3=0.842807；key_hit_rate_tiered=0.756457 | True |
| `azure_code.csv` | 0.65 | shortest | key_hit_rate_coarse3=0.839963；key_hit_rate_tiered=0.749486 | True |
| `azure_code.csv` | 0.85 | hrrn | key_hit_rate_coarse3=0.846246；key_hit_rate_tiered=0.750827 | True |
| `azure_code.csv` | 0.85 | shortest | key_hit_rate_coarse3=0.84729；key_hit_rate_tiered=0.731854 | True |
| `azure_code.csv` | 1.0 | hrrn | key_hit_rate_coarse3=0.865658；key_hit_rate_tiered=0.769951 | True |
| `azure_code.csv` | 1.0 | shortest | key_hit_rate_coarse3=0.88515；key_hit_rate_tiered=0.751738 | True |
| `azure_code.csv` | 1.5 | hrrn | key_hit_rate_coarse3=0.903851；key_hit_rate_tiered=0.787987 | True |
| `azure_code.csv` | 1.5 | shortest | key_hit_rate_coarse3=0.943187；key_hit_rate_tiered=0.756608 | True |
| `azure_conv.csv` | 0.65 | hrrn | key_hit_rate_coarse3=0.92543；key_hit_rate_tiered=0.892203 | True |
| `azure_conv.csv` | 0.65 | shortest | key_hit_rate_coarse3=0.928041；key_hit_rate_tiered=0.894938 | True |
| `azure_conv.csv` | 0.85 | hrrn | key_hit_rate_coarse3=0.934272；key_hit_rate_tiered=0.899784 | True |
| `azure_conv.csv` | 0.85 | shortest | key_hit_rate_coarse3=0.939124；key_hit_rate_tiered=0.90945 | True |
| `azure_conv.csv` | 1.0 | hrrn | key_hit_rate_coarse3=0.946604；key_hit_rate_tiered=0.915406 | True |
| `azure_conv.csv` | 1.0 | shortest | key_hit_rate_coarse3=0.959841；key_hit_rate_tiered=0.937131 | True |
| `azure_conv.csv` | 1.5 | hrrn | key_hit_rate_coarse3=0.967418；key_hit_rate_tiered=0.94421 | True |
| `azure_conv.csv` | 1.5 | shortest | key_hit_rate_coarse3=0.989558；key_hit_rate_tiered=0.986013 | True |

## 五、预测器质量（只报告）

| trace | ρ | policy | arm | mode | pred_mae_ms | pred_spearman | runs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3 | 96.231 | 0.8384 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 96.231 | 0.8384 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | flat | 130.636 | 0.2693 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | tiered | 66.895 | 0.8622 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | tiered_noisy_0.3 | 75.308 | 0.8096 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | tiered_noisy_1.0 | 111.423 | 0.5295 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3 | 101.781 | 0.8002 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3_perm | 101.781 | 0.8002 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | flat | 134.361 | 0.2208 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | tiered | 78.966 | 0.7962 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | tiered_noisy_0.3 | 86.87 | 0.7236 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | tiered_noisy_1.0 | 115.951 | 0.4301 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3 | 96.034 | 0.8388 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3_perm | 96.034 | 0.8388 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | flat | 130.598 | 0.2699 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | tiered | 66.889 | 0.862 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | tiered_noisy_0.3 | 75.336 | 0.8097 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | tiered_noisy_1.0 | 111.394 | 0.5298 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3 | 101.651 | 0.8003 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3_perm | 101.651 | 0.8003 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | flat | 134.504 | 0.2206 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | tiered | 78.956 | 0.7966 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | tiered_noisy_0.3 | 86.883 | 0.7236 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | tiered_noisy_1.0 | 115.924 | 0.4303 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3 | 96.293 | 0.837 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 96.293 | 0.837 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | flat | 129.993 | 0.2686 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | tiered | 67.319 | 0.8613 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | tiered_noisy_0.3 | 75.655 | 0.809 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | tiered_noisy_1.0 | 110.996 | 0.5273 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3 | 101.578 | 0.8009 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3_perm | 101.578 | 0.8009 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | flat | 133.653 | 0.2215 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | tiered | 79.22 | 0.7968 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | tiered_noisy_0.3 | 87.123 | 0.7238 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | tiered_noisy_1.0 | 115.783 | 0.4292 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3 | 96.501 | 0.8382 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3_perm | 96.501 | 0.8382 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | flat | 130.207 | 0.2687 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | tiered | 67.158 | 0.8613 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | tiered_noisy_0.3 | 75.551 | 0.8092 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | tiered_noisy_1.0 | 110.351 | 0.5281 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3 | 101.603 | 0.7994 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3_perm | 101.603 | 0.7994 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | flat | 134.128 | 0.219 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | tiered | 79.165 | 0.7963 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | tiered_noisy_0.3 | 86.917 | 0.7236 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | tiered_noisy_1.0 | 115.247 | 0.4294 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3 | 96.635 | 0.8364 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 96.635 | 0.8364 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | flat | 129.915 | 0.2666 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | tiered | 67.326 | 0.8597 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | tiered_noisy_0.3 | 75.673 | 0.8079 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | tiered_noisy_1.0 | 110.991 | 0.5287 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3 | 101.496 | 0.8003 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3_perm | 101.496 | 0.8003 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | flat | 133.322 | 0.2191 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | tiered | 79.139 | 0.7964 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | tiered_noisy_0.3 | 87.134 | 0.721 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | tiered_noisy_1.0 | 115.903 | 0.429 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3 | 96.592 | 0.8374 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3_perm | 96.592 | 0.8374 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | flat | 129.858 | 0.2677 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | tiered | 67.413 | 0.8598 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | tiered_noisy_0.3 | 75.936 | 0.8075 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | tiered_noisy_1.0 | 110.418 | 0.5259 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3 | 102.401 | 0.8 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3_perm | 102.401 | 0.8 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | flat | 134.262 | 0.2193 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | tiered | 79.248 | 0.7965 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | tiered_noisy_0.3 | 87.332 | 0.7211 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | tiered_noisy_1.0 | 116.282 | 0.4275 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3 | 95.822 | 0.8353 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 95.822 | 0.8353 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | flat | 129.466 | 0.268 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | tiered | 68.622 | 0.8548 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | tiered_noisy_0.3 | 76.771 | 0.8035 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | tiered_noisy_1.0 | 112.754 | 0.5235 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3 | 102.335 | 0.8014 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3_perm | 102.335 | 0.8014 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | flat | 134.132 | 0.2242 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | tiered | 80.434 | 0.7901 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | tiered_noisy_0.3 | 87.808 | 0.7156 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | tiered_noisy_1.0 | 116.635 | 0.4212 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3 | 92.413 | 0.8364 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3_perm | 92.413 | 0.8364 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | flat | 127.41 | 0.2562 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | tiered | 69.418 | 0.8463 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | tiered_noisy_0.3 | 77.867 | 0.7954 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | tiered_noisy_1.0 | 110.672 | 0.5151 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3 | 99.954 | 0.7994 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3_perm | 99.954 | 0.7994 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | flat | 130.136 | 0.2282 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | tiered | 81.649 | 0.7804 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | tiered_noisy_0.3 | 89.078 | 0.7062 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | tiered_noisy_1.0 | 115.505 | 0.4089 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3 | 237.701 | 0.8486 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 237.701 | 0.8486 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | flat | 523.784 | 0.4666 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | tiered | 210.485 | 0.8575 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | tiered_noisy_0.3 | 283.551 | 0.8142 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | tiered_noisy_1.0 | 475.586 | 0.6089 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3 | 246.695 | 0.8436 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3_perm | 246.695 | 0.8436 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | flat | 344.88 | 0.6674 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | tiered | 237.543 | 0.8158 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | tiered_noisy_0.3 | 286.781 | 0.7785 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | tiered_noisy_1.0 | 383.114 | 0.6612 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3 | 237.822 | 0.8488 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3_perm | 237.822 | 0.8488 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | flat | 523.7 | 0.4665 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | tiered | 210.731 | 0.8572 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | tiered_noisy_0.3 | 283.459 | 0.8142 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | tiered_noisy_1.0 | 475.427 | 0.6094 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3 | 246.861 | 0.8434 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3_perm | 246.861 | 0.8434 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | flat | 345.191 | 0.6669 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | tiered | 237.759 | 0.8155 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | tiered_noisy_0.3 | 286.416 | 0.7789 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | tiered_noisy_1.0 | 383.209 | 0.6611 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3 | 238.198 | 0.8482 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 238.198 | 0.8482 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | flat | 523.005 | 0.4662 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | tiered | 210.972 | 0.8562 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | tiered_noisy_0.3 | 284.025 | 0.8124 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | tiered_noisy_1.0 | 475.196 | 0.6072 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3 | 247.095 | 0.8427 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3_perm | 247.095 | 0.8427 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | flat | 345.408 | 0.6672 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | tiered | 238.035 | 0.8137 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | tiered_noisy_0.3 | 287.293 | 0.7767 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | tiered_noisy_1.0 | 383.432 | 0.6588 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3 | 238.908 | 0.8481 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3_perm | 238.908 | 0.8481 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | flat | 523.304 | 0.4673 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | tiered | 211.68 | 0.8555 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | tiered_noisy_0.3 | 283.939 | 0.8124 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | tiered_noisy_1.0 | 476.697 | 0.6068 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3 | 247.834 | 0.8422 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3_perm | 247.834 | 0.8422 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | flat | 346.045 | 0.6655 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | tiered | 238.305 | 0.8137 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | tiered_noisy_0.3 | 286.935 | 0.7772 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | tiered_noisy_1.0 | 384.197 | 0.6589 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3 | 238.923 | 0.8479 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 238.923 | 0.8479 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | flat | 523.465 | 0.465 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | tiered | 211.284 | 0.8557 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | tiered_noisy_0.3 | 284.201 | 0.812 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | tiered_noisy_1.0 | 475.165 | 0.6072 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3 | 247.861 | 0.8421 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3_perm | 247.861 | 0.8421 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | flat | 345.977 | 0.6653 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | tiered | 237.585 | 0.8143 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | tiered_noisy_0.3 | 286.606 | 0.7772 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | tiered_noisy_1.0 | 382.564 | 0.659 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3 | 239.893 | 0.8475 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3_perm | 239.893 | 0.8475 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | flat | 523.193 | 0.467 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | tiered | 211.807 | 0.8545 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | tiered_noisy_0.3 | 284.462 | 0.8122 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | tiered_noisy_1.0 | 476.405 | 0.6074 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3 | 248.136 | 0.8413 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3_perm | 248.136 | 0.8413 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | flat | 346.349 | 0.6651 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | tiered | 237.771 | 0.8135 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | tiered_noisy_0.3 | 286.777 | 0.7775 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | tiered_noisy_1.0 | 383.19 | 0.6579 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3 | 239.971 | 0.8456 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 239.971 | 0.8456 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | flat | 522.456 | 0.4684 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | tiered | 210.278 | 0.8559 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | tiered_noisy_0.3 | 281.755 | 0.8131 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | tiered_noisy_1.0 | 475.363 | 0.6079 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3 | 243.788 | 0.8442 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3_perm | 243.788 | 0.8442 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | flat | 344.291 | 0.6647 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | tiered | 231.168 | 0.821 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | tiered_noisy_0.3 | 280.34 | 0.7823 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | tiered_noisy_1.0 | 374.264 | 0.6612 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3 | 240.06 | 0.846 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3_perm | 240.06 | 0.846 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | flat | 523.047 | 0.4657 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | tiered | 210.618 | 0.8581 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | tiered_noisy_0.3 | 280.543 | 0.8111 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | tiered_noisy_1.0 | 474.556 | 0.6095 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3 | 242.632 | 0.8476 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3_perm | 242.632 | 0.8476 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | flat | 343.365 | 0.665 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | tiered | 227.672 | 0.8283 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | tiered_noisy_0.3 | 273.687 | 0.7882 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | tiered_noisy_1.0 | 371.281 | 0.6643 | 10 |

## 六、计数器（只报告）

| trace | ρ | policy | arm | mode | predict_calls | key_hits | global_fallbacks | cold_starts | distinct_keys | key_hit_rate | global_fallback_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3 | 1246.5 | 1184.2 | 57.3 | 5.0 | 24.0 | 0.949528 | 0.046366 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 1246.5 | 1184.2 | 57.3 | 5.0 | 24.0 | 0.949528 | 0.046366 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | flat | 1288.4 | 1265.9 | 17.5 | 5.0 | 8.0 | 0.982208 | 0.013777 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | tiered | 1246.8 | 1131.8 | 110.0 | 5.0 | 46.0 | 0.907422 | 0.088478 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | tiered_noisy_0.3 | 1245.3 | 1115.7 | 124.6 | 5.0 | 51.0 | 0.895302 | 0.100601 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | tiered_noisy_1.0 | 1269.8 | 1089.6 | 175.2 | 5.0 | 68.2 | 0.858269 | 0.137676 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3 | 1252.1 | 1056.3 | 190.8 | 5.0 | 77.0 | 0.842807 | 0.153096 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3_perm | 1252.1 | 1056.3 | 190.8 | 5.0 | 77.0 | 0.842807 | 0.153096 |
| `azure_code.csv` | 0.65 | hrrn | default | flat | 1282.2 | 1209.0 | 68.2 | 5.0 | 29.1 | 0.941994 | 0.053978 |
| `azure_code.csv` | 0.65 | hrrn | default | tiered | 1258.3 | 950.8 | 302.5 | 5.0 | 116.6 | 0.756457 | 0.239461 |
| `azure_code.csv` | 0.65 | hrrn | default | tiered_noisy_0.3 | 1259.7 | 925.6 | 329.1 | 5.0 | 127.1 | 0.735355 | 0.260573 |
| `azure_code.csv` | 0.65 | hrrn | default | tiered_noisy_1.0 | 1271.9 | 834.9 | 432.0 | 5.0 | 166.4 | 0.657341 | 0.338614 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3 | 1226.5 | 1164.0 | 57.5 | 5.0 | 24.0 | 0.948478 | 0.047345 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3_perm | 1226.5 | 1164.0 | 57.5 | 5.0 | 24.0 | 0.948478 | 0.047345 |
| `azure_code.csv` | 0.65 | shortest | b1024 | flat | 1279.2 | 1256.6 | 17.6 | 5.0 | 8.0 | 0.982003 | 0.013954 |
| `azure_code.csv` | 0.65 | shortest | b1024 | tiered | 1222.0 | 1103.8 | 113.2 | 5.0 | 46.0 | 0.902628 | 0.093202 |
| `azure_code.csv` | 0.65 | shortest | b1024 | tiered_noisy_0.3 | 1220.0 | 1085.0 | 130.0 | 5.0 | 51.0 | 0.888817 | 0.10701 |
| `azure_code.csv` | 0.65 | shortest | b1024 | tiered_noisy_1.0 | 1252.1 | 1077.7 | 169.4 | 5.0 | 68.2 | 0.859561 | 0.136329 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3 | 1232.0 | 1035.5 | 191.5 | 5.0 | 77.0 | 0.839963 | 0.155889 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3_perm | 1232.0 | 1035.5 | 191.5 | 5.0 | 77.0 | 0.839963 | 0.155889 |
| `azure_code.csv` | 0.65 | shortest | default | flat | 1284.7 | 1209.2 | 70.5 | 5.0 | 29.1 | 0.940561 | 0.055417 |
| `azure_code.csv` | 0.65 | shortest | default | tiered | 1237.7 | 928.9 | 303.8 | 5.0 | 116.6 | 0.749486 | 0.246371 |
| `azure_code.csv` | 0.65 | shortest | default | tiered_noisy_0.3 | 1241.3 | 896.5 | 339.8 | 5.0 | 127.1 | 0.721952 | 0.273926 |
| `azure_code.csv` | 0.65 | shortest | default | tiered_noisy_1.0 | 1256.5 | 819.6 | 431.9 | 5.0 | 166.4 | 0.651046 | 0.344868 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3 | 2370.0 | 2278.5 | 86.1 | 5.4 | 24.0 | 0.95824 | 0.03911 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 2370.0 | 2278.5 | 86.1 | 5.4 | 24.0 | 0.95824 | 0.03911 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | flat | 2703.1 | 2674.1 | 23.6 | 5.4 | 8.0 | 0.987433 | 0.010152 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | tiered | 2328.1 | 2133.1 | 189.6 | 5.4 | 46.0 | 0.912366 | 0.084924 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | tiered_noisy_0.3 | 2371.1 | 2147.8 | 217.9 | 5.4 | 51.0 | 0.901566 | 0.095772 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | tiered_noisy_1.0 | 2532.6 | 2204.4 | 322.8 | 5.4 | 68.2 | 0.866234 | 0.131229 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3 | 2408.0 | 2053.2 | 349.4 | 5.4 | 77.0 | 0.846246 | 0.151132 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3_perm | 2408.0 | 2053.2 | 349.4 | 5.4 | 77.0 | 0.846246 | 0.151132 |
| `azure_code.csv` | 0.85 | hrrn | default | flat | 2687.3 | 2564.6 | 117.3 | 5.4 | 29.1 | 0.948564 | 0.049005 |
| `azure_code.csv` | 0.85 | hrrn | default | tiered | 2439.6 | 1841.6 | 592.6 | 5.4 | 116.6 | 0.750827 | 0.246548 |
| `azure_code.csv` | 0.85 | hrrn | default | tiered_noisy_0.3 | 2489.3 | 1816.6 | 667.3 | 5.4 | 127.1 | 0.725138 | 0.272277 |
| `azure_code.csv` | 0.85 | hrrn | default | tiered_noisy_1.0 | 2577.0 | 1688.9 | 882.7 | 5.4 | 166.4 | 0.650456 | 0.34706 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3 | 2077.1 | 1998.4 | 73.3 | 5.4 | 24.0 | 0.958976 | 0.038123 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3_perm | 2077.1 | 1998.4 | 73.3 | 5.4 | 24.0 | 0.958976 | 0.038123 |
| `azure_code.csv` | 0.85 | shortest | b1024 | flat | 2465.2 | 2439.3 | 20.5 | 5.4 | 8.0 | 0.988032 | 0.009383 |
| `azure_code.csv` | 0.85 | shortest | b1024 | tiered | 2001.0 | 1819.2 | 176.4 | 5.4 | 46.0 | 0.904756 | 0.092221 |
| `azure_code.csv` | 0.85 | shortest | b1024 | tiered_noisy_0.3 | 2018.7 | 1818.1 | 195.2 | 5.4 | 51.0 | 0.896466 | 0.100594 |
| `azure_code.csv` | 0.85 | shortest | b1024 | tiered_noisy_1.0 | 2228.5 | 1934.1 | 289.0 | 5.4 | 68.2 | 0.862214 | 0.135003 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3 | 2102.5 | 1795.2 | 301.9 | 5.4 | 77.0 | 0.84729 | 0.149843 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3_perm | 2102.5 | 1795.2 | 301.9 | 5.4 | 77.0 | 0.84729 | 0.149843 |
| `azure_code.csv` | 0.85 | shortest | default | flat | 2512.6 | 2394.9 | 112.3 | 5.4 | 29.1 | 0.948673 | 0.048829 |
| `azure_code.csv` | 0.85 | shortest | default | tiered | 2132.2 | 1578.1 | 548.7 | 5.4 | 116.6 | 0.731854 | 0.265253 |
| `azure_code.csv` | 0.85 | shortest | default | tiered_noisy_0.3 | 2205.7 | 1606.9 | 593.4 | 5.4 | 127.1 | 0.719721 | 0.277477 |
| `azure_code.csv` | 0.85 | shortest | default | tiered_noisy_1.0 | 2360.8 | 1520.4 | 835.0 | 5.4 | 166.4 | 0.636971 | 0.360373 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3 | 5223.2 | 5073.5 | 144.1 | 5.6 | 24.0 | 0.968707 | 0.030019 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 5223.2 | 5073.5 | 144.1 | 5.6 | 24.0 | 0.968707 | 0.030019 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | flat | 6370.1 | 6330.3 | 34.2 | 5.6 | 8.0 | 0.992769 | 0.006147 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | tiered | 5067.4 | 4706.4 | 355.4 | 5.6 | 46.0 | 0.926099 | 0.072563 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | tiered_noisy_0.3 | 5159.1 | 4721.9 | 431.6 | 5.6 | 51.0 | 0.912064 | 0.086639 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | tiered_noisy_1.0 | 5790.7 | 5140.4 | 644.7 | 5.6 | 68.2 | 0.884894 | 0.113928 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3 | 5320.1 | 4639.8 | 674.7 | 5.6 | 77.0 | 0.865658 | 0.133095 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3_perm | 5320.1 | 4639.8 | 674.7 | 5.6 | 77.0 | 0.865658 | 0.133095 |
| `azure_code.csv` | 1.0 | hrrn | default | flat | 6320.7 | 6107.6 | 207.5 | 5.6 | 29.1 | 0.962227 | 0.036685 |
| `azure_code.csv` | 1.0 | hrrn | default | tiered | 5384.9 | 4169.5 | 1209.8 | 5.6 | 116.6 | 0.769951 | 0.228786 |
| `azure_code.csv` | 1.0 | hrrn | default | tiered_noisy_0.3 | 5562.8 | 4159.4 | 1397.8 | 5.6 | 127.1 | 0.742063 | 0.256715 |
| `azure_code.csv` | 1.0 | hrrn | default | tiered_noisy_1.0 | 5956.9 | 4001.2 | 1950.1 | 5.6 | 166.4 | 0.667945 | 0.330918 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3 | 4147.5 | 4050.9 | 91.0 | 5.6 | 24.0 | 0.973774 | 0.024661 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3_perm | 4147.5 | 4050.9 | 91.0 | 5.6 | 24.0 | 0.973774 | 0.024661 |
| `azure_code.csv` | 1.0 | shortest | b1024 | flat | 5591.6 | 5559.9 | 26.1 | 5.6 | 8.0 | 0.993435 | 0.005381 |
| `azure_code.csv` | 1.0 | shortest | b1024 | tiered | 3733.5 | 3445.3 | 282.6 | 5.6 | 46.0 | 0.916923 | 0.081351 |
| `azure_code.csv` | 1.0 | shortest | b1024 | tiered_noisy_0.3 | 3905.2 | 3567.0 | 332.6 | 5.6 | 51.0 | 0.908207 | 0.090171 |
| `azure_code.csv` | 1.0 | shortest | b1024 | tiered_noisy_1.0 | 4902.4 | 4363.2 | 533.6 | 5.6 | 68.2 | 0.882326 | 0.116319 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3 | 4450.0 | 3967.5 | 476.9 | 5.6 | 77.0 | 0.88515 | 0.113426 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3_perm | 4450.0 | 3967.5 | 476.9 | 5.6 | 77.0 | 0.88515 | 0.113426 |
| `azure_code.csv` | 1.0 | shortest | default | flat | 6083.6 | 5865.9 | 212.1 | 5.6 | 29.1 | 0.961415 | 0.037484 |
| `azure_code.csv` | 1.0 | shortest | default | tiered | 4355.2 | 3305.0 | 1044.6 | 5.6 | 116.6 | 0.751738 | 0.246712 |
| `azure_code.csv` | 1.0 | shortest | default | tiered_noisy_0.3 | 4626.6 | 3418.1 | 1202.9 | 5.6 | 127.1 | 0.730873 | 0.267671 |
| `azure_code.csv` | 1.0 | shortest | default | tiered_noisy_1.0 | 5301.2 | 3626.9 | 1668.7 | 5.6 | 166.4 | 0.675805 | 0.322949 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3 | 28718.1 | 28228.3 | 483.2 | 6.6 | 24.0 | 0.983109 | 0.016658 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 28718.1 | 28228.3 | 483.2 | 6.6 | 24.0 | 0.983109 | 0.016658 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | flat | 37486.5 | 37391.8 | 88.1 | 6.6 | 8.0 | 0.997511 | 0.002311 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | tiered | 29168.4 | 27403.4 | 1758.4 | 6.6 | 46.0 | 0.939556 | 0.060215 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | tiered_noisy_0.3 | 29207.7 | 27273.5 | 1927.6 | 6.6 | 51.0 | 0.934174 | 0.065598 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | tiered_noisy_1.0 | 33640.8 | 30356.3 | 3277.9 | 6.6 | 68.2 | 0.902605 | 0.097196 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3 | 29694.4 | 26834.9 | 2852.9 | 6.6 | 77.0 | 0.903851 | 0.095924 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3_perm | 29694.4 | 26834.9 | 2852.9 | 6.6 | 77.0 | 0.903851 | 0.095924 |
| `azure_code.csv` | 1.5 | hrrn | default | flat | 37363.7 | 36582.1 | 775.0 | 6.6 | 29.1 | 0.979039 | 0.020782 |
| `azure_code.csv` | 1.5 | hrrn | default | tiered | 31420.2 | 24709.7 | 6703.9 | 6.6 | 116.6 | 0.787987 | 0.211799 |
| `azure_code.csv` | 1.5 | hrrn | default | tiered_noisy_0.3 | 31852.4 | 24201.9 | 7643.9 | 6.6 | 127.1 | 0.760475 | 0.239316 |
| `azure_code.csv` | 1.5 | hrrn | default | tiered_noisy_1.0 | 34897.1 | 23658.3 | 11232.2 | 6.6 | 166.4 | 0.680096 | 0.319713 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3 | 21865.3 | 21690.8 | 167.9 | 6.6 | 24.0 | 0.991896 | 0.007799 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3_perm | 21865.3 | 21690.8 | 167.9 | 6.6 | 24.0 | 0.991896 | 0.007799 |
| `azure_code.csv` | 1.5 | shortest | b1024 | flat | 35748.3 | 35624.8 | 116.9 | 6.6 | 8.0 | 0.996449 | 0.003361 |
| `azure_code.csv` | 1.5 | shortest | b1024 | tiered | 24368.5 | 23500.6 | 861.3 | 6.6 | 46.0 | 0.964262 | 0.035461 |
| `azure_code.csv` | 1.5 | shortest | b1024 | tiered_noisy_0.3 | 24025.2 | 22799.7 | 1218.9 | 6.6 | 51.0 | 0.949918 | 0.049802 |
| `azure_code.csv` | 1.5 | shortest | b1024 | tiered_noisy_1.0 | 29998.4 | 27134.1 | 2857.7 | 6.6 | 68.2 | 0.899862 | 0.099917 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3 | 22325.4 | 20987.0 | 1331.8 | 6.6 | 77.0 | 0.943187 | 0.056514 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3_perm | 22325.4 | 20987.0 | 1331.8 | 6.6 | 77.0 | 0.943187 | 0.056514 |
| `azure_code.csv` | 1.5 | shortest | default | flat | 36984.3 | 35841.5 | 1136.2 | 6.6 | 29.1 | 0.969609 | 0.030209 |
| `azure_code.csv` | 1.5 | shortest | default | tiered | 26149.5 | 19659.9 | 6483.0 | 6.6 | 116.6 | 0.756608 | 0.243137 |
| `azure_code.csv` | 1.5 | shortest | default | tiered_noisy_0.3 | 27209.3 | 19789.9 | 7412.8 | 6.6 | 127.1 | 0.732664 | 0.267092 |
| `azure_code.csv` | 1.5 | shortest | default | tiered_noisy_1.0 | 31493.2 | 19744.7 | 11741.9 | 6.6 | 166.4 | 0.635618 | 0.364172 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3 | 1234.4 | 1197.0 | 32.8 | 4.6 | 13.5 | 0.969736 | 0.026458 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 1234.4 | 1197.0 | 32.8 | 4.6 | 13.5 | 0.969736 | 0.026458 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | flat | 1247.2 | 1230.2 | 12.4 | 4.6 | 6.1 | 0.98621 | 0.010014 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | tiered | 1233.1 | 1172.6 | 55.9 | 4.6 | 23.3 | 0.950988 | 0.045203 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | tiered_noisy_0.3 | 1241.1 | 1170.5 | 66.0 | 4.6 | 26.3 | 0.94328 | 0.05293 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | tiered_noisy_1.0 | 1244.2 | 1130.5 | 109.1 | 4.6 | 42.6 | 0.90869 | 0.087526 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3 | 1237.2 | 1144.4 | 88.2 | 4.6 | 35.8 | 0.92543 | 0.070772 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3_perm | 1237.2 | 1144.4 | 88.2 | 4.6 | 35.8 | 0.92543 | 0.070772 |
| `azure_conv.csv` | 0.65 | hrrn | default | flat | 1242.6 | 1191.6 | 46.4 | 4.6 | 18.5 | 0.959289 | 0.036925 |
| `azure_conv.csv` | 0.65 | hrrn | default | tiered | 1232.5 | 1099.4 | 128.5 | 4.6 | 52.1 | 0.892203 | 0.103987 |
| `azure_conv.csv` | 0.65 | hrrn | default | tiered_noisy_0.3 | 1241.8 | 1082.6 | 154.6 | 4.6 | 60.4 | 0.872199 | 0.124016 |
| `azure_conv.csv` | 0.65 | hrrn | default | tiered_noisy_1.0 | 1241.0 | 1010.6 | 225.8 | 4.6 | 89.7 | 0.814892 | 0.181321 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3 | 1217.2 | 1181.7 | 30.9 | 4.6 | 13.5 | 0.970725 | 0.025425 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3_perm | 1217.2 | 1181.7 | 30.9 | 4.6 | 13.5 | 0.970725 | 0.025425 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | flat | 1230.8 | 1214.3 | 11.9 | 4.6 | 6.1 | 0.986366 | 0.009817 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | tiered | 1211.3 | 1152.7 | 54.0 | 4.6 | 23.3 | 0.951615 | 0.044517 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | tiered_noisy_0.3 | 1215.7 | 1150.2 | 60.9 | 4.6 | 26.3 | 0.946019 | 0.050126 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | tiered_noisy_1.0 | 1230.7 | 1123.5 | 102.6 | 4.6 | 42.6 | 0.912782 | 0.083399 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3 | 1216.0 | 1128.4 | 83.0 | 4.6 | 35.8 | 0.928041 | 0.068102 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3_perm | 1216.0 | 1128.4 | 83.0 | 4.6 | 35.8 | 0.928041 | 0.068102 |
| `azure_conv.csv` | 0.65 | shortest | default | flat | 1224.6 | 1178.2 | 41.8 | 4.6 | 18.5 | 0.962234 | 0.033939 |
| `azure_conv.csv` | 0.65 | shortest | default | tiered | 1211.6 | 1084.4 | 122.6 | 4.6 | 52.1 | 0.894938 | 0.101196 |
| `azure_conv.csv` | 0.65 | shortest | default | tiered_noisy_0.3 | 1220.6 | 1068.7 | 147.3 | 4.6 | 60.4 | 0.875434 | 0.120726 |
| `azure_conv.csv` | 0.65 | shortest | default | tiered_noisy_1.0 | 1226.3 | 1005.7 | 216.0 | 4.6 | 89.7 | 0.819851 | 0.176326 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3 | 2014.0 | 1965.1 | 43.3 | 5.6 | 13.5 | 0.975164 | 0.021804 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 2014.0 | 1965.1 | 43.3 | 5.6 | 13.5 | 0.975164 | 0.021804 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | flat | 2164.7 | 2142.0 | 17.1 | 5.6 | 6.1 | 0.988952 | 0.008204 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | tiered | 2003.7 | 1914.1 | 84.0 | 5.6 | 23.3 | 0.955279 | 0.041669 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | tiered_noisy_0.3 | 2022.6 | 1920.9 | 96.1 | 5.6 | 26.3 | 0.949552 | 0.047424 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | tiered_noisy_1.0 | 2125.1 | 1950.3 | 169.2 | 5.6 | 42.6 | 0.916909 | 0.080195 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3 | 2006.3 | 1873.3 | 127.4 | 5.6 | 35.8 | 0.934272 | 0.062669 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3_perm | 2006.3 | 1873.3 | 127.4 | 5.6 | 35.8 | 0.934272 | 0.062669 |
| `azure_conv.csv` | 0.85 | hrrn | default | flat | 2065.5 | 1994.2 | 65.7 | 5.6 | 18.5 | 0.965676 | 0.031344 |
| `azure_conv.csv` | 0.85 | hrrn | default | tiered | 2001.4 | 1799.3 | 196.5 | 5.6 | 52.1 | 0.899784 | 0.097172 |
| `azure_conv.csv` | 0.85 | hrrn | default | tiered_noisy_0.3 | 2045.8 | 1804.9 | 235.3 | 5.6 | 60.4 | 0.882251 | 0.114756 |
| `azure_conv.csv` | 0.85 | hrrn | default | tiered_noisy_1.0 | 2067.2 | 1691.5 | 370.1 | 5.6 | 89.7 | 0.820072 | 0.176966 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3 | 1886.4 | 1842.1 | 38.7 | 5.6 | 13.5 | 0.975745 | 0.021063 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3_perm | 1886.4 | 1842.1 | 38.7 | 5.6 | 13.5 | 0.975745 | 0.021063 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | flat | 1991.3 | 1970.2 | 15.5 | 5.6 | 6.1 | 0.9891 | 0.007861 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | tiered | 1846.1 | 1768.0 | 72.5 | 5.6 | 23.3 | 0.957347 | 0.039414 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | tiered_noisy_0.3 | 1883.8 | 1792.6 | 85.6 | 5.6 | 26.3 | 0.951143 | 0.045655 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | tiered_noisy_1.0 | 1930.9 | 1784.6 | 140.7 | 5.6 | 42.6 | 0.923281 | 0.073596 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3 | 1889.4 | 1775.9 | 107.9 | 5.6 | 35.8 | 0.939124 | 0.057681 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3_perm | 1889.4 | 1775.9 | 107.9 | 5.6 | 35.8 | 0.939124 | 0.057681 |
| `azure_conv.csv` | 0.85 | shortest | default | flat | 1916.2 | 1857.8 | 52.8 | 5.6 | 18.5 | 0.969072 | 0.027778 |
| `azure_conv.csv` | 0.85 | shortest | default | tiered | 1840.8 | 1676.6 | 158.6 | 5.6 | 52.1 | 0.90945 | 0.087311 |
| `azure_conv.csv` | 0.85 | shortest | default | tiered_noisy_0.3 | 1903.4 | 1701.9 | 195.9 | 5.6 | 60.4 | 0.892222 | 0.10461 |
| `azure_conv.csv` | 0.85 | shortest | default | tiered_noisy_1.0 | 1915.3 | 1616.7 | 293.0 | 5.6 | 89.7 | 0.842621 | 0.154247 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3 | 5063.8 | 4986.8 | 71.4 | 5.6 | 13.5 | 0.982341 | 0.016164 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 5063.8 | 4986.8 | 71.4 | 5.6 | 13.5 | 0.982341 | 0.016164 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | flat | 5843.8 | 5808.0 | 30.2 | 5.6 | 6.1 | 0.992354 | 0.006305 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | tiered | 4996.1 | 4843.3 | 147.2 | 5.6 | 23.3 | 0.967113 | 0.031373 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | tiered_noisy_0.3 | 5136.1 | 4958.1 | 172.4 | 5.6 | 26.3 | 0.961299 | 0.037222 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | tiered_noisy_1.0 | 5580.6 | 5235.0 | 340.0 | 5.6 | 42.6 | 0.932984 | 0.065624 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3 | 5082.8 | 4823.2 | 254.0 | 5.6 | 35.8 | 0.946604 | 0.051906 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3_perm | 5082.8 | 4823.2 | 254.0 | 5.6 | 35.8 | 0.946604 | 0.051906 |
| `azure_conv.csv` | 1.0 | hrrn | default | flat | 5330.4 | 5201.9 | 122.9 | 5.6 | 18.5 | 0.973706 | 0.024852 |
| `azure_conv.csv` | 1.0 | hrrn | default | tiered | 5052.8 | 4644.7 | 402.5 | 5.6 | 52.1 | 0.915406 | 0.083096 |
| `azure_conv.csv` | 1.0 | hrrn | default | tiered_noisy_0.3 | 5155.0 | 4679.1 | 470.3 | 5.6 | 60.4 | 0.899175 | 0.099357 |
| `azure_conv.csv` | 1.0 | hrrn | default | tiered_noisy_1.0 | 5329.7 | 4553.5 | 770.6 | 5.6 | 89.7 | 0.848345 | 0.150214 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3 | 4271.0 | 4212.2 | 53.2 | 5.6 | 13.5 | 0.983933 | 0.014378 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3_perm | 4271.0 | 4212.2 | 53.2 | 5.6 | 13.5 | 0.983933 | 0.014378 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | flat | 4877.4 | 4849.0 | 22.8 | 5.6 | 6.1 | 0.992625 | 0.005841 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | tiered | 3996.2 | 3890.7 | 99.9 | 5.6 | 23.3 | 0.970248 | 0.027988 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | tiered_noisy_0.3 | 4277.9 | 4153.7 | 118.6 | 5.6 | 26.3 | 0.965531 | 0.032751 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | tiered_noisy_1.0 | 4536.2 | 4345.1 | 185.5 | 5.6 | 42.6 | 0.950701 | 0.047671 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3 | 4274.3 | 4123.9 | 144.8 | 5.6 | 35.8 | 0.959841 | 0.038461 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3_perm | 4274.3 | 4123.9 | 144.8 | 5.6 | 35.8 | 0.959841 | 0.038461 |
| `azure_conv.csv` | 1.0 | shortest | default | flat | 4476.4 | 4393.5 | 77.3 | 5.6 | 18.5 | 0.978789 | 0.019567 |
| `azure_conv.csv` | 1.0 | shortest | default | tiered | 4017.9 | 3792.7 | 219.6 | 5.6 | 52.1 | 0.937131 | 0.061119 |
| `azure_conv.csv` | 1.0 | shortest | default | tiered_noisy_0.3 | 4275.1 | 4012.7 | 256.8 | 5.6 | 60.4 | 0.927766 | 0.070537 |
| `azure_conv.csv` | 1.0 | shortest | default | tiered_noisy_1.0 | 4463.4 | 4064.4 | 393.4 | 5.6 | 89.7 | 0.89695 | 0.101389 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3 | 29132.4 | 28899.8 | 226.2 | 6.4 | 13.5 | 0.991998 | 0.007776 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 29132.4 | 28899.8 | 226.2 | 6.4 | 13.5 | 0.991998 | 0.007776 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | flat | 35705.4 | 35592.8 | 106.2 | 6.4 | 6.1 | 0.99685 | 0.002966 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | tiered | 28870.0 | 28331.2 | 532.4 | 6.4 | 23.3 | 0.98141 | 0.018362 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | tiered_noisy_0.3 | 29973.4 | 29344.5 | 622.5 | 6.4 | 26.3 | 0.978863 | 0.020916 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | tiered_noisy_1.0 | 33450.5 | 31978.1 | 1466.0 | 6.4 | 42.6 | 0.95606 | 0.043743 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3 | 29287.1 | 28331.6 | 949.1 | 6.4 | 35.8 | 0.967418 | 0.032357 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3_perm | 29287.1 | 28331.6 | 949.1 | 6.4 | 35.8 | 0.967418 | 0.032357 |
| `azure_conv.csv` | 1.5 | hrrn | default | flat | 31482.2 | 31020.4 | 455.4 | 6.4 | 18.5 | 0.985308 | 0.014481 |
| `azure_conv.csv` | 1.5 | hrrn | default | tiered | 29308.6 | 27671.3 | 1630.9 | 6.4 | 52.1 | 0.94421 | 0.055565 |
| `azure_conv.csv` | 1.5 | hrrn | default | tiered_noisy_0.3 | 30065.3 | 28108.4 | 1950.5 | 6.4 | 60.4 | 0.934541 | 0.065239 |
| `azure_conv.csv` | 1.5 | hrrn | default | tiered_noisy_1.0 | 31301.1 | 28033.8 | 3260.9 | 6.4 | 89.7 | 0.895948 | 0.10384 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3 | 22814.1 | 22701.0 | 106.7 | 6.4 | 13.5 | 0.995046 | 0.004666 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3_perm | 22814.1 | 22701.0 | 106.7 | 6.4 | 13.5 | 0.995046 | 0.004666 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | flat | 27876.9 | 27801.0 | 69.5 | 6.4 | 6.1 | 0.997322 | 0.002442 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | tiered | 22388.7 | 22229.0 | 153.3 | 6.4 | 23.3 | 0.992802 | 0.006904 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | tiered_noisy_0.3 | 23108.7 | 22874.2 | 228.1 | 6.4 | 26.3 | 0.989823 | 0.009891 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | tiered_noisy_1.0 | 26853.2 | 26490.2 | 356.6 | 6.4 | 42.6 | 0.986736 | 0.013019 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3 | 22837.0 | 22601.1 | 229.5 | 6.4 | 35.8 | 0.989558 | 0.010154 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3_perm | 22837.0 | 22601.1 | 229.5 | 6.4 | 35.8 | 0.989558 | 0.010154 |
| `azure_conv.csv` | 1.5 | shortest | default | flat | 24683.9 | 24548.5 | 129.0 | 6.4 | 18.5 | 0.994584 | 0.005152 |
| `azure_conv.csv` | 1.5 | shortest | default | tiered | 22403.8 | 22092.2 | 305.2 | 6.4 | 52.1 | 0.986013 | 0.013693 |
| `azure_conv.csv` | 1.5 | shortest | default | tiered_noisy_0.3 | 23005.2 | 22587.9 | 410.9 | 6.4 | 60.4 | 0.981661 | 0.018051 |
| `azure_conv.csv` | 1.5 | shortest | default | tiered_noisy_1.0 | 24046.9 | 23273.9 | 766.6 | 6.4 | 89.7 | 0.968337 | 0.031389 |

## 七、局限

- `coarse3` 的 caps 来自实验 trace 自身的输出三分位，是**构造**而不是可部署设计；本实验不把 `coarse3` 写成生产建议。
- `coarse3_perm` 只破坏“真值 → 标签”的对应：取值集合相同、计数向量是 `coarse3` 计数向量的一个置换（修订后的校验 5），但**边际分布不是逐位相同**——预注册原文要求的多重集逐位相同在构造上不可满足，见 PREREG §E16 的运行前修订与 AUDIT §W。
- `coarse3_perm` 按构造仍保留一部分正确标签（期望 20%，实测值见校验小节）；它衡量的是“标签错配”的代价，不是“标签噪声”的代价（后者由 E14 的 noisy 模式衡量）。
- `coarse3_perm` 的置换按 (trace, seed) 抽取、与 ρ 无关，因此同一条 trace 的 4 个 ρ 共享同一个错配映射；跨 ρ 的比较不是独立样本。
- `b1024` 臂只改 `token_bucket`（窗口固定 32），因为 E18 测得窗口方向的份额极差只有 0.014375；结论不能外推到“任何降低碎片化的手段”。
- 所有份额都是相对 `fifo` 的响应时间比，oracle 差距很小的格（见 `oracle_gap` 列）上 share 的分母很小、噪声放大；逐种子中位数与 `seeds_better_than_flat` 一并给出。
- 本实验是离线虚拟时间模拟：没有真实端点、没有网络抖动、没有限流；真实 API 上的档位可见性仍只能由 E7 类实验支撑。
- `oracle_shortest` 的预测器就是策略本身，不存在“臂”，因此校验 3 对它只按 6 个模式执行。
