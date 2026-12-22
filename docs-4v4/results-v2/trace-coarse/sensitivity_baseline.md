# E16 份额基线口径的敏感性重算（不新增仿真）

计划与背景：`docs-4v4/results-v2/AUDIT_v2.md` §X5（写于本次重算之前）。
数据：`docs-4v4/results-v2/trace-coarse/runs.csv`（2080 行，已归档）。

## 一、校验

| 校验 | 结果 |
| --- | --- |
| 1 口径 A 逐格复现已归档 `summary.json` 的 share | rows=160 cells=160 max_abs_diff=4.917e-05 passed=True |
| 2 口径 B 的 default 臂 `tiered` 逐格复现 E15 第三节的 `share_tiered` | cells=16 max_abs_diff=4.707e-05 passed=True |

## 二、判定对比（A = as-run 每臂基线；B = 共同基线）

| 假设 | A 命中 | B 命中 | 门槛 | A 结论 | B 结论 |
| --- | --- | --- | --- | --- | --- |
| H16.1 | 10/16 | 10/16 | 12/16 | 未通过 | 未通过 |
| H16.2 | 0/16 | 0/16 | 12/16 | 未通过 | 未通过 |
| H16.3 | 11/16 | 14/16 | 8/16 | 通过 | 通过 |
| H16.4 | 0/16 | 0/16 | 8/16 | 未通过 | 未通过 |
| H16.5 | 16/16 | 16/16 | 12/16 | 通过 | 通过 |

只报告的 shortest 单策略计数（不改变门槛）：

| 假设 | A shortest | B shortest |
| --- | --- | --- |
| H16.1 | 5/8 | 5/8 |
| H16.2 | 0/8 | 0/8 |
| H16.3 | 4/8 | 7/8 |
| H16.4 | 0/8 | 0/8 |
| H16.5 | 8/8 | 8/8 |

## 三、H16.3（跨臂比较，唯一基线敏感的判据）明细

`delta = share(tiered) − share(coarse3)`；命中条件 `delta_b1024 > delta_default`。

| trace | ρ | policy | delta_default(A) | delta_b1024(A) | delta_default(B) | delta_b1024(B) | A hit | B hit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | -0.0607 | 0.0255 | -0.0607 | 0.0268 | True | True |
| `azure_code.csv` | 0.65 | shortest | -0.0399 | 0.0877 | -0.0399 | 0.0827 | True | True |
| `azure_code.csv` | 0.85 | hrrn | -0.0252 | 0.0628 | -0.0252 | 0.0638 | True | True |
| `azure_code.csv` | 0.85 | shortest | -0.0250 | 0.1329 | -0.0250 | 0.1219 | True | True |
| `azure_code.csv` | 1.0 | hrrn | 0.0017 | 0.0668 | 0.0017 | 0.0678 | True | True |
| `azure_code.csv` | 1.0 | shortest | 0.0722 | 0.1605 | 0.0722 | 0.1352 | True | True |
| `azure_code.csv` | 1.5 | hrrn | -0.0617 | 0.0205 | -0.0617 | 0.0206 | True | True |
| `azure_code.csv` | 1.5 | shortest | -0.1384 | -0.0359 | -0.1384 | -0.0333 | True | True |
| `azure_conv.csv` | 0.65 | hrrn | 0.1054 | 0.0419 | 0.1054 | 0.0504 | False | False |
| `azure_conv.csv` | 0.65 | shortest | 0.1452 | 0.1311 | 0.1452 | 0.1904 | False | True |
| `azure_conv.csv` | 0.85 | hrrn | 0.0164 | 0.0315 | 0.0164 | 0.0438 | True | True |
| `azure_conv.csv` | 0.85 | shortest | 0.3165 | 0.1477 | 0.3165 | 0.2523 | False | False |
| `azure_conv.csv` | 1.0 | hrrn | 0.0242 | 0.0324 | 0.0242 | 0.0430 | True | True |
| `azure_conv.csv` | 1.0 | shortest | 0.2964 | 0.2370 | 0.2964 | 0.3558 | False | True |
| `azure_conv.csv` | 1.5 | hrrn | 0.0154 | 0.0266 | 0.0154 | 0.0379 | True | True |
| `azure_conv.csv` | 1.5 | shortest | 0.1503 | 0.0960 | 0.1503 | 0.1518 | False | True |

## 四、b1024 臂份额明细（报告 5.17 结果三引用的量）

| trace | ρ | policy | mode | share_A | share_B |
| --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | coarse3 | 0.4385 | 0.4091 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_perm | 0.4385 | 0.4091 |
| `azure_code.csv` | 0.65 | hrrn | tiered | 0.4640 | 0.4359 |
| `azure_code.csv` | 0.65 | hrrn | tiered_noisy_0.3 | 0.4734 | 0.4458 |
| `azure_code.csv` | 0.65 | hrrn | tiered_noisy_1.0 | 0.1731 | 0.1297 |
| `azure_code.csv` | 0.65 | shortest | coarse3 | 0.6504 | 0.6701 |
| `azure_code.csv` | 0.65 | shortest | coarse3_perm | 0.6504 | 0.6701 |
| `azure_code.csv` | 0.65 | shortest | tiered | 0.7380 | 0.7528 |
| `azure_code.csv` | 0.65 | shortest | tiered_noisy_0.3 | 0.7259 | 0.7414 |
| `azure_code.csv` | 0.65 | shortest | tiered_noisy_1.0 | 0.3569 | 0.3932 |
| `azure_code.csv` | 0.85 | hrrn | coarse3 | 0.3724 | 0.3628 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_perm | 0.3724 | 0.3628 |
| `azure_code.csv` | 0.85 | hrrn | tiered | 0.4352 | 0.4265 |
| `azure_code.csv` | 0.85 | hrrn | tiered_noisy_0.3 | 0.3828 | 0.3734 |
| `azure_code.csv` | 0.85 | hrrn | tiered_noisy_1.0 | 0.2006 | 0.1884 |
| `azure_code.csv` | 0.85 | shortest | coarse3 | 0.6121 | 0.6442 |
| `azure_code.csv` | 0.85 | shortest | coarse3_perm | 0.6121 | 0.6442 |
| `azure_code.csv` | 0.85 | shortest | tiered | 0.7451 | 0.7661 |
| `azure_code.csv` | 0.85 | shortest | tiered_noisy_0.3 | 0.6960 | 0.7211 |
| `azure_code.csv` | 0.85 | shortest | tiered_noisy_1.0 | 0.3736 | 0.4253 |
| `azure_code.csv` | 1.0 | hrrn | coarse3 | 0.3350 | 0.3251 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_perm | 0.3350 | 0.3251 |
| `azure_code.csv` | 1.0 | hrrn | tiered | 0.4018 | 0.3929 |
| `azure_code.csv` | 1.0 | hrrn | tiered_noisy_0.3 | 0.3608 | 0.3513 |
| `azure_code.csv` | 1.0 | hrrn | tiered_noisy_1.0 | 0.1851 | 0.1730 |
| `azure_code.csv` | 1.0 | shortest | coarse3 | 0.5484 | 0.6195 |
| `azure_code.csv` | 1.0 | shortest | coarse3_perm | 0.5484 | 0.6195 |
| `azure_code.csv` | 1.0 | shortest | tiered | 0.7089 | 0.7547 |
| `azure_code.csv` | 1.0 | shortest | tiered_noisy_0.3 | 0.6293 | 0.6876 |
| `azure_code.csv` | 1.0 | shortest | tiered_noisy_1.0 | 0.2901 | 0.4018 |
| `azure_code.csv` | 1.5 | hrrn | coarse3 | 0.3776 | 0.3742 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_perm | 0.3776 | 0.3742 |
| `azure_code.csv` | 1.5 | hrrn | tiered | 0.3981 | 0.3948 |
| `azure_code.csv` | 1.5 | hrrn | tiered_noisy_0.3 | 0.3945 | 0.3911 |
| `azure_code.csv` | 1.5 | hrrn | tiered_noisy_1.0 | 0.2081 | 0.2037 |
| `azure_code.csv` | 1.5 | shortest | coarse3 | 0.5586 | 0.5903 |
| `azure_code.csv` | 1.5 | shortest | coarse3_perm | 0.5586 | 0.5903 |
| `azure_code.csv` | 1.5 | shortest | tiered | 0.5227 | 0.5570 |
| `azure_code.csv` | 1.5 | shortest | tiered_noisy_0.3 | 0.5311 | 0.5647 |
| `azure_code.csv` | 1.5 | shortest | tiered_noisy_1.0 | 0.2426 | 0.2970 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3 | 0.3499 | 0.2174 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_perm | 0.3499 | 0.2174 |
| `azure_conv.csv` | 0.65 | hrrn | tiered | 0.3918 | 0.2678 |
| `azure_conv.csv` | 0.65 | hrrn | tiered_noisy_0.3 | 0.2372 | 0.0817 |
| `azure_conv.csv` | 0.65 | hrrn | tiered_noisy_1.0 | 0.0782 | -0.1098 |
| `azure_conv.csv` | 0.65 | shortest | coarse3 | 0.6223 | 0.4513 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_perm | 0.6223 | 0.4513 |
| `azure_conv.csv` | 0.65 | shortest | tiered | 0.7534 | 0.6417 |
| `azure_conv.csv` | 0.65 | shortest | tiered_noisy_0.3 | 0.5818 | 0.3925 |
| `azure_conv.csv` | 0.65 | shortest | tiered_noisy_1.0 | 0.1103 | -0.2924 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3 | 0.4096 | 0.1783 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_perm | 0.4096 | 0.1783 |
| `azure_conv.csv` | 0.85 | hrrn | tiered | 0.4410 | 0.2221 |
| `azure_conv.csv` | 0.85 | hrrn | tiered_noisy_0.3 | 0.3767 | 0.1325 |
| `azure_conv.csv` | 0.85 | hrrn | tiered_noisy_1.0 | 0.1073 | -0.2424 |
| `azure_conv.csv` | 0.85 | shortest | coarse3 | 0.5644 | 0.2563 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_perm | 0.5644 | 0.2563 |
| `azure_conv.csv` | 0.85 | shortest | tiered | 0.7122 | 0.5086 |
| `azure_conv.csv` | 0.85 | shortest | tiered_noisy_0.3 | 0.5442 | 0.2218 |
| `azure_conv.csv` | 0.85 | shortest | tiered_noisy_1.0 | 0.3391 | -0.1284 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3 | 0.3759 | 0.1716 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_perm | 0.3759 | 0.1716 |
| `azure_conv.csv` | 1.0 | hrrn | tiered | 0.4083 | 0.2146 |
| `azure_conv.csv` | 1.0 | hrrn | tiered_noisy_0.3 | 0.3399 | 0.1237 |
| `azure_conv.csv` | 1.0 | hrrn | tiered_noisy_1.0 | 0.1338 | -0.1499 |
| `azure_conv.csv` | 1.0 | shortest | coarse3 | 0.5150 | 0.2719 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_perm | 0.5150 | 0.2719 |
| `azure_conv.csv` | 1.0 | shortest | tiered | 0.7520 | 0.6277 |
| `azure_conv.csv` | 1.0 | shortest | tiered_noisy_0.3 | 0.5666 | 0.3493 |
| `azure_conv.csv` | 1.0 | shortest | tiered_noisy_1.0 | 0.3270 | -0.0105 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3 | 0.4503 | 0.2152 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_perm | 0.4503 | 0.2152 |
| `azure_conv.csv` | 1.5 | hrrn | tiered | 0.4769 | 0.2531 |
| `azure_conv.csv` | 1.5 | hrrn | tiered_noisy_0.3 | 0.4010 | 0.1449 |
| `azure_conv.csv` | 1.5 | hrrn | tiered_noisy_1.0 | 0.1719 | -0.1823 |
| `azure_conv.csv` | 1.5 | shortest | coarse3 | 0.5900 | 0.3515 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_perm | 0.5900 | 0.3515 |
| `azure_conv.csv` | 1.5 | shortest | tiered | 0.6860 | 0.5033 |
| `azure_conv.csv` | 1.5 | shortest | tiered_noisy_0.3 | 0.5941 | 0.3580 |
| `azure_conv.csv` | 1.5 | shortest | tiered_noisy_1.0 | 0.1438 | -0.3541 |

## 五、局限

- 本节只做口径重算，不新增任何仿真；所有原始行来自已归档的 runs.csv。
- 口径 B 与 E14/E15/E18 一致；口径 A 是 E16 的原始实现。两者都如实保留。
- H16.1 / H16.2 / H16.4 / H16.5 的判据只用 default 臂，其 flat 基线在两种口径下相同，因此命中数不变；H16.3 是跨臂比较，命中数可能变化。
- 门槛 12/16、8/16 与 12/16 未因结果修改；若某假设在口径 B 下翻转，按翻转如实报告。
- 报告 5.17 中引用的 b1024 绝对份额依赖基线，需按第四节改写。
