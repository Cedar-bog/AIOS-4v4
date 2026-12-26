# E17 份额基线口径的敏感性重算（不新增仿真）

计划与背景：`docs-4v4/results-v2/AUDIT_v2.md` §X4（写于本次重算之前）。
数据：`docs-4v4/results-v2/sigma-sweep/runs.csv`（4480 行，已归档）。

## 一、校验

| 校验 | 结果 |
| --- | --- |
| 1 口径 A 逐格复现已归档 `summary.json` 的 share | cells=192 max_abs_diff=4.980e-07 passed=True |
| 2 口径 B 在 σ=0.15 逐格复现 E15 的 `share_tiered` / `share_info` | cells=32 max_abs_diff=4.984e-05 passed=True |

## 二、判定对比（A = as-run 每臂基线；B = 共同基线）

| 假设 | 性质 | A 命中 | B 命中 | 门槛 | A 结论 | B 结论 |
| --- | --- | --- | --- | --- | --- | --- |
| H17.1 | 验证性 | 3/16 | 0/16 | 12/16 | 未通过 | 未通过 |
| H17.2 | 验证性 | 16/16 | 15/16 | 12/16 | 通过 | 通过 |
| H17.3 | 探索性 | 15/16 | 15/16 | 12/16 | 通过 | 通过 |
| H17.4 | 探索性 | 7/16 | 5/16 | 12/16 | 未通过 | 未通过 |
| H17.5 | 探索性 | 0/16 | 0/16 | 8/16 | 未通过 | 未通过 |

只报告的 shortest 单策略计数（不改变门槛）：

| 假设 | A shortest | B shortest |
| --- | --- | --- |
| H17.1 | 3/8 | 0/8 |
| H17.2 | 8/8 | 8/8 |
| H17.3 | 8/8 | 8/8 |
| H17.4 | 6/8 | 4/8 |
| H17.5 | 0/8 | 0/8 |

## 三、口径 B 的份额明细（share = (flat_default − tiered)/(flat_default − oracle)）

| trace | ρ | policy | arm | σ | share_A | share_B |
| --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.0 | 0.6513 | 0.6346 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.05 | 0.6573 | 0.6377 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.15 | 0.6296 | 0.6002 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.3 | 0.6329 | 0.6049 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.0 | 0.4626 | 0.4678 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.05 | 0.4800 | 0.4769 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.15 | 0.4640 | 0.4359 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.3 | 0.4907 | 0.4581 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.0 | 0.3250 | 0.3250 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.05 | 0.3253 | 0.3253 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.15 | 0.3046 | 0.3046 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.3 | 0.3536 | 0.3536 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.05 | 0.9745 | 0.9834 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.15 | 0.8663 | 0.8989 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.3 | 0.8086 | 0.8488 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.0 | 0.8643 | 0.8781 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.05 | 0.8209 | 0.8483 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.15 | 0.7380 | 0.7528 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.3 | 0.6851 | 0.6789 |
| `azure_code.csv` | 0.65 | shortest | default | 0.0 | 0.6103 | 0.6103 |
| `azure_code.csv` | 0.65 | shortest | default | 0.05 | 0.6679 | 0.6679 |
| `azure_code.csv` | 0.65 | shortest | default | 0.15 | 0.5805 | 0.5805 |
| `azure_code.csv` | 0.65 | shortest | default | 0.3 | 0.6211 | 0.6211 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.0 | 0.6691 | 0.6404 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.05 | 0.6775 | 0.6512 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.15 | 0.6720 | 0.6516 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.3 | 0.6417 | 0.6173 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.0 | 0.4415 | 0.4266 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.05 | 0.4252 | 0.4142 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.15 | 0.4352 | 0.4265 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.3 | 0.4310 | 0.4190 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.0 | 0.2696 | 0.2696 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.05 | 0.2758 | 0.2758 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.15 | 0.2957 | 0.2957 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.3 | 0.2919 | 0.2919 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.05 | 0.9942 | 0.9956 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.15 | 0.9597 | 0.9693 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.3 | 0.9172 | 0.9329 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.0 | 0.7278 | 0.7702 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.05 | 0.7451 | 0.7643 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.15 | 0.7451 | 0.7661 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.3 | 0.6916 | 0.7054 |
| `azure_code.csv` | 0.85 | shortest | default | 0.0 | 0.6144 | 0.6144 |
| `azure_code.csv` | 0.85 | shortest | default | 0.05 | 0.5922 | 0.5922 |
| `azure_code.csv` | 0.85 | shortest | default | 0.15 | 0.5708 | 0.5708 |
| `azure_code.csv` | 0.85 | shortest | default | 0.3 | 0.5124 | 0.5124 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.0 | 0.7494 | 0.7310 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.05 | 0.7163 | 0.6943 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.15 | 0.7021 | 0.6786 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.3 | 0.6906 | 0.6676 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.0 | 0.4069 | 0.4034 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.05 | 0.3908 | 0.3811 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.15 | 0.4018 | 0.3929 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.3 | 0.3899 | 0.3821 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.0 | 0.3014 | 0.3014 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.05 | 0.2835 | 0.2835 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.15 | 0.2945 | 0.2945 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.3 | 0.2822 | 0.2822 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.05 | 0.9832 | 0.9887 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.15 | 0.9861 | 0.9910 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.3 | 0.8958 | 0.9311 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.0 | 0.7252 | 0.7848 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.05 | 0.6550 | 0.7327 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.15 | 0.7089 | 0.7547 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.3 | 0.6531 | 0.7180 |
| `azure_code.csv` | 1.0 | shortest | default | 0.0 | 0.6230 | 0.6230 |
| `azure_code.csv` | 1.0 | shortest | default | 0.05 | 0.5931 | 0.5931 |
| `azure_code.csv` | 1.0 | shortest | default | 0.15 | 0.5830 | 0.5830 |
| `azure_code.csv` | 1.0 | shortest | default | 0.3 | 0.5488 | 0.5488 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.0 | 0.7771 | 0.7599 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.05 | 0.7780 | 0.7600 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.15 | 0.7774 | 0.7602 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.3 | 0.7656 | 0.7477 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.0 | 0.3978 | 0.3975 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.05 | 0.4014 | 0.3960 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.15 | 0.3981 | 0.3948 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.3 | 0.3856 | 0.3820 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.0 | 0.2875 | 0.2875 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.05 | 0.2845 | 0.2845 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.15 | 0.2898 | 0.2898 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.3 | 0.2784 | 0.2784 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.05 | 0.9977 | 0.9983 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.15 | 0.9905 | 0.9932 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.3 | 0.9595 | 0.9706 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.0 | 0.5327 | 0.5643 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.05 | 0.5284 | 0.5570 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.15 | 0.5227 | 0.5570 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.3 | 0.4425 | 0.5190 |
| `azure_code.csv` | 1.5 | shortest | default | 0.0 | 0.4376 | 0.4376 |
| `azure_code.csv` | 1.5 | shortest | default | 0.05 | 0.4358 | 0.4358 |
| `azure_code.csv` | 1.5 | shortest | default | 0.15 | 0.4381 | 0.4381 |
| `azure_code.csv` | 1.5 | shortest | default | 0.3 | 0.3882 | 0.3882 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.0 | 0.6425 | 0.2714 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.05 | 0.6751 | 0.3659 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.15 | 0.6307 | 0.2795 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.3 | 0.5959 | 0.2677 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.0 | 0.3911 | 0.2523 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.05 | 0.4131 | 0.3099 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.15 | 0.3918 | 0.2678 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.3 | 0.3406 | 0.2389 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.0 | 0.2048 | 0.2048 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.05 | 0.2165 | 0.2165 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.15 | 0.2133 | 0.2133 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.3 | 0.1736 | 0.1736 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.05 | 1.0081 | 1.0509 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.15 | 0.9492 | 0.7237 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.3 | 0.9133 | 0.6118 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.0 | 0.8649 | 0.7864 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.05 | 0.8307 | 0.7319 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.15 | 0.7534 | 0.6417 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.3 | 0.6934 | 0.5512 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.0 | 0.7108 | 0.7108 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.05 | 0.6413 | 0.6413 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.15 | 0.5972 | 0.5972 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.3 | 0.4695 | 0.4695 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.0 | 0.6731 | 0.3430 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.05 | 0.6668 | 0.3193 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.15 | 0.6373 | 0.2767 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.3 | 0.5794 | 0.2297 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.0 | 0.4647 | 0.2744 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.05 | 0.4437 | 0.2298 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.15 | 0.4410 | 0.2221 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.3 | 0.3920 | 0.1978 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.0 | 0.2335 | 0.2335 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.05 | 0.1790 | 0.1790 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.15 | 0.2021 | 0.2021 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.3 | 0.1685 | 0.1685 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.05 | 0.9840 | 0.8923 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.15 | 0.9750 | 0.8303 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.3 | 0.9210 | 0.5998 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.0 | 0.8541 | 0.7676 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.05 | 0.8086 | 0.6964 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.15 | 0.7122 | 0.5086 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.3 | 0.6201 | 0.4322 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.0 | 0.6733 | 0.6733 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.05 | 0.5611 | 0.5611 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.15 | 0.5253 | 0.5253 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.3 | 0.3563 | 0.3563 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.0 | 0.6267 | 0.2804 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.05 | 0.6174 | 0.2703 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.15 | 0.5937 | 0.2490 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.3 | 0.5474 | 0.2100 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.0 | 0.4283 | 0.2274 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.05 | 0.4227 | 0.2223 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.15 | 0.4083 | 0.2146 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.3 | 0.3671 | 0.1816 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.0 | 0.1771 | 0.1771 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.05 | 0.1859 | 0.1859 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.15 | 0.1825 | 0.1825 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.3 | 0.1476 | 0.1476 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.05 | 0.9975 | 0.9807 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.15 | 0.9791 | 0.8535 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.3 | 0.9322 | 0.5978 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.0 | 0.8308 | 0.7333 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.05 | 0.8269 | 0.7271 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.15 | 0.7520 | 0.6277 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.3 | 0.5833 | 0.3829 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.0 | 0.7038 | 0.7038 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.05 | 0.6902 | 0.6902 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.15 | 0.5848 | 0.5848 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.3 | 0.3993 | 0.3993 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.0 | 0.7224 | 0.3607 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.05 | 0.7151 | 0.3533 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.15 | 0.6802 | 0.3157 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.3 | 0.6256 | 0.2659 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.0 | 0.5243 | 0.2920 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.05 | 0.5154 | 0.2845 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.15 | 0.4769 | 0.2531 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.3 | 0.4193 | 0.2085 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.0 | 0.2599 | 0.2599 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.05 | 0.2532 | 0.2532 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.15 | 0.2216 | 0.2216 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.3 | 0.1873 | 0.1873 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.0 | 1.0000 | 1.0000 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.05 | 0.9908 | 0.9433 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.15 | 0.9514 | 0.7428 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.3 | 0.8895 | 0.5468 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.0 | 0.8101 | 0.6787 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.05 | 0.7853 | 0.6439 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.15 | 0.6860 | 0.5033 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.3 | 0.5602 | 0.3786 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.0 | 0.6735 | 0.6735 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.05 | 0.6382 | 0.6382 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.15 | 0.4966 | 0.4966 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.3 | 0.3770 | 0.3770 |

## 四、口径 B 的判定明细

### H17.1（验证性）

| trace | ρ | policy | 判据量（B） | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | L_0.0=0.3096；L_0.05=0.3123；L_0.15=0.2956；L_0.3=0.2513 | False |
| `azure_code.csv` | 0.65 | shortest | L_0.0=0.3897；L_0.05=0.3155；L_0.15=0.3183；L_0.3=0.2277 | False |
| `azure_code.csv` | 0.85 | hrrn | L_0.0=0.3708；L_0.05=0.3754；L_0.15=0.3559；L_0.3=0.3254 | False |
| `azure_code.csv` | 0.85 | shortest | L_0.0=0.3856；L_0.05=0.4034；L_0.15=0.3985；L_0.3=0.4205 | False |
| `azure_code.csv` | 1.0 | hrrn | L_0.0=0.4296；L_0.05=0.4108；L_0.15=0.3842；L_0.3=0.3854 | False |
| `azure_code.csv` | 1.0 | shortest | L_0.0=0.3770；L_0.05=0.3956；L_0.15=0.4080；L_0.3=0.3823 | False |
| `azure_code.csv` | 1.5 | hrrn | L_0.0=0.4724；L_0.05=0.4755；L_0.15=0.4705；L_0.3=0.4693 | False |
| `azure_code.csv` | 1.5 | shortest | L_0.0=0.5624；L_0.05=0.5625；L_0.15=0.5551；L_0.3=0.5824 | False |
| `azure_conv.csv` | 0.65 | hrrn | L_0.0=0.0666；L_0.05=0.1494；L_0.15=0.0662；L_0.3=0.0941 | False |
| `azure_conv.csv` | 0.65 | shortest | L_0.0=0.2892；L_0.05=0.4097；L_0.15=0.1265；L_0.3=0.1423 | False |
| `azure_conv.csv` | 0.85 | hrrn | L_0.0=0.1095；L_0.05=0.1403；L_0.15=0.0747；L_0.3=0.0611 | False |
| `azure_conv.csv` | 0.85 | shortest | L_0.0=0.3267；L_0.05=0.3313；L_0.15=0.3049；L_0.3=0.2435 | False |
| `azure_conv.csv` | 1.0 | hrrn | L_0.0=0.1033；L_0.05=0.0843；L_0.15=0.0665；L_0.3=0.0624 | False |
| `azure_conv.csv` | 1.0 | shortest | L_0.0=0.2962；L_0.05=0.2906；L_0.15=0.2687；L_0.3=0.1984 | False |
| `azure_conv.csv` | 1.5 | hrrn | L_0.0=0.1008；L_0.05=0.1001；L_0.15=0.0941；L_0.3=0.0786 | False |
| `azure_conv.csv` | 1.5 | shortest | L_0.0=0.3265；L_0.05=0.3051；L_0.15=0.2463；L_0.3=0.1698 | False |

### H17.2（验证性）

| trace | ρ | policy | 判据量（B） | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | L_0.0=0.3096 | True |
| `azure_code.csv` | 0.65 | shortest | L_0.0=0.3897 | True |
| `azure_code.csv` | 0.85 | hrrn | L_0.0=0.3708 | True |
| `azure_code.csv` | 0.85 | shortest | L_0.0=0.3856 | True |
| `azure_code.csv` | 1.0 | hrrn | L_0.0=0.4296 | True |
| `azure_code.csv` | 1.0 | shortest | L_0.0=0.3770 | True |
| `azure_code.csv` | 1.5 | hrrn | L_0.0=0.4724 | True |
| `azure_code.csv` | 1.5 | shortest | L_0.0=0.5624 | True |
| `azure_conv.csv` | 0.65 | hrrn | L_0.0=0.0666 | False |
| `azure_conv.csv` | 0.65 | shortest | L_0.0=0.2892 | True |
| `azure_conv.csv` | 0.85 | hrrn | L_0.0=0.1095 | True |
| `azure_conv.csv` | 0.85 | shortest | L_0.0=0.3267 | True |
| `azure_conv.csv` | 1.0 | hrrn | L_0.0=0.1033 | True |
| `azure_conv.csv` | 1.0 | shortest | L_0.0=0.2962 | True |
| `azure_conv.csv` | 1.5 | hrrn | L_0.0=0.1008 | True |
| `azure_conv.csv` | 1.5 | shortest | L_0.0=0.3265 | True |

### H17.3（探索性）

| trace | ρ | policy | 判据量（B） | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | S_ana_0.15=0.6002；S_ana_0.30=0.6049 | False |
| `azure_code.csv` | 0.65 | shortest | S_ana_0.15=0.8989；S_ana_0.30=0.8488 | True |
| `azure_code.csv` | 0.85 | hrrn | S_ana_0.15=0.6516；S_ana_0.30=0.6173 | True |
| `azure_code.csv` | 0.85 | shortest | S_ana_0.15=0.9693；S_ana_0.30=0.9329 | True |
| `azure_code.csv` | 1.0 | hrrn | S_ana_0.15=0.6786；S_ana_0.30=0.6676 | True |
| `azure_code.csv` | 1.0 | shortest | S_ana_0.15=0.9910；S_ana_0.30=0.9311 | True |
| `azure_code.csv` | 1.5 | hrrn | S_ana_0.15=0.7602；S_ana_0.30=0.7477 | True |
| `azure_code.csv` | 1.5 | shortest | S_ana_0.15=0.9932；S_ana_0.30=0.9706 | True |
| `azure_conv.csv` | 0.65 | hrrn | S_ana_0.15=0.2795；S_ana_0.30=0.2677 | True |
| `azure_conv.csv` | 0.65 | shortest | S_ana_0.15=0.7237；S_ana_0.30=0.6118 | True |
| `azure_conv.csv` | 0.85 | hrrn | S_ana_0.15=0.2767；S_ana_0.30=0.2297 | True |
| `azure_conv.csv` | 0.85 | shortest | S_ana_0.15=0.8303；S_ana_0.30=0.5998 | True |
| `azure_conv.csv` | 1.0 | hrrn | S_ana_0.15=0.2490；S_ana_0.30=0.2100 | True |
| `azure_conv.csv` | 1.0 | shortest | S_ana_0.15=0.8535；S_ana_0.30=0.5978 | True |
| `azure_conv.csv` | 1.5 | hrrn | S_ana_0.15=0.3157；S_ana_0.30=0.2659 | True |
| `azure_conv.csv` | 1.5 | shortest | S_ana_0.15=0.7428；S_ana_0.30=0.5468 | True |

### H17.4（探索性）

| trace | ρ | policy | 判据量（B） | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | G_0.0=0.1428；G_0.30=0.1045 | False |
| `azure_code.csv` | 0.65 | shortest | G_0.0=0.2678；G_0.30=0.0578 | False |
| `azure_code.csv` | 0.85 | hrrn | G_0.0=0.1571；G_0.30=0.1271 | False |
| `azure_code.csv` | 0.85 | shortest | G_0.0=0.1558；G_0.30=0.1930 | True |
| `azure_code.csv` | 1.0 | hrrn | G_0.0=0.1021；G_0.30=0.0999 | False |
| `azure_code.csv` | 1.0 | shortest | G_0.0=0.1618；G_0.30=0.1693 | True |
| `azure_code.csv` | 1.5 | hrrn | G_0.0=0.1100；G_0.30=0.1036 | False |
| `azure_code.csv` | 1.5 | shortest | G_0.0=0.1267；G_0.30=0.1308 | True |
| `azure_conv.csv` | 0.65 | hrrn | G_0.0=0.0475；G_0.30=0.0653 | True |
| `azure_conv.csv` | 0.65 | shortest | G_0.0=0.0756；G_0.30=0.0817 | True |
| `azure_conv.csv` | 0.85 | hrrn | G_0.0=0.0409；G_0.30=0.0293 | False |
| `azure_conv.csv` | 0.85 | shortest | G_0.0=0.0943；G_0.30=0.0759 | False |
| `azure_conv.csv` | 1.0 | hrrn | G_0.0=0.0503；G_0.30=0.0340 | False |
| `azure_conv.csv` | 1.0 | shortest | G_0.0=0.0295；G_0.30=-0.0165 | False |
| `azure_conv.csv` | 1.5 | hrrn | G_0.0=0.0321；G_0.30=0.0212 | False |
| `azure_conv.csv` | 1.5 | shortest | G_0.0=0.0052；G_0.30=0.0016 | False |

### H17.5（探索性）

| trace | ρ | policy | 判据量（B） | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | G_0.0=0.1428 | False |
| `azure_code.csv` | 0.65 | shortest | G_0.0=0.2678 | False |
| `azure_code.csv` | 0.85 | hrrn | G_0.0=0.1571 | False |
| `azure_code.csv` | 0.85 | shortest | G_0.0=0.1558 | False |
| `azure_code.csv` | 1.0 | hrrn | G_0.0=0.1021 | False |
| `azure_code.csv` | 1.0 | shortest | G_0.0=0.1618 | False |
| `azure_code.csv` | 1.5 | hrrn | G_0.0=0.1100 | False |
| `azure_code.csv` | 1.5 | shortest | G_0.0=0.1267 | False |
| `azure_conv.csv` | 0.65 | hrrn | G_0.0=0.0475 | False |
| `azure_conv.csv` | 0.65 | shortest | G_0.0=0.0756 | False |
| `azure_conv.csv` | 0.85 | hrrn | G_0.0=0.0409 | False |
| `azure_conv.csv` | 0.85 | shortest | G_0.0=0.0943 | False |
| `azure_conv.csv` | 1.0 | hrrn | G_0.0=0.0503 | False |
| `azure_conv.csv` | 1.0 | shortest | G_0.0=0.0295 | False |
| `azure_conv.csv` | 1.5 | hrrn | G_0.0=0.0321 | False |
| `azure_conv.csv` | 1.5 | shortest | G_0.0=0.0052 | False |

## 五、口径 C（绝对口径，只报告方向，不参与判定）

`tiered_<arm>` = 该臂 tiered 运行的 `mean_response_s/fifo` 逐种子均值；比值越小越好。

| trace | ρ | policy | σ | tiered_default | tiered_b1024 | tiered_analytic | b1024 优于 default 的种子 | analytic 优于 b1024 的种子 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | 0.0 | 0.9648 | 0.9517 | 0.9457 | 6/10 | 7/10 |
| `azure_code.csv` | 0.65 | shortest | 0.05 | 0.9641 | 0.9554 | 0.9490 | 7/10 | 8/10 |
| `azure_code.csv` | 0.65 | shortest | 0.15 | 0.9676 | 0.9594 | 0.9525 | 9/10 | 8/10 |
| `azure_code.csv` | 0.65 | shortest | 0.3 | 0.9633 | 0.9608 | 0.9535 | 5/10 | 8/10 |
| `azure_code.csv` | 0.65 | hrrn | 0.0 | 0.9804 | 0.9730 | 0.9645 | 10/10 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | 0.05 | 0.9810 | 0.9736 | 0.9658 | 7/10 | 7/10 |
| `azure_code.csv` | 0.65 | hrrn | 0.15 | 0.9811 | 0.9748 | 0.9669 | 6/10 | 6/10 |
| `azure_code.csv` | 0.65 | hrrn | 0.3 | 0.9786 | 0.9735 | 0.9663 | 7/10 | 8/10 |
| `azure_code.csv` | 0.85 | shortest | 0.0 | 0.8369 | 0.8067 | 0.7623 | 9/10 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | 0.05 | 0.8366 | 0.8056 | 0.7640 | 9/10 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | 0.15 | 0.8420 | 0.8065 | 0.7695 | 9/10 | 9/10 |
| `azure_code.csv` | 0.85 | shortest | 0.3 | 0.8513 | 0.8143 | 0.7707 | 9/10 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | 0.0 | 0.9214 | 0.8872 | 0.8406 | 9/10 | 9/10 |
| `azure_code.csv` | 0.85 | hrrn | 0.05 | 0.9211 | 0.8910 | 0.8393 | 9/10 | 8/10 |
| `azure_code.csv` | 0.85 | hrrn | 0.15 | 0.9200 | 0.8910 | 0.8411 | 9/10 | 9/10 |
| `azure_code.csv` | 0.85 | hrrn | 0.3 | 0.9176 | 0.8889 | 0.8442 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | 0.0 | 0.6965 | 0.6319 | 0.5460 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | 0.05 | 0.7000 | 0.6412 | 0.5333 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | 0.15 | 0.7068 | 0.6366 | 0.5399 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | 0.3 | 0.7167 | 0.6444 | 0.5534 | 10/10 | 9/10 |
| `azure_code.csv` | 1.0 | hrrn | 0.0 | 0.8402 | 0.7972 | 0.6593 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | 0.05 | 0.8408 | 0.7983 | 0.6618 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | 0.15 | 0.8384 | 0.7962 | 0.6739 | 10/10 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | 0.3 | 0.8409 | 0.7968 | 0.6707 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | 0.0 | 0.6437 | 0.5626 | 0.2839 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | 0.05 | 0.6455 | 0.5676 | 0.2844 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | 0.15 | 0.6524 | 0.5739 | 0.2856 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | 0.3 | 0.6770 | 0.5902 | 0.2904 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | 0.0 | 0.7559 | 0.6830 | 0.4430 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | 0.05 | 0.7559 | 0.6823 | 0.4418 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | 0.15 | 0.7536 | 0.6837 | 0.4406 | 10/10 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | 0.3 | 0.7580 | 0.6881 | 0.4412 | 10/10 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | 0.0 | 0.9579 | 0.9573 | 0.9556 | 7/10 | 9/10 |
| `azure_conv.csv` | 0.65 | shortest | 0.05 | 0.9587 | 0.9579 | 0.9551 | 7/10 | 9/10 |
| `azure_conv.csv` | 0.65 | shortest | 0.15 | 0.9581 | 0.9576 | 0.9567 | 5/10 | 5/10 |
| `azure_conv.csv` | 0.65 | shortest | 0.3 | 0.9568 | 0.9556 | 0.9547 | 9/10 | 5/10 |
| `azure_conv.csv` | 0.65 | hrrn | 0.0 | 0.9730 | 0.9719 | 0.9715 | 6/10 | 6/10 |
| `azure_conv.csv` | 0.65 | hrrn | 0.05 | 0.9734 | 0.9713 | 0.9700 | 8/10 | 6/10 |
| `azure_conv.csv` | 0.65 | hrrn | 0.15 | 0.9724 | 0.9711 | 0.9708 | 7/10 | 3/10 |
| `azure_conv.csv` | 0.65 | hrrn | 0.3 | 0.9723 | 0.9704 | 0.9696 | 8/10 | 4/10 |
| `azure_conv.csv` | 0.85 | shortest | 0.0 | 0.8560 | 0.8528 | 0.8449 | 9/10 | 9/10 |
| `azure_conv.csv` | 0.85 | shortest | 0.05 | 0.8586 | 0.8539 | 0.8471 | 9/10 | 8/10 |
| `azure_conv.csv` | 0.85 | shortest | 0.15 | 0.8532 | 0.8539 | 0.8418 | 4/10 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | 0.3 | 0.8473 | 0.8429 | 0.8333 | 7/10 | 8/10 |
| `azure_conv.csv` | 0.85 | hrrn | 0.0 | 0.9041 | 0.9009 | 0.8956 | 8/10 | 8/10 |
| `azure_conv.csv` | 0.85 | hrrn | 0.05 | 0.9063 | 0.9024 | 0.8956 | 9/10 | 9/10 |
| `azure_conv.csv` | 0.85 | hrrn | 0.15 | 0.9013 | 0.8996 | 0.8951 | 8/10 | 9/10 |
| `azure_conv.csv` | 0.85 | hrrn | 0.3 | 0.8966 | 0.8936 | 0.8903 | 7/10 | 8/10 |
| `azure_conv.csv` | 1.0 | shortest | 0.0 | 0.6795 | 0.6771 | 0.6553 | 6/10 | 9/10 |
| `azure_conv.csv` | 1.0 | shortest | 0.05 | 0.6790 | 0.6759 | 0.6547 | 7/10 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | 0.15 | 0.6824 | 0.6783 | 0.6569 | 7/10 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | 0.3 | 0.6787 | 0.6807 | 0.6548 | 4/10 | 9/10 |
| `azure_conv.csv` | 1.0 | hrrn | 0.0 | 0.8025 | 0.7935 | 0.7840 | 10/10 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | 0.05 | 0.8014 | 0.7947 | 0.7860 | 10/10 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | 0.15 | 0.8010 | 0.7948 | 0.7882 | 9/10 | 7/10 |
| `azure_conv.csv` | 1.0 | hrrn | 0.3 | 0.7988 | 0.7911 | 0.7847 | 10/10 | 8/10 |
| `azure_conv.csv` | 1.5 | shortest | 0.0 | 0.5233 | 0.5228 | 0.4902 | 5/10 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | 0.05 | 0.5226 | 0.5220 | 0.4899 | 6/10 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | 0.15 | 0.5213 | 0.5205 | 0.4893 | 5/10 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | 0.3 | 0.5181 | 0.5178 | 0.4874 | 6/10 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | 0.0 | 0.6541 | 0.6470 | 0.6318 | 10/10 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | 0.05 | 0.6538 | 0.6467 | 0.6310 | 10/10 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | 0.15 | 0.6539 | 0.6459 | 0.6300 | 10/10 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | 0.3 | 0.6522 | 0.6458 | 0.6284 | 9/10 | 10/10 |

## 六、局限

- 本节只做口径重算，不新增任何仿真；所有运行的原始行来自已归档的 runs.csv。
- 口径 B 与 E14/E15/E18 一致；口径 A 是 E16/E16b/E17 的原始实现。两者都如实保留。
- 口径 C 不使用 flat 基线，因此没有 share 概念，只用于确认跨臂方向，不参与假设判定。
- 门槛 12/16 与 8/16 未因结果修改；若某假设在口径 B 下翻转，按翻转如实报告。
- σ=0 时 analytic 臂的 tiered 与 oracle 逐位相同，任何基线下 share 都等于 1，因此 H17.2 在两种口径下完全相同。
