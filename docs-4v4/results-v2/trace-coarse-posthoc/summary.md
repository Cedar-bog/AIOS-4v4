# E16b 粗档位的划分与标签语义哪个起作用（E16 的事后探索）

预注册：`docs-4v4/results-v2/PREREG_v2.md` §E16b（写于 **E16 结果之后**、E16b 运行之前）。

**性质**：E16b 是在看到 E16 结果之后设计的补充实验，全部假设为**探索性**，不能加强任何验证性结论；它只做两件事——把 E16 里因构造退化而**不可判定**的 H16.2 / H16.4 换成可判定的形式，并检验 E18 机制解释的边界。

## 一、设计与构造

- 场景：80 个（2 条 trace × ρ∈[0.65, 0.85, 1.0, 1.5] × 10 种子），每场景 500 请求、capacity 4；与 E16 完全相同。
- 模式（4）：`flat`、`coarse3`、`coarse3_perm`、`coarse3_shuffle`。
- 臂（2）：`default` = `CountingPredictor(cold_start_ms=500.0, token_bucket=256, window=32)`；`b1024` = `CountingPredictor(cold_start_ms=500.0, token_bucket=1024, window=32)`。
- 运行数：1440 = 80 场景 × （2 参照 + 2 臂 × 4 模式 × 2 策略）。

### 1.1 `coarse3_shuffle` 的构造

取 `coarse3` 的声明值列表 D（长度 = 请求数），按 (trace, seed) 抽取一个均匀随机位置置换 σ（RNG 种子 = `sha256(f"e16b:{trace}:{seed}:coarse3_shuffle")` 前 8 字节），声明值 = `D[σ(i)]`。于是：**声明值多重集与 `coarse3` 逐位相同**（这正是 E16 预注册原文想要、但在 `caps[π(b)]` 构造下不可满足的校验 5）、键空间完全相同（同样只有 3 个输出档位），但**划分被破坏**——声明值与请求的真实 output 独立（受固定多重集约束）。

## 二、校验（不通过即中止）

| 1 与 E16 归档逐位一致（flat / coarse3 / coarse3_perm + 参照行） | True | rows=1120 values=36480 missing=0 mismatched=0 max_abs_diff=0.000e+00 |
| 2 退化复核（coarse3 与 coarse3_perm 逐位相同） | True | pairs=320 differing_pairs=0 |
| 3 声明值多重集逐位相同 | True | multiset_mismatches=0 requests=40000 |
| 4 声明值只取 3 个不同值 | True | distinct=3–3 |
| 5 档位无关性（4 模式） | True | comparisons=720 mismatches=0 |
| 6 配置数与运行数（以运行时为准） | True | modes=4 arms=2 runs=1440 rows_written=1440 |

只报告的补充量：`coarse3_shuffle` 中声明值低于真实 output 的请求数 = 13316（占 40000 的 33.3%）；声明值恰与 `coarse3` 相同的请求数 = 13516（实测 33.8%），而随机置换下“同值”的**边际期望率** = 33.4%——两者相等即说明**声明值与请求的真实档位统计独立**（标签正确率不高于碰巧）。这些量不参与任何判定。

## 三、份额明细（share = (flat − mode)/(flat − oracle)）

### 3.1 臂 `default`

| trace | ρ | policy | mode | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | share | share_seed_median | seeds_better_than_flat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | coarse3 | 0.9952 | 0.9657 | 0.9477 | 0.0475 | 0.6204 | 0.6246 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3_perm | 0.9952 | 0.9657 | 0.9477 | 0.0475 | 0.6204 | 0.6246 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3_shuffle | 0.9952 | 1.0049 | 0.9477 | 0.0475 | -0.2045 | -0.0513 | 5/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3 | 0.9957 | 0.9782 | 0.9477 | 0.048 | 0.3653 | 0.3716 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_perm | 0.9957 | 0.9782 | 0.9477 | 0.048 | 0.3653 | 0.3716 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_shuffle | 0.9957 | 0.9998 | 0.9477 | 0.048 | -0.086 | -0.0689 | 2/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3 | 0.9459 | 0.8375 | 0.7639 | 0.182 | 0.5958 | 0.5872 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3_perm | 0.9459 | 0.8375 | 0.7639 | 0.182 | 0.5958 | 0.5872 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3_shuffle | 0.9459 | 0.9889 | 0.7639 | 0.182 | -0.2358 | -0.1026 | 1/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3 | 0.9856 | 0.9144 | 0.7639 | 0.2217 | 0.3209 | 0.3304 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_perm | 0.9856 | 0.9144 | 0.7639 | 0.2217 | 0.3209 | 0.3304 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_shuffle | 0.9856 | 0.9921 | 0.7639 | 0.2217 | -0.0296 | -0.0363 | 4/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3 | 0.9453 | 0.7364 | 0.5362 | 0.4091 | 0.5108 | 0.4873 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3_perm | 0.9453 | 0.7364 | 0.5362 | 0.4091 | 0.5108 | 0.4873 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3_shuffle | 0.9453 | 0.9918 | 0.5362 | 0.4091 | -0.1137 | -0.0788 | 5/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3 | 0.9645 | 0.8391 | 0.5362 | 0.4283 | 0.2927 | 0.3093 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_perm | 0.9645 | 0.8391 | 0.5362 | 0.4283 | 0.2927 | 0.3093 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_shuffle | 0.9645 | 0.9769 | 0.5362 | 0.4283 | -0.029 | -0.0378 | 3/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3 | 0.9419 | 0.561 | 0.2811 | 0.6608 | 0.5764 | 0.5893 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3_perm | 0.9419 | 0.561 | 0.2811 | 0.6608 | 0.5764 | 0.5893 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3_shuffle | 0.9419 | 0.9466 | 0.2811 | 0.6608 | -0.0071 | -0.0143 | 5/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3 | 0.9463 | 0.7125 | 0.2811 | 0.6652 | 0.3515 | 0.3418 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_perm | 0.9463 | 0.7125 | 0.2811 | 0.6652 | 0.3515 | 0.3418 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_shuffle | 0.9463 | 0.9483 | 0.2811 | 0.6652 | -0.0031 | -0.0085 | 5/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3 | 0.9648 | 0.9597 | 0.9537 | 0.0111 | 0.452 | 0.4207 | 9/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_perm | 0.9648 | 0.9597 | 0.9537 | 0.0111 | 0.452 | 0.4207 | 9/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_shuffle | 0.9648 | 0.9676 | 0.9537 | 0.0111 | -0.2523 | -0.223 | 1/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3 | 0.9774 | 0.9749 | 0.9537 | 0.0238 | 0.1078 | 0.0898 | 8/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_perm | 0.9774 | 0.9749 | 0.9537 | 0.0238 | 0.1078 | 0.0898 | 8/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_shuffle | 0.9774 | 0.9776 | 0.9537 | 0.0238 | -0.0075 | -0.0165 | 4/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3 | 0.873 | 0.8651 | 0.8354 | 0.0376 | 0.2088 | 0.2229 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_perm | 0.873 | 0.8651 | 0.8354 | 0.0376 | 0.2088 | 0.2229 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_shuffle | 0.873 | 0.8772 | 0.8354 | 0.0376 | -0.1114 | -0.103 | 1/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3 | 0.918 | 0.9027 | 0.8354 | 0.0826 | 0.1856 | 0.1864 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_perm | 0.918 | 0.9027 | 0.8354 | 0.0826 | 0.1856 | 0.1864 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_shuffle | 0.918 | 0.9199 | 0.8354 | 0.0826 | -0.0237 | -0.0338 | 2/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3 | 0.7378 | 0.7105 | 0.643 | 0.0948 | 0.2885 | 0.2953 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_perm | 0.7378 | 0.7105 | 0.643 | 0.0948 | 0.2885 | 0.2953 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_shuffle | 0.7378 | 0.7507 | 0.643 | 0.0948 | -0.1364 | -0.1058 | 2/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3 | 0.8363 | 0.8057 | 0.643 | 0.1933 | 0.1583 | 0.1645 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_perm | 0.8363 | 0.8057 | 0.643 | 0.1933 | 0.1583 | 0.1645 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_shuffle | 0.8363 | 0.8404 | 0.643 | 0.1933 | -0.0212 | -0.0165 | 1/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3 | 0.586 | 0.5409 | 0.4558 | 0.1302 | 0.3462 | 0.329 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_perm | 0.586 | 0.5409 | 0.4558 | 0.1302 | 0.3462 | 0.329 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_shuffle | 0.586 | 0.5902 | 0.4558 | 0.1302 | -0.0323 | -0.0569 | 5/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3 | 0.7103 | 0.6578 | 0.4558 | 0.2545 | 0.2062 | 0.201 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_perm | 0.7103 | 0.6578 | 0.4558 | 0.2545 | 0.2062 | 0.201 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_shuffle | 0.7103 | 0.7157 | 0.4558 | 0.2545 | -0.0214 | -0.0213 | 2/10 |

### 3.2 臂 `b1024`

| trace | ρ | policy | mode | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | share | share_seed_median | seeds_better_than_flat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | coarse3 | 0.9925 | 0.9634 | 0.9477 | 0.0449 | 0.6504 | 0.7127 | 9/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3_perm | 0.9925 | 0.9634 | 0.9477 | 0.0449 | 0.6504 | 0.7127 | 9/10 |
| `azure_code.csv` | 0.65 | shortest | coarse3_shuffle | 0.9925 | 0.9952 | 0.9477 | 0.0449 | -0.0596 | -0.0516 | 4/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3 | 0.9982 | 0.9761 | 0.9477 | 0.0505 | 0.4385 | 0.4325 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_perm | 0.9982 | 0.9761 | 0.9477 | 0.0505 | 0.4385 | 0.4325 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | coarse3_shuffle | 0.9982 | 0.9994 | 0.9477 | 0.0505 | -0.0239 | -0.0503 | 2/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3 | 0.9309 | 0.8287 | 0.7639 | 0.167 | 0.6121 | 0.6473 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3_perm | 0.9309 | 0.8287 | 0.7639 | 0.167 | 0.6121 | 0.6473 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | coarse3_shuffle | 0.9309 | 0.9663 | 0.7639 | 0.167 | -0.2119 | -0.0961 | 2/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3 | 0.9889 | 0.9051 | 0.7639 | 0.2251 | 0.3724 | 0.3449 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_perm | 0.9889 | 0.9051 | 0.7639 | 0.2251 | 0.3724 | 0.3449 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | coarse3_shuffle | 0.9889 | 0.9862 | 0.7639 | 0.2251 | 0.012 | 0.0052 | 5/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3 | 0.881 | 0.6919 | 0.5362 | 0.3447 | 0.5484 | 0.5461 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3_perm | 0.881 | 0.6919 | 0.5362 | 0.3447 | 0.5484 | 0.5461 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | coarse3_shuffle | 0.881 | 0.8989 | 0.5362 | 0.3447 | -0.0519 | -0.1509 | 3/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3 | 0.9708 | 0.8253 | 0.5362 | 0.4346 | 0.335 | 0.3313 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_perm | 0.9708 | 0.8253 | 0.5362 | 0.4346 | 0.335 | 0.3313 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | coarse3_shuffle | 0.9708 | 0.9668 | 0.5362 | 0.4346 | 0.0094 | 0.0167 | 6/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3 | 0.8945 | 0.5519 | 0.2811 | 0.6134 | 0.5586 | 0.5728 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3_perm | 0.8945 | 0.5519 | 0.2811 | 0.6134 | 0.5586 | 0.5728 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | coarse3_shuffle | 0.8945 | 0.9318 | 0.2811 | 0.6134 | -0.0608 | -0.0599 | 3/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3 | 0.95 | 0.6974 | 0.2811 | 0.6689 | 0.3776 | 0.3777 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_perm | 0.95 | 0.6974 | 0.2811 | 0.6689 | 0.3776 | 0.3777 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | coarse3_shuffle | 0.95 | 0.9542 | 0.2811 | 0.6689 | -0.0063 | -0.0036 | 5/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3 | 0.9698 | 0.9598 | 0.9537 | 0.0161 | 0.6223 | 0.5547 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_perm | 0.9698 | 0.9598 | 0.9537 | 0.0161 | 0.6223 | 0.5547 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | coarse3_shuffle | 0.9698 | 0.9737 | 0.9537 | 0.0161 | -0.2452 | -0.2312 | 2/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3 | 0.9823 | 0.9723 | 0.9537 | 0.0286 | 0.3499 | 0.3482 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_perm | 0.9823 | 0.9723 | 0.9537 | 0.0286 | 0.3499 | 0.3482 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | coarse3_shuffle | 0.9823 | 0.9828 | 0.9537 | 0.0286 | -0.019 | -0.0164 | 5/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3 | 0.8996 | 0.8633 | 0.8354 | 0.0642 | 0.5644 | 0.5612 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_perm | 0.8996 | 0.8633 | 0.8354 | 0.0642 | 0.5644 | 0.5612 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | coarse3_shuffle | 0.8996 | 0.9089 | 0.8354 | 0.0642 | -0.1444 | -0.1419 | 1/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3 | 0.9504 | 0.9033 | 0.8354 | 0.115 | 0.4096 | 0.4064 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_perm | 0.9504 | 0.9033 | 0.8354 | 0.115 | 0.4096 | 0.4064 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | coarse3_shuffle | 0.9504 | 0.9508 | 0.8354 | 0.115 | -0.0034 | -0.0135 | 3/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3 | 0.7853 | 0.712 | 0.643 | 0.1423 | 0.515 | 0.5028 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_perm | 0.7853 | 0.712 | 0.643 | 0.1423 | 0.515 | 0.5028 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | coarse3_shuffle | 0.7853 | 0.8019 | 0.643 | 0.1423 | -0.1162 | -0.1641 | 1/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3 | 0.8996 | 0.8031 | 0.643 | 0.2566 | 0.3759 | 0.3717 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_perm | 0.8996 | 0.8031 | 0.643 | 0.2566 | 0.3759 | 0.3717 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | coarse3_shuffle | 0.8996 | 0.9012 | 0.643 | 0.2566 | -0.0065 | -0.0024 | 4/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3 | 0.6617 | 0.5402 | 0.4558 | 0.2059 | 0.59 | 0.5849 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_perm | 0.6617 | 0.5402 | 0.4558 | 0.2059 | 0.59 | 0.5849 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | coarse3_shuffle | 0.6617 | 0.6943 | 0.4558 | 0.2059 | -0.1583 | -0.0168 | 5/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3 | 0.8191 | 0.6555 | 0.4558 | 0.3633 | 0.4503 | 0.4576 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_perm | 0.8191 | 0.6555 | 0.4558 | 0.3633 | 0.4503 | 0.4576 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | coarse3_shuffle | 0.8191 | 0.8187 | 0.4558 | 0.3633 | 0.0013 | -0.0017 | 4/10 |

## 四、判定（全部为探索性）

### H16b.1（探索性）

- 命中 16/16 格，门槛 12/16，**通过**。
- 只报告的敏感性：shortest 单策略 8/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | share_coarse3=0.3653；share_coarse3_shuffle=-0.086 | True |
| `azure_code.csv` | 0.65 | shortest | share_coarse3=0.6204；share_coarse3_shuffle=-0.2045 | True |
| `azure_code.csv` | 0.85 | hrrn | share_coarse3=0.3209；share_coarse3_shuffle=-0.0296 | True |
| `azure_code.csv` | 0.85 | shortest | share_coarse3=0.5958；share_coarse3_shuffle=-0.2358 | True |
| `azure_code.csv` | 1.0 | hrrn | share_coarse3=0.2927；share_coarse3_shuffle=-0.029 | True |
| `azure_code.csv` | 1.0 | shortest | share_coarse3=0.5108；share_coarse3_shuffle=-0.1137 | True |
| `azure_code.csv` | 1.5 | hrrn | share_coarse3=0.3515；share_coarse3_shuffle=-0.0031 | True |
| `azure_code.csv` | 1.5 | shortest | share_coarse3=0.5764；share_coarse3_shuffle=-0.0071 | True |
| `azure_conv.csv` | 0.65 | hrrn | share_coarse3=0.1078；share_coarse3_shuffle=-0.0075 | True |
| `azure_conv.csv` | 0.65 | shortest | share_coarse3=0.452；share_coarse3_shuffle=-0.2523 | True |
| `azure_conv.csv` | 0.85 | hrrn | share_coarse3=0.1856；share_coarse3_shuffle=-0.0237 | True |
| `azure_conv.csv` | 0.85 | shortest | share_coarse3=0.2088；share_coarse3_shuffle=-0.1114 | True |
| `azure_conv.csv` | 1.0 | hrrn | share_coarse3=0.1583；share_coarse3_shuffle=-0.0212 | True |
| `azure_conv.csv` | 1.0 | shortest | share_coarse3=0.2885；share_coarse3_shuffle=-0.1364 | True |
| `azure_conv.csv` | 1.5 | hrrn | share_coarse3=0.2062；share_coarse3_shuffle=-0.0214 | True |
| `azure_conv.csv` | 1.5 | shortest | share_coarse3=0.3462；share_coarse3_shuffle=-0.0323 | True |

### H16b.2（探索性）

- 命中 10/16 格，门槛 12/16，**未通过**。
- 只报告的敏感性：shortest 单策略 2/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | share_coarse3_shuffle=-0.086；band=0.1 | True |
| `azure_code.csv` | 0.65 | shortest | share_coarse3_shuffle=-0.2045；band=0.1 | False |
| `azure_code.csv` | 0.85 | hrrn | share_coarse3_shuffle=-0.0296；band=0.1 | True |
| `azure_code.csv` | 0.85 | shortest | share_coarse3_shuffle=-0.2358；band=0.1 | False |
| `azure_code.csv` | 1.0 | hrrn | share_coarse3_shuffle=-0.029；band=0.1 | True |
| `azure_code.csv` | 1.0 | shortest | share_coarse3_shuffle=-0.1137；band=0.1 | False |
| `azure_code.csv` | 1.5 | hrrn | share_coarse3_shuffle=-0.0031；band=0.1 | True |
| `azure_code.csv` | 1.5 | shortest | share_coarse3_shuffle=-0.0071；band=0.1 | True |
| `azure_conv.csv` | 0.65 | hrrn | share_coarse3_shuffle=-0.0075；band=0.1 | True |
| `azure_conv.csv` | 0.65 | shortest | share_coarse3_shuffle=-0.2523；band=0.1 | False |
| `azure_conv.csv` | 0.85 | hrrn | share_coarse3_shuffle=-0.0237；band=0.1 | True |
| `azure_conv.csv` | 0.85 | shortest | share_coarse3_shuffle=-0.1114；band=0.1 | False |
| `azure_conv.csv` | 1.0 | hrrn | share_coarse3_shuffle=-0.0212；band=0.1 | True |
| `azure_conv.csv` | 1.0 | shortest | share_coarse3_shuffle=-0.1364；band=0.1 | False |
| `azure_conv.csv` | 1.5 | hrrn | share_coarse3_shuffle=-0.0214；band=0.1 | True |
| `azure_conv.csv` | 1.5 | shortest | share_coarse3_shuffle=-0.0323；band=0.1 | True |

### H16b.3（探索性）

- 命中 16/16 格，门槛 12/16，**通过**。
- 只报告的敏感性：shortest 单策略 8/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | key_hit_rate_coarse3=0.842807；key_hit_rate_coarse3_shuffle=0.846969 | True |
| `azure_code.csv` | 0.65 | shortest | key_hit_rate_coarse3=0.839963；key_hit_rate_coarse3_shuffle=0.845624 | True |
| `azure_code.csv` | 0.85 | hrrn | key_hit_rate_coarse3=0.846246；key_hit_rate_coarse3_shuffle=0.85557 | True |
| `azure_code.csv` | 0.85 | shortest | key_hit_rate_coarse3=0.84729；key_hit_rate_coarse3_shuffle=0.868751 | True |
| `azure_code.csv` | 1.0 | hrrn | key_hit_rate_coarse3=0.865658；key_hit_rate_coarse3_shuffle=0.876142 | True |
| `azure_code.csv` | 1.0 | shortest | key_hit_rate_coarse3=0.88515；key_hit_rate_coarse3_shuffle=0.88275 | True |
| `azure_code.csv` | 1.5 | hrrn | key_hit_rate_coarse3=0.903851；key_hit_rate_coarse3_shuffle=0.90127 | True |
| `azure_code.csv` | 1.5 | shortest | key_hit_rate_coarse3=0.943187；key_hit_rate_coarse3_shuffle=0.893274 | True |
| `azure_conv.csv` | 0.65 | hrrn | key_hit_rate_coarse3=0.92543；key_hit_rate_coarse3_shuffle=0.907386 | True |
| `azure_conv.csv` | 0.65 | shortest | key_hit_rate_coarse3=0.928041；key_hit_rate_coarse3_shuffle=0.910711 | True |
| `azure_conv.csv` | 0.85 | hrrn | key_hit_rate_coarse3=0.934272；key_hit_rate_coarse3_shuffle=0.917009 | True |
| `azure_conv.csv` | 0.85 | shortest | key_hit_rate_coarse3=0.939124；key_hit_rate_coarse3_shuffle=0.926536 | True |
| `azure_conv.csv` | 1.0 | hrrn | key_hit_rate_coarse3=0.946604；key_hit_rate_coarse3_shuffle=0.930515 | True |
| `azure_conv.csv` | 1.0 | shortest | key_hit_rate_coarse3=0.959841；key_hit_rate_coarse3_shuffle=0.952159 | True |
| `azure_conv.csv` | 1.5 | hrrn | key_hit_rate_coarse3=0.967418；key_hit_rate_coarse3_shuffle=0.957218 | True |
| `azure_conv.csv` | 1.5 | shortest | key_hit_rate_coarse3=0.989558；key_hit_rate_coarse3_shuffle=0.987971 | True |

只报告量：`coarse3` 与 `coarse3_shuffle` 的 `key_hit_rate` 最大绝对差 = 0.049913（预注册门槛为差值 ≤ 0.05）。

## 五、预测器质量（只报告）

| trace | ρ | policy | arm | mode | pred_mae_ms | pred_spearman | runs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3 | 96.231 | 0.8384 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 96.231 | 0.8384 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3_shuffle | 130.958 | 0.208 | 10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | flat | 130.636 | 0.2693 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3 | 101.781 | 0.8002 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3_perm | 101.781 | 0.8002 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3_shuffle | 137.333 | 0.2029 | 10 |
| `azure_code.csv` | 0.65 | hrrn | default | flat | 134.361 | 0.2208 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3 | 96.034 | 0.8388 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3_perm | 96.034 | 0.8388 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3_shuffle | 131.595 | 0.2094 | 10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | flat | 130.598 | 0.2699 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3 | 101.651 | 0.8003 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3_perm | 101.651 | 0.8003 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3_shuffle | 137.399 | 0.203 | 10 |
| `azure_code.csv` | 0.65 | shortest | default | flat | 134.504 | 0.2206 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3 | 96.293 | 0.837 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 96.293 | 0.837 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3_shuffle | 129.859 | 0.2095 | 10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | flat | 129.993 | 0.2686 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3 | 101.578 | 0.8009 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3_perm | 101.578 | 0.8009 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3_shuffle | 135.973 | 0.207 | 10 |
| `azure_code.csv` | 0.85 | hrrn | default | flat | 133.653 | 0.2215 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3 | 96.501 | 0.8382 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3_perm | 96.501 | 0.8382 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3_shuffle | 130.811 | 0.2092 | 10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | flat | 130.207 | 0.2687 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3 | 101.603 | 0.7994 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3_perm | 101.603 | 0.7994 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3_shuffle | 137.941 | 0.2054 | 10 |
| `azure_code.csv` | 0.85 | shortest | default | flat | 134.128 | 0.219 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3 | 96.635 | 0.8364 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 96.635 | 0.8364 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3_shuffle | 129.665 | 0.2102 | 10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | flat | 129.915 | 0.2666 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3 | 101.496 | 0.8003 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3_perm | 101.496 | 0.8003 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3_shuffle | 136.97 | 0.2062 | 10 |
| `azure_code.csv` | 1.0 | hrrn | default | flat | 133.322 | 0.2191 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3 | 96.592 | 0.8374 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3_perm | 96.592 | 0.8374 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3_shuffle | 130.398 | 0.2087 | 10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | flat | 129.858 | 0.2677 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3 | 102.401 | 0.8 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3_perm | 102.401 | 0.8 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3_shuffle | 138.817 | 0.2047 | 10 |
| `azure_code.csv` | 1.0 | shortest | default | flat | 134.262 | 0.2193 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3 | 95.822 | 0.8353 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 95.822 | 0.8353 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3_shuffle | 130.194 | 0.2151 | 10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | flat | 129.466 | 0.268 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3 | 102.335 | 0.8014 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3_perm | 102.335 | 0.8014 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3_shuffle | 138.522 | 0.2087 | 10 |
| `azure_code.csv` | 1.5 | hrrn | default | flat | 134.132 | 0.2242 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3 | 92.413 | 0.8364 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3_perm | 92.413 | 0.8364 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3_shuffle | 127.636 | 0.2215 | 10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | flat | 127.41 | 0.2562 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3 | 99.954 | 0.7994 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3_perm | 99.954 | 0.7994 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3_shuffle | 138.948 | 0.2059 | 10 |
| `azure_code.csv` | 1.5 | shortest | default | flat | 130.136 | 0.2282 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3 | 237.701 | 0.8486 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 237.701 | 0.8486 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3_shuffle | 535.021 | 0.4394 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | flat | 523.784 | 0.4666 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3 | 246.695 | 0.8436 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3_perm | 246.695 | 0.8436 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3_shuffle | 379.611 | 0.6363 | 10 |
| `azure_conv.csv` | 0.65 | hrrn | default | flat | 344.88 | 0.6674 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3 | 237.822 | 0.8488 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3_perm | 237.822 | 0.8488 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3_shuffle | 534.768 | 0.4399 | 10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | flat | 523.7 | 0.4665 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3 | 246.861 | 0.8434 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3_perm | 246.861 | 0.8434 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3_shuffle | 378.904 | 0.6365 | 10 |
| `azure_conv.csv` | 0.65 | shortest | default | flat | 345.191 | 0.6669 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3 | 238.198 | 0.8482 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 238.198 | 0.8482 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3_shuffle | 534.019 | 0.4408 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | flat | 523.005 | 0.4662 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3 | 247.095 | 0.8427 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3_perm | 247.095 | 0.8427 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3_shuffle | 379.413 | 0.635 | 10 |
| `azure_conv.csv` | 0.85 | hrrn | default | flat | 345.408 | 0.6672 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3 | 238.908 | 0.8481 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3_perm | 238.908 | 0.8481 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3_shuffle | 534.234 | 0.4409 | 10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | flat | 523.304 | 0.4673 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3 | 247.834 | 0.8422 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3_perm | 247.834 | 0.8422 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3_shuffle | 379.525 | 0.6352 | 10 |
| `azure_conv.csv` | 0.85 | shortest | default | flat | 346.045 | 0.6655 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3 | 238.923 | 0.8479 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 238.923 | 0.8479 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3_shuffle | 534.878 | 0.438 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | flat | 523.465 | 0.465 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3 | 247.861 | 0.8421 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3_perm | 247.861 | 0.8421 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3_shuffle | 378.802 | 0.6345 | 10 |
| `azure_conv.csv` | 1.0 | hrrn | default | flat | 345.977 | 0.6653 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3 | 239.893 | 0.8475 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3_perm | 239.893 | 0.8475 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3_shuffle | 534.077 | 0.441 | 10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | flat | 523.193 | 0.467 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3 | 248.136 | 0.8413 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3_perm | 248.136 | 0.8413 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3_shuffle | 380.276 | 0.6339 | 10 |
| `azure_conv.csv` | 1.0 | shortest | default | flat | 346.349 | 0.6651 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3 | 239.971 | 0.8456 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 239.971 | 0.8456 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3_shuffle | 533.177 | 0.4393 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | flat | 522.456 | 0.4684 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3 | 243.788 | 0.8442 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3_perm | 243.788 | 0.8442 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3_shuffle | 374.283 | 0.6339 | 10 |
| `azure_conv.csv` | 1.5 | hrrn | default | flat | 344.291 | 0.6647 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3 | 240.06 | 0.846 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3_perm | 240.06 | 0.846 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3_shuffle | 535.166 | 0.4396 | 10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | flat | 523.047 | 0.4657 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3 | 242.632 | 0.8476 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3_perm | 242.632 | 0.8476 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3_shuffle | 373.174 | 0.635 | 10 |
| `azure_conv.csv` | 1.5 | shortest | default | flat | 343.365 | 0.665 | 10 |

## 六、计数器（只报告）

| trace | ρ | policy | arm | mode | predict_calls | key_hits | global_fallbacks | cold_starts | distinct_keys | key_hit_rate | global_fallback_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3 | 1246.5 | 1184.2 | 57.3 | 5.0 | 24.0 | 0.949528 | 0.046366 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 1246.5 | 1184.2 | 57.3 | 5.0 | 24.0 | 0.949528 | 0.046366 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | coarse3_shuffle | 1289.5 | 1227.4 | 57.1 | 5.0 | 24.0 | 0.951346 | 0.044644 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | flat | 1288.4 | 1265.9 | 17.5 | 5.0 | 8.0 | 0.982208 | 0.013777 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3 | 1252.1 | 1056.3 | 190.8 | 5.0 | 77.0 | 0.842807 | 0.153096 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3_perm | 1252.1 | 1056.3 | 190.8 | 5.0 | 77.0 | 0.842807 | 0.153096 |
| `azure_code.csv` | 0.65 | hrrn | default | coarse3_shuffle | 1289.4 | 1094.3 | 190.1 | 5.0 | 77.1 | 0.846969 | 0.149019 |
| `azure_code.csv` | 0.65 | hrrn | default | flat | 1282.2 | 1209.0 | 68.2 | 5.0 | 29.1 | 0.941994 | 0.053978 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3 | 1226.5 | 1164.0 | 57.5 | 5.0 | 24.0 | 0.948478 | 0.047345 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3_perm | 1226.5 | 1164.0 | 57.5 | 5.0 | 24.0 | 0.948478 | 0.047345 |
| `azure_code.csv` | 0.65 | shortest | b1024 | coarse3_shuffle | 1285.4 | 1224.2 | 56.2 | 5.0 | 24.0 | 0.951389 | 0.04457 |
| `azure_code.csv` | 0.65 | shortest | b1024 | flat | 1279.2 | 1256.6 | 17.6 | 5.0 | 8.0 | 0.982003 | 0.013954 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3 | 1232.0 | 1035.5 | 191.5 | 5.0 | 77.0 | 0.839963 | 0.155889 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3_perm | 1232.0 | 1035.5 | 191.5 | 5.0 | 77.0 | 0.839963 | 0.155889 |
| `azure_code.csv` | 0.65 | shortest | default | coarse3_shuffle | 1298.9 | 1101.8 | 192.1 | 5.0 | 77.1 | 0.845624 | 0.150356 |
| `azure_code.csv` | 0.65 | shortest | default | flat | 1284.7 | 1209.2 | 70.5 | 5.0 | 29.1 | 0.940561 | 0.055417 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3 | 2370.0 | 2278.5 | 86.1 | 5.4 | 24.0 | 0.95824 | 0.03911 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 2370.0 | 2278.5 | 86.1 | 5.4 | 24.0 | 0.95824 | 0.03911 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | coarse3_shuffle | 2696.2 | 2600.3 | 90.5 | 5.4 | 24.0 | 0.960699 | 0.036879 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | flat | 2703.1 | 2674.1 | 23.6 | 5.4 | 8.0 | 0.987433 | 0.010152 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3 | 2408.0 | 2053.2 | 349.4 | 5.4 | 77.0 | 0.846246 | 0.151132 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3_perm | 2408.0 | 2053.2 | 349.4 | 5.4 | 77.0 | 0.846246 | 0.151132 |
| `azure_code.csv` | 0.85 | hrrn | default | coarse3_shuffle | 2711.0 | 2344.3 | 361.3 | 5.4 | 77.1 | 0.85557 | 0.142001 |
| `azure_code.csv` | 0.85 | hrrn | default | flat | 2687.3 | 2564.6 | 117.3 | 5.4 | 29.1 | 0.948564 | 0.049005 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3 | 2077.1 | 1998.4 | 73.3 | 5.4 | 24.0 | 0.958976 | 0.038123 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3_perm | 2077.1 | 1998.4 | 73.3 | 5.4 | 24.0 | 0.958976 | 0.038123 |
| `azure_code.csv` | 0.85 | shortest | b1024 | coarse3_shuffle | 2628.9 | 2529.4 | 94.1 | 5.4 | 24.0 | 0.957399 | 0.040131 |
| `azure_code.csv` | 0.85 | shortest | b1024 | flat | 2465.2 | 2439.3 | 20.5 | 5.4 | 8.0 | 0.988032 | 0.009383 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3 | 2102.5 | 1795.2 | 301.9 | 5.4 | 77.0 | 0.84729 | 0.149843 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3_perm | 2102.5 | 1795.2 | 301.9 | 5.4 | 77.0 | 0.84729 | 0.149843 |
| `azure_code.csv` | 0.85 | shortest | default | coarse3_shuffle | 2693.0 | 2373.5 | 314.1 | 5.4 | 77.1 | 0.868751 | 0.128809 |
| `azure_code.csv` | 0.85 | shortest | default | flat | 2512.6 | 2394.9 | 112.3 | 5.4 | 29.1 | 0.948673 | 0.048829 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3 | 5223.2 | 5073.5 | 144.1 | 5.6 | 24.0 | 0.968707 | 0.030019 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 5223.2 | 5073.5 | 144.1 | 5.6 | 24.0 | 0.968707 | 0.030019 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | coarse3_shuffle | 6363.1 | 6203.3 | 154.2 | 5.6 | 24.0 | 0.972835 | 0.026082 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | flat | 6370.1 | 6330.3 | 34.2 | 5.6 | 8.0 | 0.992769 | 0.006147 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3 | 5320.1 | 4639.8 | 674.7 | 5.6 | 77.0 | 0.865658 | 0.133095 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3_perm | 5320.1 | 4639.8 | 674.7 | 5.6 | 77.0 | 0.865658 | 0.133095 |
| `azure_code.csv` | 1.0 | hrrn | default | coarse3_shuffle | 6447.3 | 5698.6 | 743.1 | 5.6 | 77.1 | 0.876142 | 0.122778 |
| `azure_code.csv` | 1.0 | hrrn | default | flat | 6320.7 | 6107.6 | 207.5 | 5.6 | 29.1 | 0.962227 | 0.036685 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3 | 4147.5 | 4050.9 | 91.0 | 5.6 | 24.0 | 0.973774 | 0.024661 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3_perm | 4147.5 | 4050.9 | 91.0 | 5.6 | 24.0 | 0.973774 | 0.024661 |
| `azure_code.csv` | 1.0 | shortest | b1024 | coarse3_shuffle | 5614.4 | 5446.0 | 162.8 | 5.6 | 24.0 | 0.967985 | 0.030855 |
| `azure_code.csv` | 1.0 | shortest | b1024 | flat | 5591.6 | 5559.9 | 26.1 | 5.6 | 8.0 | 0.993435 | 0.005381 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3 | 4450.0 | 3967.5 | 476.9 | 5.6 | 77.0 | 0.88515 | 0.113426 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3_perm | 4450.0 | 3967.5 | 476.9 | 5.6 | 77.0 | 0.88515 | 0.113426 |
| `azure_code.csv` | 1.0 | shortest | default | coarse3_shuffle | 6636.9 | 5952.1 | 679.2 | 5.6 | 77.1 | 0.88275 | 0.116168 |
| `azure_code.csv` | 1.0 | shortest | default | flat | 6083.6 | 5865.9 | 212.1 | 5.6 | 29.1 | 0.961415 | 0.037484 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3 | 28718.1 | 28228.3 | 483.2 | 6.6 | 24.0 | 0.983109 | 0.016658 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 28718.1 | 28228.3 | 483.2 | 6.6 | 24.0 | 0.983109 | 0.016658 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | coarse3_shuffle | 37428.7 | 36745.5 | 676.6 | 6.6 | 24.0 | 0.981868 | 0.017954 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | flat | 37486.5 | 37391.8 | 88.1 | 6.6 | 8.0 | 0.997511 | 0.002311 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3 | 29694.4 | 26834.9 | 2852.9 | 6.6 | 77.0 | 0.903851 | 0.095924 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3_perm | 29694.4 | 26834.9 | 2852.9 | 6.6 | 77.0 | 0.903851 | 0.095924 |
| `azure_code.csv` | 1.5 | hrrn | default | coarse3_shuffle | 37242.5 | 33565.4 | 3670.5 | 6.6 | 77.1 | 0.90127 | 0.098551 |
| `azure_code.csv` | 1.5 | hrrn | default | flat | 37363.7 | 36582.1 | 775.0 | 6.6 | 29.1 | 0.979039 | 0.020782 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3 | 21865.3 | 21690.8 | 167.9 | 6.6 | 24.0 | 0.991896 | 0.007799 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3_perm | 21865.3 | 21690.8 | 167.9 | 6.6 | 24.0 | 0.991896 | 0.007799 |
| `azure_code.csv` | 1.5 | shortest | b1024 | coarse3_shuffle | 36517.7 | 35719.0 | 792.1 | 6.6 | 24.0 | 0.977768 | 0.022049 |
| `azure_code.csv` | 1.5 | shortest | b1024 | flat | 35748.3 | 35624.8 | 116.9 | 6.6 | 8.0 | 0.996449 | 0.003361 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3 | 22325.4 | 20987.0 | 1331.8 | 6.6 | 77.0 | 0.943187 | 0.056514 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3_perm | 22325.4 | 20987.0 | 1331.8 | 6.6 | 77.0 | 0.943187 | 0.056514 |
| `azure_code.csv` | 1.5 | shortest | default | coarse3_shuffle | 36860.5 | 32833.9 | 4020.0 | 6.6 | 77.1 | 0.893274 | 0.106543 |
| `azure_code.csv` | 1.5 | shortest | default | flat | 36984.3 | 35841.5 | 1136.2 | 6.6 | 29.1 | 0.969609 | 0.030209 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3 | 1234.4 | 1197.0 | 32.8 | 4.6 | 13.5 | 0.969736 | 0.026458 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3_perm | 1234.4 | 1197.0 | 32.8 | 4.6 | 13.5 | 0.969736 | 0.026458 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | coarse3_shuffle | 1249.9 | 1206.6 | 38.7 | 4.6 | 16.0 | 0.965535 | 0.030696 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | flat | 1247.2 | 1230.2 | 12.4 | 4.6 | 6.1 | 0.98621 | 0.010014 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3 | 1237.2 | 1144.4 | 88.2 | 4.6 | 35.8 | 0.92543 | 0.070772 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3_perm | 1237.2 | 1144.4 | 88.2 | 4.6 | 35.8 | 0.92543 | 0.070772 |
| `azure_conv.csv` | 0.65 | hrrn | default | coarse3_shuffle | 1240.9 | 1125.6 | 110.7 | 4.6 | 45.9 | 0.907386 | 0.088825 |
| `azure_conv.csv` | 0.65 | hrrn | default | flat | 1242.6 | 1191.6 | 46.4 | 4.6 | 18.5 | 0.959289 | 0.036925 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3 | 1217.2 | 1181.7 | 30.9 | 4.6 | 13.5 | 0.970725 | 0.025425 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3_perm | 1217.2 | 1181.7 | 30.9 | 4.6 | 13.5 | 0.970725 | 0.025425 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | coarse3_shuffle | 1234.6 | 1194.4 | 35.6 | 4.6 | 16.0 | 0.967467 | 0.028718 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | flat | 1230.8 | 1214.3 | 11.9 | 4.6 | 6.1 | 0.986366 | 0.009817 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3 | 1216.0 | 1128.4 | 83.0 | 4.6 | 35.8 | 0.928041 | 0.068102 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3_perm | 1216.0 | 1128.4 | 83.0 | 4.6 | 35.8 | 0.928041 | 0.068102 |
| `azure_conv.csv` | 0.65 | shortest | default | coarse3_shuffle | 1227.9 | 1118.3 | 105.0 | 4.6 | 45.9 | 0.910711 | 0.085476 |
| `azure_conv.csv` | 0.65 | shortest | default | flat | 1224.6 | 1178.2 | 41.8 | 4.6 | 18.5 | 0.962234 | 0.033939 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3 | 2014.0 | 1965.1 | 43.3 | 5.6 | 13.5 | 0.975164 | 0.021804 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3_perm | 2014.0 | 1965.1 | 43.3 | 5.6 | 13.5 | 0.975164 | 0.021804 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | coarse3_shuffle | 2160.7 | 2102.4 | 52.7 | 5.6 | 16.0 | 0.973108 | 0.024046 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | flat | 2164.7 | 2142.0 | 17.1 | 5.6 | 6.1 | 0.988952 | 0.008204 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3 | 2006.3 | 1873.3 | 127.4 | 5.6 | 35.8 | 0.934272 | 0.062669 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3_perm | 2006.3 | 1873.3 | 127.4 | 5.6 | 35.8 | 0.934272 | 0.062669 |
| `azure_conv.csv` | 0.85 | hrrn | default | coarse3_shuffle | 2065.9 | 1894.0 | 166.3 | 5.6 | 45.9 | 0.917009 | 0.080019 |
| `azure_conv.csv` | 0.85 | hrrn | default | flat | 2065.5 | 1994.2 | 65.7 | 5.6 | 18.5 | 0.965676 | 0.031344 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3 | 1886.4 | 1842.1 | 38.7 | 5.6 | 13.5 | 0.975745 | 0.021063 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3_perm | 1886.4 | 1842.1 | 38.7 | 5.6 | 13.5 | 0.975745 | 0.021063 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | coarse3_shuffle | 2016.8 | 1966.6 | 44.6 | 5.6 | 16.0 | 0.974655 | 0.022353 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | flat | 1991.3 | 1970.2 | 15.5 | 5.6 | 6.1 | 0.9891 | 0.007861 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3 | 1889.4 | 1775.9 | 107.9 | 5.6 | 35.8 | 0.939124 | 0.057681 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3_perm | 1889.4 | 1775.9 | 107.9 | 5.6 | 35.8 | 0.939124 | 0.057681 |
| `azure_conv.csv` | 0.85 | shortest | default | coarse3_shuffle | 1931.6 | 1791.2 | 134.8 | 5.6 | 45.9 | 0.926536 | 0.070324 |
| `azure_conv.csv` | 0.85 | shortest | default | flat | 1916.2 | 1857.8 | 52.8 | 5.6 | 18.5 | 0.969072 | 0.027778 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3 | 5063.8 | 4986.8 | 71.4 | 5.6 | 13.5 | 0.982341 | 0.016164 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3_perm | 5063.8 | 4986.8 | 71.4 | 5.6 | 13.5 | 0.982341 | 0.016164 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | coarse3_shuffle | 5847.0 | 5752.2 | 89.2 | 5.6 | 16.0 | 0.981485 | 0.01718 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | flat | 5843.8 | 5808.0 | 30.2 | 5.6 | 6.1 | 0.992354 | 0.006305 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3 | 5082.8 | 4823.2 | 254.0 | 5.6 | 35.8 | 0.946604 | 0.051906 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3_perm | 5082.8 | 4823.2 | 254.0 | 5.6 | 35.8 | 0.946604 | 0.051906 |
| `azure_conv.csv` | 1.0 | hrrn | default | coarse3_shuffle | 5353.3 | 4997.6 | 350.1 | 5.6 | 45.9 | 0.930515 | 0.068049 |
| `azure_conv.csv` | 1.0 | hrrn | default | flat | 5330.4 | 5201.9 | 122.9 | 5.6 | 18.5 | 0.973706 | 0.024852 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3 | 4271.0 | 4212.2 | 53.2 | 5.6 | 13.5 | 0.983933 | 0.014378 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3_perm | 4271.0 | 4212.2 | 53.2 | 5.6 | 13.5 | 0.983933 | 0.014378 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | coarse3_shuffle | 5017.8 | 4950.6 | 61.6 | 5.6 | 16.0 | 0.984397 | 0.014103 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | flat | 4877.4 | 4849.0 | 22.8 | 5.6 | 6.1 | 0.992625 | 0.005841 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3 | 4274.3 | 4123.9 | 144.8 | 5.6 | 35.8 | 0.959841 | 0.038461 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3_perm | 4274.3 | 4123.9 | 144.8 | 5.6 | 35.8 | 0.959841 | 0.038461 |
| `azure_conv.csv` | 1.0 | shortest | default | coarse3_shuffle | 4665.0 | 4476.9 | 182.5 | 5.6 | 45.9 | 0.952159 | 0.04622 |
| `azure_conv.csv` | 1.0 | shortest | default | flat | 4476.4 | 4393.5 | 77.3 | 5.6 | 18.5 | 0.978789 | 0.019567 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3 | 29132.4 | 28899.8 | 226.2 | 6.4 | 13.5 | 0.991998 | 0.007776 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3_perm | 29132.4 | 28899.8 | 226.2 | 6.4 | 13.5 | 0.991998 | 0.007776 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | coarse3_shuffle | 35776.0 | 35463.4 | 306.2 | 6.4 | 16.0 | 0.991192 | 0.008624 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | flat | 35705.4 | 35592.8 | 106.2 | 6.4 | 6.1 | 0.99685 | 0.002966 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3 | 29287.1 | 28331.6 | 949.1 | 6.4 | 35.8 | 0.967418 | 0.032357 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3_perm | 29287.1 | 28331.6 | 949.1 | 6.4 | 35.8 | 0.967418 | 0.032357 |
| `azure_conv.csv` | 1.5 | hrrn | default | coarse3_shuffle | 31773.4 | 30401.6 | 1365.4 | 6.4 | 45.9 | 0.957218 | 0.042573 |
| `azure_conv.csv` | 1.5 | hrrn | default | flat | 31482.2 | 31020.4 | 455.4 | 6.4 | 18.5 | 0.985308 | 0.014481 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3 | 22814.1 | 22701.0 | 106.7 | 6.4 | 13.5 | 0.995046 | 0.004666 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3_perm | 22814.1 | 22701.0 | 106.7 | 6.4 | 13.5 | 0.995046 | 0.004666 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | coarse3_shuffle | 28998.4 | 28819.0 | 173.0 | 6.4 | 16.0 | 0.993986 | 0.005789 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | flat | 27876.9 | 27801.0 | 69.5 | 6.4 | 6.1 | 0.997322 | 0.002442 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3 | 22837.0 | 22601.1 | 229.5 | 6.4 | 35.8 | 0.989558 | 0.010154 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3_perm | 22837.0 | 22601.1 | 229.5 | 6.4 | 35.8 | 0.989558 | 0.010154 |
| `azure_conv.csv` | 1.5 | shortest | default | coarse3_shuffle | 24856.0 | 24553.8 | 295.8 | 6.4 | 45.9 | 0.987971 | 0.011764 |
| `azure_conv.csv` | 1.5 | shortest | default | flat | 24683.9 | 24548.5 | 129.0 | 6.4 | 18.5 | 0.994584 | 0.005152 |

## 七、局限

- E16b 是**事后探索**：设计在看到 E16 结果之后，全部假设为探索性，不能加强任何验证性结论。
- `coarse3_shuffle` 破坏的是**划分**（哪些请求共享同一个键），不是标签噪声：声明值多重集与`coarse3` 逐位相同、键空间相同，因此它是“同键空间、无信息”的对照，不是“标签噪声”的对照（后者由 E14 的 `tiered_noisy_*` 衡量）。
- `coarse3_shuffle` 按构造仍有约三成请求碰巧拿到与 `coarse3` 相同的声明值；该比例等于边际期望（见校验小节），因此声明值与真实档位**统计独立**，但它不是“0% 正确标签”。
- 置换按 (trace, seed) 抽取、与 ρ 无关，因此同一条 trace 的 4 个 ρ 共享同一个打乱映射；跨 ρ 的比较不是独立样本。
- `coarse3` 的 caps 来自实验 trace 自身的输出三分位，是**构造**而不是可部署设计；本实验不把 `coarse3` / `coarse3_shuffle` 写成生产建议。
- `b1024` 臂只改 `token_bucket`（窗口固定 32），因为 E18 测得窗口方向的份额极差只有 0.014375；结论不能外推到“任何降低碎片化的手段”。
- 所有份额都是相对 `fifo` 的响应时间比，oracle 差距很小的格（见 `oracle_gap` 列）上 share 的分母很小、噪声放大；逐种子中位数与 `seeds_better_than_flat` 一并给出。
- 本实验是离线虚拟时间模拟：没有真实端点、没有网络抖动、没有限流。
