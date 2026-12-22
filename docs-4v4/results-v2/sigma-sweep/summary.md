# E17 服务时间噪声强度 σ 的敏感性：实现损失里有多少是不可约的

预注册：`docs-4v4/results-v2/PREREG_v2.md` §E17（写于实现之前、运行之前）。
口径：场景除 σ 外与 E14/E15/E16/E18 完全相同；σ 只在本模块内部参数化，不改 `trace_replay.py`；纯虚拟时间、确定性。

## 一、设计

- σ 集合：`[0.0, 0.05, 0.15, 0.3]`（`0.15` 为现状，必须逐位复现 E14/E15）。
- 场景：80 个（2 条 trace × ρ∈[0.65, 0.85, 1.0, 1.5] × 10 种子），每场景 500 请求、capacity 4；每个 σ 各 80 个。
- 模式（2）：`flat`、`tiered`；臂（3）：`default`（duration）；`b1024`（duration）；`analytic`（analytic）。
- 运行数：4480 = 80 场景 × 4 σ × （2 参照 + 3 臂 × 2 模式 × 2 策略）。

## 二、校验（不通过即中止）

| 1 σ=0.15 逐位复现 `make_scenario` | True | fields=40000 mismatches=0 |
| 2 抽样与到达过程跨 σ 相同 | True | pair_mismatches=0 arrival×rate max_abs_diff=1.251e-12 |
| 3 噪声匹配（log(service/base)/σ 跨 σ 一致；σ=0 时 service==base） | True | z max_abs_diff=6.217e-15 zero_mismatches=0 |
| 4 档位无关性（每个 σ 内 fifo/oracle 在 flat 与 tiered 下逐位相同） | True | comparisons=640 mismatches=0 |
| 5 与 E14 逐位一致（σ=0.15 的 default 臂 + 参照行） | True | rows=480 values=10880 missing=0 mismatched=0 max_abs_diff=0.000e+00 |
| 6 与 E15 逐位一致（σ=0.15 的 analytic 臂 tiered 行 vs `tiered_analytic`） | True | rows=160 values=3680 missing=0 mismatched=0 max_abs_diff=0.000e+00 |
| 7 σ=0 解析臂自洽性（软校验；判定只对 shortest 格，max |S_ana(0)−1| ≤ 0.01） | True | shortest cells=8 max_dev=0.000e+00 worst=None；hrrn（只报告）cells=8 max_dev=3.733e-01 worst=['azure_conv.csv', 1.0, 'hrrn'] |
| 8 配置数与运行数（以运行时为准） | True | sigmas=4 arms=3 modes=2 runs=4480 rows_written=4480 |

## 三、份额明细（share = (flat − tiered)/(flat − oracle)；判定用未舍入值）

| trace | ρ | policy | arm | σ | flat_ratio | mode_ratio | oracle_ratio | oracle_gap | share | share_seed_median | seeds_better_than_flat |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | default | 0.0 | 0.9948 | 0.9648 | 0.9457 | 0.0491 | 0.610331 | 0.733382 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.0 | 0.9898 | 0.9517 | 0.9457 | 0.0441 | 0.864291 | 0.899206 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.0 | 0.9755 | 0.9457 | 0.9457 | 0.0298 | 1.0 | 1.0 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | default | 0.05 | 0.9961 | 0.9641 | 0.9482 | 0.0479 | 0.667852 | 0.754148 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.05 | 0.9888 | 0.9554 | 0.9482 | 0.0406 | 0.820925 | 0.905556 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.05 | 0.9794 | 0.949 | 0.9482 | 0.0312 | 0.974521 | 0.998925 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | default | 0.15 | 0.9952 | 0.9676 | 0.9477 | 0.0475 | 0.580525 | 0.61422 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.15 | 0.9925 | 0.9594 | 0.9477 | 0.0449 | 0.738031 | 0.838889 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.15 | 0.9836 | 0.9525 | 0.9477 | 0.036 | 0.866269 | 0.949359 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | default | 0.3 | 0.9902 | 0.9633 | 0.9469 | 0.0433 | 0.621054 | 0.58872 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.3 | 0.9911 | 0.9608 | 0.9469 | 0.0442 | 0.685128 | 0.599512 | 10/10 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.3 | 0.9811 | 0.9535 | 0.9469 | 0.0342 | 0.808606 | 0.728311 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.0 | 0.9971 | 0.9804 | 0.9457 | 0.0514 | 0.324978 | 0.333494 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.0 | 0.9966 | 0.973 | 0.9457 | 0.0509 | 0.462571 | 0.457418 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.0 | 0.9996 | 0.9645 | 0.9457 | 0.0539 | 0.65132 | 0.605967 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.05 | 0.9969 | 0.981 | 0.9482 | 0.0487 | 0.325338 | 0.342509 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.05 | 0.9972 | 0.9736 | 0.9482 | 0.049 | 0.480015 | 0.419388 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.05 | 0.9997 | 0.9658 | 0.9482 | 0.0515 | 0.657253 | 0.5946 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.15 | 0.9957 | 0.9811 | 0.9477 | 0.048 | 0.304586 | 0.313681 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.15 | 0.9982 | 0.9748 | 0.9477 | 0.0505 | 0.463959 | 0.42384 | 9/10 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.15 | 0.9995 | 0.9669 | 0.9477 | 0.0518 | 0.629634 | 0.528922 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.3 | 0.996 | 0.9786 | 0.9469 | 0.0491 | 0.353625 | 0.303411 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.3 | 0.9991 | 0.9735 | 0.9469 | 0.0522 | 0.490686 | 0.328947 | 10/10 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.3 | 0.9997 | 0.9663 | 0.9469 | 0.0528 | 0.632913 | 0.558693 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | default | 0.0 | 0.9558 | 0.8369 | 0.7623 | 0.1936 | 0.614392 | 0.572503 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.0 | 0.9256 | 0.8067 | 0.7623 | 0.1634 | 0.727778 | 0.750241 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.0 | 0.8948 | 0.7623 | 0.7623 | 0.1326 | 1.0 | 1.0 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | default | 0.05 | 0.9431 | 0.8366 | 0.7632 | 0.1799 | 0.592198 | 0.635208 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.05 | 0.9296 | 0.8056 | 0.7632 | 0.1663 | 0.745103 | 0.800731 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.05 | 0.9004 | 0.764 | 0.7632 | 0.1372 | 0.994235 | 1.0 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | default | 0.15 | 0.9459 | 0.842 | 0.7639 | 0.182 | 0.5708 | 0.580744 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.15 | 0.9309 | 0.8065 | 0.7639 | 0.167 | 0.745061 | 0.79964 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.15 | 0.9026 | 0.7695 | 0.7639 | 0.1387 | 0.959745 | 0.964962 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | default | 0.3 | 0.9495 | 0.8513 | 0.7578 | 0.1917 | 0.51241 | 0.536953 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.3 | 0.9409 | 0.8143 | 0.7578 | 0.1831 | 0.691577 | 0.7422 | 10/10 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.3 | 0.9131 | 0.7707 | 0.7578 | 0.1553 | 0.917171 | 0.906094 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.0 | 0.9802 | 0.9214 | 0.7623 | 0.2179 | 0.269584 | 0.299276 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.0 | 0.986 | 0.8872 | 0.7623 | 0.2237 | 0.441528 | 0.487324 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.0 | 0.9991 | 0.8406 | 0.7623 | 0.2368 | 0.669067 | 0.646093 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.05 | 0.9813 | 0.9211 | 0.7632 | 0.2181 | 0.275804 | 0.301576 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.05 | 0.9854 | 0.891 | 0.7632 | 0.2222 | 0.425154 | 0.479046 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.05 | 0.9991 | 0.8393 | 0.7632 | 0.2359 | 0.677505 | 0.658056 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.15 | 0.9856 | 0.92 | 0.7639 | 0.2217 | 0.295668 | 0.313779 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.15 | 0.9889 | 0.891 | 0.7639 | 0.2251 | 0.43516 | 0.443458 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.15 | 0.9993 | 0.8411 | 0.7639 | 0.2355 | 0.671965 | 0.617891 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.3 | 0.9835 | 0.9176 | 0.7578 | 0.2257 | 0.29191 | 0.268042 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.3 | 0.9882 | 0.8889 | 0.7578 | 0.2304 | 0.431002 | 0.479158 | 10/10 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.3 | 0.9989 | 0.8442 | 0.7578 | 0.2411 | 0.641748 | 0.624727 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | default | 0.0 | 0.9451 | 0.6965 | 0.546 | 0.3991 | 0.623017 | 0.609995 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.0 | 0.8586 | 0.6319 | 0.546 | 0.3126 | 0.725243 | 0.788043 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.0 | 0.8026 | 0.546 | 0.546 | 0.2565 | 1.0 | 1.0 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | default | 0.05 | 0.9499 | 0.7 | 0.5285 | 0.4214 | 0.59311 | 0.621676 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.05 | 0.8551 | 0.6412 | 0.5285 | 0.3266 | 0.655046 | 0.757045 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.05 | 0.8135 | 0.5333 | 0.5285 | 0.285 | 0.983236 | 0.9868 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | default | 0.15 | 0.9453 | 0.7068 | 0.5362 | 0.4091 | 0.582975 | 0.63398 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.15 | 0.881 | 0.6366 | 0.5362 | 0.3447 | 0.708891 | 0.782747 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.15 | 0.8015 | 0.5399 | 0.5362 | 0.2652 | 0.986128 | 0.984022 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | default | 0.3 | 0.9512 | 0.7167 | 0.5239 | 0.4272 | 0.548769 | 0.573793 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.3 | 0.8712 | 0.6444 | 0.5239 | 0.3473 | 0.653144 | 0.678158 | 10/10 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.3 | 0.8067 | 0.5534 | 0.5239 | 0.2827 | 0.895838 | 0.900569 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.0 | 0.9671 | 0.8402 | 0.546 | 0.4211 | 0.301373 | 0.308872 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.0 | 0.9696 | 0.7972 | 0.546 | 0.4236 | 0.406917 | 0.43084 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.0 | 0.9981 | 0.6593 | 0.546 | 0.452 | 0.749398 | 0.721298 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.05 | 0.9644 | 0.8408 | 0.5285 | 0.4359 | 0.283496 | 0.305804 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.05 | 0.9714 | 0.7983 | 0.5285 | 0.4429 | 0.390846 | 0.443475 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.05 | 0.9982 | 0.6618 | 0.5285 | 0.4697 | 0.716277 | 0.700752 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.15 | 0.9645 | 0.8384 | 0.5362 | 0.4283 | 0.29447 | 0.307667 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.15 | 0.9708 | 0.7962 | 0.5362 | 0.4346 | 0.401795 | 0.42662 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.15 | 0.9983 | 0.6739 | 0.5362 | 0.4621 | 0.70213 | 0.670665 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.3 | 0.9655 | 0.8409 | 0.5239 | 0.4415 | 0.282179 | 0.271743 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.3 | 0.9711 | 0.7968 | 0.5239 | 0.4472 | 0.389892 | 0.400519 | 10/10 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.3 | 0.9983 | 0.6707 | 0.5239 | 0.4744 | 0.690558 | 0.679504 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | default | 0.0 | 0.9236 | 0.6436 | 0.2839 | 0.6397 | 0.437632 | 0.424045 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.0 | 0.8803 | 0.5626 | 0.2839 | 0.5963 | 0.532683 | 0.518719 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.0 | 0.7545 | 0.2839 | 0.2839 | 0.4706 | 1.0 | 1.0 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | default | 0.05 | 0.9252 | 0.6455 | 0.2833 | 0.642 | 0.435795 | 0.437381 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.05 | 0.8863 | 0.5676 | 0.2833 | 0.603 | 0.528425 | 0.519789 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.05 | 0.7556 | 0.2844 | 0.2833 | 0.4723 | 0.997665 | 0.997724 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | default | 0.15 | 0.9419 | 0.6524 | 0.2811 | 0.6608 | 0.43807 | 0.448857 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.15 | 0.8945 | 0.5739 | 0.2811 | 0.6134 | 0.522725 | 0.518009 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.15 | 0.7574 | 0.2856 | 0.2811 | 0.4763 | 0.990544 | 0.990783 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | default | 0.3 | 0.9347 | 0.677 | 0.2709 | 0.6638 | 0.388196 | 0.371914 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.3 | 0.8436 | 0.5902 | 0.2709 | 0.5727 | 0.442543 | 0.452353 | 10/10 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.3 | 0.7523 | 0.2904 | 0.2709 | 0.4814 | 0.959453 | 0.966079 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.0 | 0.9464 | 0.7559 | 0.2839 | 0.6625 | 0.287497 | 0.287871 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.0 | 0.9467 | 0.683 | 0.2839 | 0.6628 | 0.397841 | 0.396988 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.0 | 0.9974 | 0.443 | 0.2839 | 0.7135 | 0.777107 | 0.778452 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.05 | 0.9439 | 0.7559 | 0.2833 | 0.6606 | 0.284545 | 0.290327 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.05 | 0.9498 | 0.6823 | 0.2833 | 0.6665 | 0.401371 | 0.395335 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.05 | 0.9975 | 0.4418 | 0.2833 | 0.7142 | 0.778004 | 0.781402 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.15 | 0.9463 | 0.7536 | 0.2811 | 0.6652 | 0.28976 | 0.295223 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.15 | 0.95 | 0.6837 | 0.2811 | 0.6689 | 0.398088 | 0.394237 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.15 | 0.9976 | 0.4406 | 0.2811 | 0.7165 | 0.777375 | 0.777184 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.3 | 0.946 | 0.758 | 0.2709 | 0.6751 | 0.278411 | 0.27909 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.3 | 0.9499 | 0.6881 | 0.2709 | 0.679 | 0.385551 | 0.377437 | 10/10 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.3 | 0.9974 | 0.4412 | 0.2709 | 0.7265 | 0.765589 | 0.777355 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.0 | 0.9634 | 0.9579 | 0.9556 | 0.0078 | 0.710767 | 0.553823 | 7/10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.0 | 0.968 | 0.9573 | 0.9556 | 0.0123 | 0.864935 | 0.856205 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.0 | 1.0106 | 0.9556 | 0.9556 | 0.055 | 1.0 | 1.0 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.05 | 0.9642 | 0.9587 | 0.9556 | 0.0086 | 0.641283 | 0.444118 | 9/10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.05 | 0.9693 | 0.9579 | 0.9556 | 0.0137 | 0.830704 | 0.773464 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.05 | 1.01 | 0.9551 | 0.9556 | 0.0545 | 1.008092 | 0.992232 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.15 | 0.9648 | 0.9581 | 0.9537 | 0.0111 | 0.597226 | 0.52518 | 8/10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.15 | 0.9698 | 0.9576 | 0.9537 | 0.0161 | 0.753359 | 0.749668 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.15 | 1.014 | 0.9567 | 0.9537 | 0.0603 | 0.949168 | 0.949702 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.3 | 0.9638 | 0.9568 | 0.949 | 0.0148 | 0.469481 | 0.320144 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.3 | 0.9706 | 0.9556 | 0.949 | 0.0216 | 0.693427 | 0.601406 | 10/10 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.3 | 1.0151 | 0.9547 | 0.949 | 0.0661 | 0.913294 | 0.916503 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.0 | 0.9774 | 0.973 | 0.9556 | 0.0218 | 0.204817 | 0.177488 | 8/10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.0 | 0.9824 | 0.9719 | 0.9556 | 0.0268 | 0.391077 | 0.403802 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.0 | 1.0001 | 0.9715 | 0.9556 | 0.0444 | 0.642463 | 0.640221 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.05 | 0.9784 | 0.9734 | 0.9556 | 0.0228 | 0.216464 | 0.217115 | 9/10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.05 | 0.9824 | 0.9713 | 0.9556 | 0.0268 | 0.413096 | 0.371597 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.05 | 1.0 | 0.97 | 0.9556 | 0.0445 | 0.675081 | 0.632125 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.15 | 0.9774 | 0.9724 | 0.9537 | 0.0238 | 0.21328 | 0.180843 | 9/10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.15 | 0.9823 | 0.9711 | 0.9537 | 0.0286 | 0.391807 | 0.411871 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.15 | 1.0 | 0.9708 | 0.9537 | 0.0463 | 0.630655 | 0.643298 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.3 | 0.9772 | 0.9723 | 0.949 | 0.0282 | 0.173609 | 0.137149 | 7/10 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.3 | 0.9815 | 0.9704 | 0.949 | 0.0325 | 0.340647 | 0.382316 | 10/10 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.3 | 1.0 | 0.9696 | 0.949 | 0.051 | 0.595905 | 0.613465 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.0 | 0.8787 | 0.856 | 0.8449 | 0.0338 | 0.673288 | 0.59362 | 9/10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.0 | 0.8988 | 0.8528 | 0.8449 | 0.0538 | 0.854147 | 0.868846 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.0 | 1.0748 | 0.8449 | 0.8449 | 0.2299 | 1.0 | 1.0 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.05 | 0.8779 | 0.8586 | 0.8434 | 0.0345 | 0.561057 | 0.483152 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.05 | 0.8982 | 0.8539 | 0.8434 | 0.0548 | 0.808567 | 0.772055 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.05 | 1.0764 | 0.8471 | 0.8434 | 0.233 | 0.984047 | 0.986049 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.15 | 0.873 | 0.8532 | 0.8354 | 0.0376 | 0.525321 | 0.42372 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.15 | 0.8996 | 0.8539 | 0.8354 | 0.0642 | 0.712171 | 0.663533 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.15 | 1.0911 | 0.8418 | 0.8354 | 0.2557 | 0.975025 | 0.968043 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.3 | 0.8678 | 0.8473 | 0.8103 | 0.0575 | 0.356335 | 0.322874 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.3 | 0.8962 | 0.8429 | 0.8103 | 0.086 | 0.620097 | 0.594527 | 10/10 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.3 | 1.1017 | 0.8333 | 0.8103 | 0.2915 | 0.921031 | 0.92432 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.0 | 0.9221 | 0.9041 | 0.8449 | 0.0772 | 0.233531 | 0.196425 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.0 | 0.9495 | 0.9009 | 0.8449 | 0.1046 | 0.464711 | 0.486225 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.0 | 1.0 | 0.8956 | 0.8449 | 0.1551 | 0.673063 | 0.680922 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.05 | 0.92 | 0.9063 | 0.8434 | 0.0766 | 0.178989 | 0.174465 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.05 | 0.9495 | 0.9024 | 0.8434 | 0.1061 | 0.443691 | 0.447658 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.05 | 0.9999 | 0.8956 | 0.8434 | 0.1565 | 0.666797 | 0.669903 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.15 | 0.918 | 0.9013 | 0.8354 | 0.0826 | 0.202053 | 0.204219 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.15 | 0.9504 | 0.8996 | 0.8354 | 0.115 | 0.441027 | 0.454243 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.15 | 1.0001 | 0.8951 | 0.8354 | 0.1648 | 0.637266 | 0.645697 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.3 | 0.9141 | 0.8966 | 0.8103 | 0.1039 | 0.168521 | 0.154762 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.3 | 0.9473 | 0.8936 | 0.8103 | 0.137 | 0.392034 | 0.399399 | 10/10 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.3 | 1.0005 | 0.8903 | 0.8103 | 0.1902 | 0.579424 | 0.580543 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.0 | 0.737 | 0.6795 | 0.6553 | 0.0817 | 0.703822 | 0.675629 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.0 | 0.784 | 0.6771 | 0.6553 | 0.1287 | 0.830813 | 0.828968 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.0 | 1.3088 | 0.6553 | 0.6553 | 0.6534 | 1.0 | 1.0 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.05 | 0.7367 | 0.679 | 0.6531 | 0.0836 | 0.690178 | 0.673136 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.05 | 0.7849 | 0.6759 | 0.6531 | 0.1318 | 0.826901 | 0.826517 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.05 | 1.308 | 0.6547 | 0.6531 | 0.6549 | 0.99754 | 0.997792 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.15 | 0.7378 | 0.6824 | 0.643 | 0.0948 | 0.584838 | 0.583476 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.15 | 0.7853 | 0.6783 | 0.643 | 0.1423 | 0.751999 | 0.710593 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.15 | 1.3084 | 0.6569 | 0.643 | 0.6654 | 0.979131 | 0.97712 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.3 | 0.7269 | 0.6787 | 0.6063 | 0.1206 | 0.399318 | 0.379926 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.3 | 0.7849 | 0.6807 | 0.6063 | 0.1786 | 0.583311 | 0.588671 | 10/10 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.3 | 1.3211 | 0.6548 | 0.6063 | 0.7148 | 0.932154 | 0.935041 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.0 | 0.8341 | 0.8025 | 0.6553 | 0.1788 | 0.177095 | 0.189978 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.0 | 0.897 | 0.7935 | 0.6553 | 0.2416 | 0.428264 | 0.434556 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.0 | 1.0 | 0.784 | 0.6553 | 0.3446 | 0.626671 | 0.622728 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.05 | 0.8352 | 0.8014 | 0.6531 | 0.1821 | 0.185916 | 0.17262 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.05 | 0.8984 | 0.7947 | 0.6531 | 0.2453 | 0.422691 | 0.420786 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.05 | 1.0004 | 0.786 | 0.6531 | 0.3473 | 0.617377 | 0.616507 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.15 | 0.8363 | 0.801 | 0.643 | 0.1933 | 0.182511 | 0.186851 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.15 | 0.8996 | 0.7948 | 0.643 | 0.2566 | 0.408339 | 0.413158 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.15 | 1.0002 | 0.7882 | 0.643 | 0.3572 | 0.593687 | 0.601202 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.3 | 0.8321 | 0.7988 | 0.6063 | 0.2259 | 0.147551 | 0.144702 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.3 | 0.8984 | 0.7911 | 0.6063 | 0.2921 | 0.367121 | 0.365235 | 10/10 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.3 | 1.0005 | 0.7847 | 0.6063 | 0.3942 | 0.547363 | 0.544954 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.0 | 0.5916 | 0.5233 | 0.4902 | 0.1014 | 0.673486 | 0.639333 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.0 | 0.6618 | 0.5228 | 0.4902 | 0.1716 | 0.810128 | 0.811733 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.0 | 1.1415 | 0.4902 | 0.4902 | 0.6513 | 1.0 | 1.0 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.05 | 0.5911 | 0.5226 | 0.4838 | 0.1073 | 0.638151 | 0.610878 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.05 | 0.6618 | 0.522 | 0.4838 | 0.178 | 0.785253 | 0.786752 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.05 | 1.1432 | 0.4899 | 0.4838 | 0.6594 | 0.990771 | 0.99077 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.15 | 0.586 | 0.5213 | 0.4558 | 0.1302 | 0.496563 | 0.494939 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.15 | 0.6617 | 0.5205 | 0.4558 | 0.2059 | 0.685953 | 0.691827 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.15 | 1.1442 | 0.4893 | 0.4558 | 0.6884 | 0.951366 | 0.951626 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.3 | 0.5861 | 0.5181 | 0.4057 | 0.1804 | 0.377 | 0.360969 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.3 | 0.6605 | 0.5178 | 0.4057 | 0.2548 | 0.560161 | 0.559393 | 10/10 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.3 | 1.1458 | 0.4874 | 0.4057 | 0.7401 | 0.889543 | 0.89092 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.0 | 0.7117 | 0.6541 | 0.4902 | 0.2215 | 0.259894 | 0.249678 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.0 | 0.8198 | 0.647 | 0.4902 | 0.3296 | 0.524296 | 0.522002 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.0 | 1.0003 | 0.6318 | 0.4902 | 0.5102 | 0.72244 | 0.724968 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.05 | 0.7114 | 0.6538 | 0.4838 | 0.2276 | 0.253196 | 0.242795 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.05 | 0.8199 | 0.6467 | 0.4838 | 0.3361 | 0.515429 | 0.5129 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.05 | 1.0004 | 0.631 | 0.4838 | 0.5166 | 0.71509 | 0.715553 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.15 | 0.7103 | 0.6539 | 0.4558 | 0.2545 | 0.221608 | 0.21424 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.15 | 0.8191 | 0.6459 | 0.4558 | 0.3633 | 0.476851 | 0.473012 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.15 | 1.0003 | 0.6299 | 0.4558 | 0.5445 | 0.6802 | 0.678394 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.3 | 0.709 | 0.6522 | 0.4057 | 0.3033 | 0.187341 | 0.184704 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.3 | 0.8191 | 0.6458 | 0.4057 | 0.4134 | 0.419278 | 0.411408 | 10/10 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.3 | 1.0005 | 0.6284 | 0.4057 | 0.5948 | 0.62565 | 0.623331 | 10/10 |

## 四、判定

### H17.1（验证性）

- 命中 3/16 格，门槛 12/16，**未通过**。
- 只报告的敏感性：shortest 单策略 3/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | L_0.0=0.326341；L_0.05=0.331915；L_0.15=0.325048；L_0.3=0.279288 | False |
| `azure_code.csv` | 0.65 | shortest | L_0.0=0.389669；L_0.05=0.30667；L_0.15=0.285744；L_0.3=0.187552 | False |
| `azure_code.csv` | 0.85 | hrrn | L_0.0=0.399483；L_0.05=0.401701；L_0.15=0.376298；L_0.3=0.349838 | False |
| `azure_code.csv` | 0.85 | shortest | L_0.0=0.385608；L_0.05=0.402037；L_0.15=0.388945；L_0.3=0.404761 | False |
| `azure_code.csv` | 1.0 | hrrn | L_0.0=0.448024；L_0.05=0.432781；L_0.15=0.407659；L_0.3=0.40838 | False |
| `azure_code.csv` | 1.0 | shortest | L_0.0=0.376983；L_0.05=0.390126；L_0.15=0.403153；L_0.3=0.347069 | False |
| `azure_code.csv` | 1.5 | hrrn | L_0.0=0.48961；L_0.05=0.493459；L_0.15=0.487615；L_0.3=0.487178 | False |
| `azure_code.csv` | 1.5 | shortest | L_0.0=0.562368；L_0.05=0.561871；L_0.15=0.552474；L_0.3=0.571257 | False |
| `azure_conv.csv` | 0.65 | hrrn | L_0.0=0.437647；L_0.05=0.458617；L_0.15=0.417374；L_0.3=0.422297 | False |
| `azure_conv.csv` | 0.65 | shortest | L_0.0=0.289233；L_0.05=0.366809；L_0.15=0.351942；L_0.3=0.443813 | False |
| `azure_conv.csv` | 0.85 | hrrn | L_0.0=0.439532；L_0.05=0.487808；L_0.15=0.435213；L_0.3=0.410903 | False |
| `azure_conv.csv` | 0.85 | shortest | L_0.0=0.326712；L_0.05=0.42299；L_0.15=0.449705；L_0.3=0.564696 | True |
| `azure_conv.csv` | 1.0 | hrrn | L_0.0=0.449576；L_0.05=0.43146；L_0.15=0.411175；L_0.3=0.399811 | False |
| `azure_conv.csv` | 1.0 | shortest | L_0.0=0.296178；L_0.05=0.307362；L_0.15=0.394293；L_0.3=0.532836 | True |
| `azure_conv.csv` | 1.5 | hrrn | L_0.0=0.462546；L_0.05=0.461894；L_0.15=0.458592；L_0.3=0.438309 | False |
| `azure_conv.csv` | 1.5 | shortest | L_0.0=0.326514；L_0.05=0.35262；L_0.15=0.454802；L_0.3=0.512543 | True |

### H17.2（验证性）

- 命中 16/16 格，门槛 12/16，**通过**。
- 只报告的敏感性：shortest 单策略 8/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | L_0.0=0.326341 | True |
| `azure_code.csv` | 0.65 | shortest | L_0.0=0.389669 | True |
| `azure_code.csv` | 0.85 | hrrn | L_0.0=0.399483 | True |
| `azure_code.csv` | 0.85 | shortest | L_0.0=0.385608 | True |
| `azure_code.csv` | 1.0 | hrrn | L_0.0=0.448024 | True |
| `azure_code.csv` | 1.0 | shortest | L_0.0=0.376983 | True |
| `azure_code.csv` | 1.5 | hrrn | L_0.0=0.48961 | True |
| `azure_code.csv` | 1.5 | shortest | L_0.0=0.562368 | True |
| `azure_conv.csv` | 0.65 | hrrn | L_0.0=0.437647 | True |
| `azure_conv.csv` | 0.65 | shortest | L_0.0=0.289233 | True |
| `azure_conv.csv` | 0.85 | hrrn | L_0.0=0.439532 | True |
| `azure_conv.csv` | 0.85 | shortest | L_0.0=0.326712 | True |
| `azure_conv.csv` | 1.0 | hrrn | L_0.0=0.449576 | True |
| `azure_conv.csv` | 1.0 | shortest | L_0.0=0.296178 | True |
| `azure_conv.csv` | 1.5 | hrrn | L_0.0=0.462546 | True |
| `azure_conv.csv` | 1.5 | shortest | L_0.0=0.326514 | True |

### H17.3（探索性）

- 命中 15/16 格，门槛 12/16，**通过**。
- 只报告的敏感性：shortest 单策略 8/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | S_ana_0.15=0.629634；S_ana_0.30=0.632913 | False |
| `azure_code.csv` | 0.65 | shortest | S_ana_0.15=0.866269；S_ana_0.30=0.808606 | True |
| `azure_code.csv` | 0.85 | hrrn | S_ana_0.15=0.671965；S_ana_0.30=0.641748 | True |
| `azure_code.csv` | 0.85 | shortest | S_ana_0.15=0.959745；S_ana_0.30=0.917171 | True |
| `azure_code.csv` | 1.0 | hrrn | S_ana_0.15=0.70213；S_ana_0.30=0.690558 | True |
| `azure_code.csv` | 1.0 | shortest | S_ana_0.15=0.986128；S_ana_0.30=0.895838 | True |
| `azure_code.csv` | 1.5 | hrrn | S_ana_0.15=0.777375；S_ana_0.30=0.765589 | True |
| `azure_code.csv` | 1.5 | shortest | S_ana_0.15=0.990544；S_ana_0.30=0.959453 | True |
| `azure_conv.csv` | 0.65 | hrrn | S_ana_0.15=0.630655；S_ana_0.30=0.595905 | True |
| `azure_conv.csv` | 0.65 | shortest | S_ana_0.15=0.949168；S_ana_0.30=0.913294 | True |
| `azure_conv.csv` | 0.85 | hrrn | S_ana_0.15=0.637266；S_ana_0.30=0.579424 | True |
| `azure_conv.csv` | 0.85 | shortest | S_ana_0.15=0.975025；S_ana_0.30=0.921031 | True |
| `azure_conv.csv` | 1.0 | hrrn | S_ana_0.15=0.593687；S_ana_0.30=0.547363 | True |
| `azure_conv.csv` | 1.0 | shortest | S_ana_0.15=0.979131；S_ana_0.30=0.932154 | True |
| `azure_conv.csv` | 1.5 | hrrn | S_ana_0.15=0.6802；S_ana_0.30=0.62565 | True |
| `azure_conv.csv` | 1.5 | shortest | S_ana_0.15=0.951366；S_ana_0.30=0.889543 | True |

### H17.4（探索性）

- 命中 7/16 格，门槛 12/16，**未通过**。
- 只报告的敏感性：shortest 单策略 6/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | G_0.0=0.137593；G_0.30=0.137061 | False |
| `azure_code.csv` | 0.65 | shortest | G_0.0=0.25396；G_0.30=0.064073 | False |
| `azure_code.csv` | 0.85 | hrrn | G_0.0=0.171944；G_0.30=0.139092 | False |
| `azure_code.csv` | 0.85 | shortest | G_0.0=0.113386；G_0.30=0.179167 | True |
| `azure_code.csv` | 1.0 | hrrn | G_0.0=0.105544；G_0.30=0.107713 | True |
| `azure_code.csv` | 1.0 | shortest | G_0.0=0.102227；G_0.30=0.104375 | True |
| `azure_code.csv` | 1.5 | hrrn | G_0.0=0.110343；G_0.30=0.10714 | False |
| `azure_code.csv` | 1.5 | shortest | G_0.0=0.095052；G_0.30=0.054347 | False |
| `azure_conv.csv` | 0.65 | hrrn | G_0.0=0.186261；G_0.30=0.167038 | False |
| `azure_conv.csv` | 0.65 | shortest | G_0.0=0.154168；G_0.30=0.223945 | True |
| `azure_conv.csv` | 0.85 | hrrn | G_0.0=0.23118；G_0.30=0.223513 | False |
| `azure_conv.csv` | 0.85 | shortest | G_0.0=0.180859；G_0.30=0.263762 | True |
| `azure_conv.csv` | 1.0 | hrrn | G_0.0=0.251169；G_0.30=0.21957 | False |
| `azure_conv.csv` | 1.0 | shortest | G_0.0=0.126992；G_0.30=0.183993 | True |
| `azure_conv.csv` | 1.5 | hrrn | G_0.0=0.264402；G_0.30=0.231936 | False |
| `azure_conv.csv` | 1.5 | shortest | G_0.0=0.136642；G_0.30=0.183162 | True |

### H17.5（探索性）

- 命中 0/16 格，门槛 8/16，**未通过**。
- 只报告的敏感性：shortest 单策略 0/8 格（不改变门槛）。

| trace | ρ | policy | 判据量 | hit |
| --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | G_0.0=0.137593 | False |
| `azure_code.csv` | 0.65 | shortest | G_0.0=0.25396 | False |
| `azure_code.csv` | 0.85 | hrrn | G_0.0=0.171944 | False |
| `azure_code.csv` | 0.85 | shortest | G_0.0=0.113386 | False |
| `azure_code.csv` | 1.0 | hrrn | G_0.0=0.105544 | False |
| `azure_code.csv` | 1.0 | shortest | G_0.0=0.102227 | False |
| `azure_code.csv` | 1.5 | hrrn | G_0.0=0.110343 | False |
| `azure_code.csv` | 1.5 | shortest | G_0.0=0.095052 | False |
| `azure_conv.csv` | 0.65 | hrrn | G_0.0=0.186261 | False |
| `azure_conv.csv` | 0.65 | shortest | G_0.0=0.154168 | False |
| `azure_conv.csv` | 0.85 | hrrn | G_0.0=0.23118 | False |
| `azure_conv.csv` | 0.85 | shortest | G_0.0=0.180859 | False |
| `azure_conv.csv` | 1.0 | hrrn | G_0.0=0.251169 | False |
| `azure_conv.csv` | 1.0 | shortest | G_0.0=0.126992 | False |
| `azure_conv.csv` | 1.5 | hrrn | G_0.0=0.264402 | False |
| `azure_conv.csv` | 1.5 | shortest | G_0.0=0.136642 | False |

## 五、预测器质量（只报告）

| trace | ρ | policy | arm | σ | pred_mae_ms | pred_spearman | runs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 0.65 | hrrn | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.0 | 92.712 | 0.6011 | 20 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.05 | 93.429 | 0.5966 | 20 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.15 | 98.766 | 0.5657 | 20 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.3 | 113.763 | 0.4859 | 20 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.0 | 100.1 | 0.5491 | 20 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.05 | 100.924 | 0.5425 | 20 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.15 | 106.663 | 0.5085 | 20 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.3 | 121.97 | 0.4257 | 20 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 0.65 | shortest | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.0 | 92.702 | 0.6014 | 20 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.05 | 93.436 | 0.5966 | 20 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.15 | 98.744 | 0.566 | 20 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.3 | 113.758 | 0.4871 | 20 |
| `azure_code.csv` | 0.65 | shortest | default | 0.0 | 100.155 | 0.5488 | 20 |
| `azure_code.csv` | 0.65 | shortest | default | 0.05 | 100.974 | 0.542 | 20 |
| `azure_code.csv` | 0.65 | shortest | default | 0.15 | 106.73 | 0.5086 | 20 |
| `azure_code.csv` | 0.65 | shortest | default | 0.3 | 121.805 | 0.4266 | 20 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 0.85 | hrrn | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.0 | 92.52 | 0.6004 | 20 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.05 | 93.18 | 0.5968 | 20 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.15 | 98.656 | 0.565 | 20 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.3 | 113.57 | 0.4863 | 20 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.0 | 100.132 | 0.5483 | 20 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.05 | 100.89 | 0.5421 | 20 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.15 | 106.436 | 0.5092 | 20 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.3 | 121.57 | 0.4264 | 20 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 0.85 | shortest | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.0 | 92.559 | 0.6021 | 20 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.05 | 93.187 | 0.5971 | 20 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.15 | 98.682 | 0.565 | 20 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.3 | 113.522 | 0.4873 | 20 |
| `azure_code.csv` | 0.85 | shortest | default | 0.0 | 100.119 | 0.5487 | 20 |
| `azure_code.csv` | 0.85 | shortest | default | 0.05 | 100.948 | 0.5408 | 20 |
| `azure_code.csv` | 0.85 | shortest | default | 0.15 | 106.647 | 0.5077 | 20 |
| `azure_code.csv` | 0.85 | shortest | default | 0.3 | 121.87 | 0.4266 | 20 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 1.0 | hrrn | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.0 | 92.403 | 0.6022 | 20 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.05 | 93.106 | 0.5968 | 20 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.15 | 98.62 | 0.5632 | 20 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.3 | 113.509 | 0.4845 | 20 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.0 | 100.02 | 0.5501 | 20 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.05 | 100.631 | 0.5451 | 20 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.15 | 106.231 | 0.5078 | 20 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.3 | 121.433 | 0.4272 | 20 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 1.0 | shortest | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.0 | 92.286 | 0.6008 | 20 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.05 | 93.095 | 0.5948 | 20 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.15 | 98.636 | 0.5637 | 20 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.3 | 113.832 | 0.4837 | 20 |
| `azure_code.csv` | 1.0 | shortest | default | 0.0 | 100.009 | 0.5477 | 20 |
| `azure_code.csv` | 1.0 | shortest | default | 0.05 | 100.908 | 0.5424 | 20 |
| `azure_code.csv` | 1.0 | shortest | default | 0.15 | 106.755 | 0.5079 | 20 |
| `azure_code.csv` | 1.0 | shortest | default | 0.3 | 122.169 | 0.4266 | 20 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 1.5 | hrrn | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.0 | 92.869 | 0.5969 | 20 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.05 | 93.675 | 0.5895 | 20 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.15 | 99.044 | 0.5614 | 20 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.3 | 114.081 | 0.4809 | 20 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.0 | 101.302 | 0.5464 | 20 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.05 | 101.645 | 0.5401 | 20 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.15 | 107.283 | 0.5071 | 20 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.3 | 122.501 | 0.4234 | 20 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.0 | 2490.997 | 0.7525 | 20 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.05 | 2498.135 | 0.747 | 20 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.15 | 2531.38 | 0.7141 | 20 |
| `azure_code.csv` | 1.5 | shortest | analytic | 0.3 | 2631.019 | 0.6333 | 20 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.0 | 92.691 | 0.588 | 20 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.05 | 93.164 | 0.5826 | 20 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.15 | 98.414 | 0.5513 | 20 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.3 | 113.044 | 0.4714 | 20 |
| `azure_code.csv` | 1.5 | shortest | default | 0.0 | 99.961 | 0.5487 | 20 |
| `azure_code.csv` | 1.5 | shortest | default | 0.05 | 99.955 | 0.5416 | 20 |
| `azure_code.csv` | 1.5 | shortest | default | 0.15 | 105.892 | 0.5043 | 20 |
| `azure_code.csv` | 1.5 | shortest | default | 0.3 | 121.324 | 0.4189 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.0 | 316.091 | 0.6668 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.05 | 324.052 | 0.6682 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.15 | 367.134 | 0.6621 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.3 | 470.264 | 0.6356 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.0 | 226.736 | 0.7451 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.05 | 237.221 | 0.7468 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.15 | 291.212 | 0.7416 | 20 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.3 | 410.161 | 0.7164 | 20 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 0.65 | shortest | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.0 | 316.08 | 0.6667 | 20 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.05 | 324.019 | 0.668 | 20 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.15 | 367.216 | 0.6619 | 20 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.3 | 470.307 | 0.6354 | 20 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.0 | 226.819 | 0.7447 | 20 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.05 | 237.181 | 0.7465 | 20 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.15 | 291.475 | 0.7412 | 20 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.3 | 410.05 | 0.7165 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.0 | 316.323 | 0.6668 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.05 | 324.691 | 0.6668 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.15 | 366.989 | 0.6612 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.3 | 470.063 | 0.6349 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.0 | 226.979 | 0.7441 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.05 | 237.875 | 0.7454 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.15 | 291.721 | 0.7404 | 20 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.3 | 410.06 | 0.7155 | 20 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 0.85 | shortest | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.0 | 316.665 | 0.6659 | 20 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.05 | 324.382 | 0.6678 | 20 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.15 | 367.492 | 0.6614 | 20 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.3 | 470.67 | 0.6349 | 20 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.0 | 227.731 | 0.7426 | 20 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.05 | 237.995 | 0.7442 | 20 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.15 | 292.175 | 0.7396 | 20 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.3 | 411.091 | 0.7144 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.0 | 316.408 | 0.6665 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.05 | 324.446 | 0.6675 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.15 | 367.374 | 0.6603 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.3 | 470.66 | 0.6343 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.0 | 227.269 | 0.7428 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.05 | 237.94 | 0.7447 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.15 | 291.781 | 0.7398 | 20 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.3 | 410.145 | 0.7152 | 20 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 1.0 | shortest | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.0 | 317.025 | 0.6657 | 20 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.05 | 324.545 | 0.6674 | 20 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.15 | 367.5 | 0.6608 | 20 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.3 | 469.752 | 0.6342 | 20 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.0 | 228.104 | 0.7421 | 20 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.05 | 237.841 | 0.7446 | 20 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.15 | 292.06 | 0.7393 | 20 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.3 | 410.388 | 0.7147 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.0 | 316.203 | 0.6672 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.05 | 324.03 | 0.6681 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.15 | 366.367 | 0.6622 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.3 | 469.596 | 0.6341 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.0 | 224.436 | 0.7464 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.05 | 234.105 | 0.7476 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.15 | 287.73 | 0.7429 | 20 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.3 | 406.207 | 0.7171 | 20 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.0 | 2028.777 | 0.5578 | 20 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.05 | 2053.144 | 0.5533 | 20 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.15 | 2118.492 | 0.5422 | 20 |
| `azure_conv.csv` | 1.5 | shortest | analytic | 0.3 | 2261.222 | 0.5226 | 20 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.0 | 316.323 | 0.6664 | 20 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.05 | 323.4 | 0.6687 | 20 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.15 | 366.832 | 0.6619 | 20 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.3 | 468.159 | 0.6361 | 20 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.0 | 221.788 | 0.7519 | 20 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.05 | 231.497 | 0.7521 | 20 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.15 | 285.519 | 0.7466 | 20 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.3 | 403.189 | 0.7188 | 20 |

## 六、计数器（只报告）

| trace | ρ | policy | arm | σ | predict_calls | key_hits | global_fallbacks | cold_starts | distinct_keys | key_hit_rate | global_fallback_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.0 | 1269.3 | 1199.15 | 65.15 | 5.0 | 27.0 | 0.943558 | 0.052387 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.05 | 1266.9 | 1197.3 | 64.6 | 5.0 | 27.0 | 0.943981 | 0.051959 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.15 | 1267.6 | 1198.85 | 63.75 | 5.0 | 27.0 | 0.944815 | 0.051128 |
| `azure_code.csv` | 0.65 | hrrn | b1024 | 0.3 | 1276.25 | 1207.35 | 63.7 | 5.2 | 27.0 | 0.944864 | 0.050967 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.0 | 1275.2 | 1081.5 | 188.7 | 5.0 | 72.85 | 0.846945 | 0.149014 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.05 | 1272.65 | 1080.1 | 187.55 | 5.0 | 72.85 | 0.847634 | 0.148319 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.15 | 1270.25 | 1079.9 | 185.35 | 5.0 | 72.85 | 0.849225 | 0.146719 |
| `azure_code.csv` | 0.65 | hrrn | default | 0.3 | 1277.9 | 1089.5 | 183.2 | 5.2 | 72.85 | 0.851012 | 0.144817 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.0 | 1244.15 | 1172.8 | 66.35 | 5.0 | 27.0 | 0.941037 | 0.05483 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.05 | 1244.75 | 1172.45 | 67.3 | 5.0 | 27.0 | 0.940361 | 0.055517 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.15 | 1250.6 | 1180.2 | 65.4 | 5.0 | 27.0 | 0.942315 | 0.053578 |
| `azure_code.csv` | 0.65 | shortest | b1024 | 0.3 | 1258.0 | 1187.75 | 65.05 | 5.2 | 27.0 | 0.942687 | 0.053089 |
| `azure_code.csv` | 0.65 | shortest | default | 0.0 | 1262.55 | 1066.95 | 190.6 | 5.0 | 72.85 | 0.841948 | 0.153963 |
| `azure_code.csv` | 0.65 | shortest | default | 0.05 | 1258.55 | 1063.45 | 190.1 | 5.0 | 72.85 | 0.841998 | 0.15391 |
| `azure_code.csv` | 0.65 | shortest | default | 0.15 | 1261.2 | 1069.05 | 187.15 | 5.0 | 72.85 | 0.845023 | 0.150894 |
| `azure_code.csv` | 0.65 | shortest | default | 0.3 | 1258.4 | 1066.8 | 186.4 | 5.2 | 72.85 | 0.84549 | 0.15029 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.0 | 2528.7 | 2416.45 | 106.65 | 5.6 | 27.0 | 0.950478 | 0.046933 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.05 | 2523.75 | 2410.0 | 108.35 | 5.4 | 27.0 | 0.949488 | 0.04796 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.15 | 2515.6 | 2403.6 | 106.6 | 5.4 | 27.0 | 0.9499 | 0.047538 |
| `azure_code.csv` | 0.85 | hrrn | b1024 | 0.3 | 2500.5 | 2394.75 | 100.35 | 5.4 | 27.0 | 0.952213 | 0.045207 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.0 | 2579.1 | 2210.1 | 363.4 | 5.6 | 72.85 | 0.847892 | 0.149568 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.05 | 2570.05 | 2203.65 | 361.0 | 5.4 | 72.85 | 0.848206 | 0.149269 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.15 | 2563.45 | 2203.1 | 354.95 | 5.4 | 72.85 | 0.849696 | 0.147776 |
| `azure_code.csv` | 0.85 | hrrn | default | 0.3 | 2551.9 | 2203.75 | 342.75 | 5.4 | 72.85 | 0.853738 | 0.143725 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.0 | 2249.05 | 2141.5 | 101.95 | 5.6 | 27.0 | 0.945118 | 0.052041 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.05 | 2239.7 | 2132.95 | 101.35 | 5.4 | 27.0 | 0.944937 | 0.052273 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.15 | 2233.1 | 2129.25 | 98.45 | 5.4 | 27.0 | 0.946394 | 0.050802 |
| `azure_code.csv` | 0.85 | shortest | b1024 | 0.3 | 2263.95 | 2156.0 | 102.55 | 5.4 | 27.0 | 0.945608 | 0.051627 |
| `azure_code.csv` | 0.85 | shortest | default | 0.0 | 2355.05 | 2001.9 | 347.55 | 5.6 | 72.85 | 0.833477 | 0.16381 |
| `azure_code.csv` | 0.85 | shortest | default | 0.05 | 2323.05 | 1982.55 | 335.1 | 5.4 | 72.85 | 0.837237 | 0.160066 |
| `azure_code.csv` | 0.85 | shortest | default | 0.15 | 2322.4 | 1986.5 | 330.5 | 5.4 | 72.85 | 0.840264 | 0.157041 |
| `azure_code.csv` | 0.85 | shortest | default | 0.3 | 2341.9 | 2023.4 | 313.1 | 5.4 | 72.85 | 0.849224 | 0.148107 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.0 | 5722.55 | 5518.45 | 198.3 | 5.8 | 27.0 | 0.959473 | 0.039337 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.05 | 5735.55 | 5532.45 | 197.3 | 5.8 | 27.0 | 0.959595 | 0.039206 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.15 | 5718.75 | 5518.35 | 194.8 | 5.6 | 27.0 | 0.959434 | 0.039355 |
| `azure_code.csv` | 1.0 | hrrn | b1024 | 0.3 | 5843.65 | 5645.35 | 192.7 | 5.6 | 27.0 | 0.959842 | 0.038959 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.0 | 5874.65 | 5150.15 | 718.7 | 5.8 | 72.85 | 0.86619 | 0.132657 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.05 | 5865.95 | 5145.6 | 714.55 | 5.8 | 72.85 | 0.866477 | 0.132355 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.15 | 5852.8 | 5138.55 | 708.65 | 5.6 | 72.85 | 0.866089 | 0.132736 |
| `azure_code.csv` | 1.0 | hrrn | default | 0.3 | 5998.25 | 5267.1 | 725.55 | 5.6 | 72.85 | 0.865202 | 0.133631 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.0 | 4537.55 | 4374.25 | 157.5 | 5.8 | 27.0 | 0.954178 | 0.044346 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.05 | 4557.5 | 4401.3 | 150.4 | 5.8 | 27.0 | 0.956893 | 0.04163 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.15 | 4662.55 | 4502.6 | 154.35 | 5.6 | 27.0 | 0.955179 | 0.043366 |
| `azure_code.csv` | 1.0 | shortest | b1024 | 0.3 | 4733.05 | 4587.0 | 140.45 | 5.6 | 27.0 | 0.960687 | 0.037881 |
| `azure_code.csv` | 1.0 | shortest | default | 0.0 | 5169.65 | 4500.35 | 663.5 | 5.8 | 72.85 | 0.848395 | 0.150286 |
| `azure_code.csv` | 1.0 | shortest | default | 0.05 | 5177.25 | 4522.85 | 648.6 | 5.8 | 72.85 | 0.851934 | 0.146746 |
| `azure_code.csv` | 1.0 | shortest | default | 0.15 | 5219.4 | 4585.45 | 628.35 | 5.6 | 72.85 | 0.856576 | 0.142098 |
| `azure_code.csv` | 1.0 | shortest | default | 0.3 | 5385.9 | 4766.3 | 614.0 | 5.6 | 72.85 | 0.861871 | 0.136824 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.0 | 33402.7 | 32472.25 | 923.65 | 6.8 | 27.0 | 0.96852 | 0.031271 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.05 | 33382.15 | 32452.75 | 922.6 | 6.8 | 27.0 | 0.968552 | 0.031239 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.15 | 33327.45 | 32397.6 | 923.25 | 6.6 | 27.0 | 0.968534 | 0.031263 |
| `azure_code.csv` | 1.5 | hrrn | b1024 | 0.3 | 33174.3 | 32245.15 | 922.75 | 6.4 | 27.0 | 0.968607 | 0.031193 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.0 | 34650.5 | 30859.4 | 3784.3 | 6.8 | 72.85 | 0.883019 | 0.116781 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.05 | 34547.1 | 30761.1 | 3779.2 | 6.8 | 72.85 | 0.883009 | 0.11679 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.15 | 34391.95 | 30645.9 | 3739.45 | 6.6 | 72.85 | 0.883513 | 0.116291 |
| `azure_code.csv` | 1.5 | hrrn | default | 0.3 | 34343.65 | 30589.0 | 3748.25 | 6.4 | 72.85 | 0.883345 | 0.116462 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.0 | 29515.45 | 28963.1 | 545.55 | 6.8 | 27.0 | 0.977674 | 0.022081 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.05 | 29786.65 | 29248.45 | 531.4 | 6.8 | 27.0 | 0.978879 | 0.020879 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.15 | 30058.4 | 29562.7 | 489.1 | 6.6 | 27.0 | 0.980355 | 0.019411 |
| `azure_code.csv` | 1.5 | shortest | b1024 | 0.3 | 29476.0 | 28986.45 | 483.15 | 6.4 | 27.0 | 0.980625 | 0.019148 |
| `azure_code.csv` | 1.5 | shortest | default | 0.0 | 31225.55 | 27466.5 | 3752.25 | 6.8 | 72.85 | 0.862202 | 0.137571 |
| `azure_code.csv` | 1.5 | shortest | default | 0.05 | 31190.0 | 27448.8 | 3734.4 | 6.8 | 72.85 | 0.864074 | 0.135698 |
| `azure_code.csv` | 1.5 | shortest | default | 0.15 | 31566.9 | 27750.7 | 3809.6 | 6.6 | 72.85 | 0.863109 | 0.136673 |
| `azure_code.csv` | 1.5 | shortest | default | 0.3 | 31891.0 | 28120.35 | 3764.25 | 6.4 | 72.85 | 0.868019 | 0.131772 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.0 | 1236.7 | 1197.25 | 34.85 | 4.6 | 14.7 | 0.967953 | 0.028242 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.05 | 1234.75 | 1195.8 | 34.35 | 4.6 | 14.7 | 0.968246 | 0.02794 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.15 | 1240.15 | 1201.4 | 34.15 | 4.6 | 14.7 | 0.968599 | 0.027609 |
| `azure_conv.csv` | 0.65 | hrrn | b1024 | 0.3 | 1249.95 | 1211.25 | 33.5 | 5.2 | 14.7 | 0.968889 | 0.026862 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.0 | 1232.5 | 1139.95 | 87.95 | 4.6 | 35.3 | 0.925089 | 0.071097 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.05 | 1233.65 | 1140.7 | 88.35 | 4.6 | 35.3 | 0.924927 | 0.071257 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.15 | 1237.55 | 1145.5 | 87.45 | 4.6 | 35.3 | 0.925746 | 0.070456 |
| `azure_conv.csv` | 0.65 | hrrn | default | 0.3 | 1247.25 | 1155.2 | 86.85 | 5.2 | 35.3 | 0.926318 | 0.069429 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.0 | 1213.85 | 1176.85 | 32.4 | 4.6 | 14.7 | 0.969274 | 0.026864 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.05 | 1212.95 | 1176.2 | 32.15 | 4.6 | 14.7 | 0.969402 | 0.026727 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.15 | 1221.05 | 1183.5 | 32.95 | 4.6 | 14.7 | 0.968991 | 0.027167 |
| `azure_conv.csv` | 0.65 | shortest | b1024 | 0.3 | 1230.55 | 1193.05 | 32.3 | 5.2 | 14.7 | 0.969276 | 0.026418 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.0 | 1211.0 | 1123.75 | 82.65 | 4.6 | 35.3 | 0.927979 | 0.068154 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.05 | 1211.65 | 1124.95 | 82.1 | 4.6 | 35.3 | 0.9283 | 0.067831 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.15 | 1218.1 | 1131.3 | 82.2 | 4.6 | 35.3 | 0.928586 | 0.067567 |
| `azure_conv.csv` | 0.65 | shortest | default | 0.3 | 1225.4 | 1139.5 | 80.7 | 5.2 | 35.3 | 0.929731 | 0.065942 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.0 | 2057.4 | 2000.65 | 51.55 | 5.2 | 14.7 | 0.971404 | 0.025796 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.05 | 2064.7 | 2008.0 | 51.5 | 5.2 | 14.7 | 0.97153 | 0.025689 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.15 | 2084.2 | 2028.05 | 50.55 | 5.6 | 14.7 | 0.972116 | 0.024937 |
| `azure_conv.csv` | 0.85 | hrrn | b1024 | 0.3 | 2153.25 | 2096.2 | 51.85 | 5.2 | 14.7 | 0.972627 | 0.024737 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.0 | 2020.4 | 1882.25 | 132.95 | 5.2 | 35.3 | 0.931598 | 0.065572 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.05 | 2020.65 | 1882.4 | 133.05 | 5.2 | 35.3 | 0.931688 | 0.065489 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.15 | 2033.45 | 1896.75 | 131.1 | 5.6 | 35.3 | 0.93273 | 0.064258 |
| `azure_conv.csv` | 0.85 | hrrn | default | 0.3 | 2105.55 | 1965.75 | 134.6 | 5.2 | 35.3 | 0.933823 | 0.063492 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.0 | 1900.45 | 1847.5 | 47.75 | 5.2 | 14.7 | 0.971171 | 0.025866 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.05 | 1902.9 | 1849.85 | 47.85 | 5.2 | 14.7 | 0.971293 | 0.025754 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.15 | 1918.7 | 1869.1 | 44.0 | 5.6 | 14.7 | 0.973223 | 0.023638 |
| `azure_conv.csv` | 0.85 | shortest | b1024 | 0.3 | 1978.6 | 1928.55 | 44.85 | 5.2 | 14.7 | 0.973656 | 0.02352 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.0 | 1877.75 | 1762.05 | 110.5 | 5.2 | 35.3 | 0.936894 | 0.060113 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.05 | 1876.45 | 1758.8 | 112.45 | 5.2 | 35.3 | 0.936093 | 0.060918 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.15 | 1878.5 | 1767.2 | 105.7 | 5.6 | 35.3 | 0.939261 | 0.057545 |
| `azure_conv.csv` | 0.85 | shortest | default | 0.3 | 1938.45 | 1822.3 | 110.95 | 5.2 | 35.3 | 0.93911 | 0.058015 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.0 | 5426.95 | 5330.95 | 90.6 | 5.4 | 14.7 | 0.97917 | 0.019427 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.05 | 5416.2 | 5321.95 | 88.65 | 5.6 | 14.7 | 0.979411 | 0.01914 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.15 | 5419.95 | 5325.65 | 88.7 | 5.6 | 14.7 | 0.979734 | 0.018839 |
| `azure_conv.csv` | 1.0 | hrrn | b1024 | 0.3 | 5501.7 | 5408.1 | 87.6 | 6.0 | 14.7 | 0.980636 | 0.017892 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.0 | 5209.2 | 4936.2 | 267.6 | 5.4 | 35.3 | 0.943463 | 0.055098 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.05 | 5188.0 | 4918.4 | 264.0 | 5.6 | 35.3 | 0.943788 | 0.054719 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.15 | 5191.6 | 4923.3 | 262.7 | 5.6 | 35.3 | 0.944557 | 0.053974 |
| `azure_conv.csv` | 1.0 | hrrn | default | 0.3 | 5266.5 | 4999.65 | 260.85 | 6.0 | 35.3 | 0.946385 | 0.052096 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.0 | 4434.1 | 4364.6 | 64.1 | 5.4 | 14.7 | 0.98055 | 0.017838 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.05 | 4417.5 | 4349.55 | 62.35 | 5.6 | 14.7 | 0.981104 | 0.017215 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.15 | 4436.8 | 4369.85 | 61.35 | 5.6 | 14.7 | 0.981436 | 0.016915 |
| `azure_conv.csv` | 1.0 | shortest | b1024 | 0.3 | 4548.0 | 4484.75 | 57.25 | 6.0 | 14.7 | 0.98303 | 0.015269 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.0 | 4234.85 | 4081.75 | 147.7 | 5.4 | 35.3 | 0.958066 | 0.04028 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.05 | 4219.0 | 4063.55 | 149.85 | 5.6 | 35.3 | 0.957141 | 0.041136 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.15 | 4247.15 | 4093.1 | 148.45 | 5.6 | 35.3 | 0.95796 | 0.040343 |
| `azure_conv.csv` | 1.0 | shortest | default | 0.3 | 4273.75 | 4127.7 | 140.05 | 6.0 | 35.3 | 0.960721 | 0.037508 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.0 | 32475.2 | 32145.45 | 323.15 | 6.6 | 14.7 | 0.989071 | 0.010717 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.05 | 32429.15 | 32100.6 | 321.95 | 6.6 | 14.7 | 0.9891 | 0.010688 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.15 | 32287.7 | 31962.0 | 319.3 | 6.4 | 14.7 | 0.98913 | 0.010664 |
| `azure_conv.csv` | 1.5 | hrrn | b1024 | 0.3 | 32149.3 | 31823.45 | 319.45 | 6.4 | 14.7 | 0.989097 | 0.010696 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.0 | 30568.8 | 29509.75 | 1052.45 | 6.6 | 35.3 | 0.964622 | 0.035155 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.05 | 30510.25 | 29453.7 | 1049.95 | 6.6 | 35.3 | 0.964636 | 0.03514 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.15 | 30395.4 | 29345.85 | 1043.15 | 6.4 | 35.3 | 0.964759 | 0.035023 |
| `azure_conv.csv` | 1.5 | hrrn | default | 0.3 | 30154.1 | 29113.55 | 1034.15 | 6.4 | 35.3 | 0.964727 | 0.035053 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.0 | 25302.1 | 25171.55 | 123.95 | 6.6 | 14.7 | 0.99454 | 0.005189 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.05 | 25249.9 | 25122.8 | 120.5 | 6.6 | 14.7 | 0.994692 | 0.005036 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.15 | 25132.8 | 25015.0 | 111.4 | 6.4 | 14.7 | 0.995062 | 0.004673 |
| `azure_conv.csv` | 1.5 | shortest | b1024 | 0.3 | 24930.45 | 24825.6 | 98.45 | 6.4 | 14.7 | 0.99554 | 0.004193 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.0 | 23837.35 | 23603.35 | 227.4 | 6.6 | 35.3 | 0.989954 | 0.009762 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.05 | 23781.6 | 23548.7 | 226.3 | 6.6 | 35.3 | 0.989994 | 0.009722 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.15 | 23543.85 | 23320.35 | 217.1 | 6.4 | 35.3 | 0.990299 | 0.009422 |
| `azure_conv.csv` | 1.5 | shortest | default | 0.3 | 23350.0 | 23130.9 | 212.7 | 6.4 | 35.3 | 0.990492 | 0.009226 |

## 七、局限

- σ 只改变服务时间的乘性噪声幅度；抽样、到达过程（按 rate 缩放后）与标准正态 z 跨 σ 完全相同，因此跨 σ 的差异不能归因于场景变化——但也意味着 4 个 σ 不是独立样本。
- σ=0 是“无不可约噪声”的极限构造，不是真实系统；它回答的是“如果服务时间完全由准入字段决定，估计器还差多少”，不能作为任何部署结论。
- `analytic` 臂的系数与 σ 都取自 `make_scenario` 的真实代价模型，是**信息上界构造**，不是可部署设计；`S_ana(0.0)=1` 只是这个构造在 σ=0 时**对 `shortest`** 的退化结果——`hrrn` 的排序键同时依赖等待时间与预测值，即使预测完全准确也不等价于最短优先（报告 5.15 由 `tiered_analytic` 直接测得），因此 `hrrn` 的 `S_ana(0.0)` 结构性小于 1，只报告、不作为自洽性判据。
- `rate = ρ·capacity/fmean(services)` 让利用率固定在 ρ，因此 σ 变大时到达率会自动变低；各 σ 的绝对响应时间**不可直接比较**，只能比较比值与份额。
- `shortest` 只消费预测值的排序，而 `hrrn` 消费预测值的**绝对尺度**（等待/预测）；解析臂的`exp(σ²/2)` 因子随 σ 变化，因此跨 σ 的 `hrrn` 比较额外含有这一尺度因素，结论句只对 `shortest` 表述。
- 本实验是离线虚拟时间模拟：没有真实端点、没有网络抖动、没有限流；真实 API 上的服务时间波动仍只能由真实 API 实验支撑。
- σ 集合 {0.0, 0.05, 0.15, 0.30} 在运行前写死，结论不能外推到该区间之外。
