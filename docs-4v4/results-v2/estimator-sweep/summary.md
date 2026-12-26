# E18：估计器超参数扫描与离线校准先验

预注册：`docs-4v4/results-v2/PREREG_v2.md` §E18。本文件由 `benchmark/experiments_estimator_sweep.py` 生成，数值与 `summary.json`、`runs.csv` 同源。

## 一、设计

- trace：azure_code.csv, azure_conv.csv；ρ：[0.65, 0.85, 1.0, 1.5]；seed：10；每场景请求数：500；capacity：4
- 配置数：19（duration 网格 15 + 校准臂 4）；策略：['shortest', 'hrrn']；运行数：3360
- 选择集：`shortest` × ρ ∈ [0.65, 0.85]；验证集：`shortest` × ρ ∈ [1.0, 1.5]；`hrrn` 只报告。
- 份额口径与 E14/E15 相同：逐种子以同一 (trace, ρ, seed) 的 `fifo` 归一，`share = (mean(ref_flat) − mean(config)) / (mean(ref_flat) − mean(ref_oracle))`。

## 二、校验

| 校验 | 结果 | 细节 |
| --- | --- | --- |
| 1 默认配置与 E14 逐位一致 | True | rows=480 values=10880 missing=0 mismatched=0 max_diff=0.000e+00 |
| 2 份额口径与 E15 一致 | True | cells=16 values=16 max_diff=0.000e+00 |
| 3 索引重建 | True | rows=10000 mismatched=0 |
| 4 池与实验池不相交（azure_code.csv） | True | rows=8819 union=3909 pool=4462 duplicate_rows=838 extra_excluded=448 overlap=0 value_overlap=0 |
| 4 池与实验池不相交（azure_conv.csv） | True | rows=19366 union=4474 pool=12111 duplicate_rows=5339 extra_excluded=2781 overlap=0 value_overlap=0 |
| 5/6 校准数据（azure_code.csv） | True | rows=4462 pairs_equal=True services_equal=True multipliers_equal=True |
| 5/6 校准数据（azure_conv.csv） | True | rows=12111 pairs_equal=True services_equal=True multipliers_equal=True |
| 7 拟合确定性（azure_code.csv / same_form） | True | rows=4462 slope=0.020950 default_intercept=206.079 |
| 7 拟合确定性（azure_code.csv / miscalibrated） | True | rows=4462 slope=0.021119 default_intercept=242.824 |
| 7 拟合确定性（azure_conv.csv / same_form） | True | rows=12111 slope=0.015713 default_intercept=1147.378 |
| 7 拟合确定性（azure_conv.csv / miscalibrated） | True | rows=12111 slope=0.014525 default_intercept=1422.807 |
| 8 预测器可见量口径 | True | rows=40000 violations=0 |

## 三、校准拟合

| trace | 臂 | 档位 | 截距(ms) | 档位行数 |
| --- | --- | --- | --- | --- |
| azure_code.csv | same_form | 8 | 54.074 | 891 |
| azure_code.csv | same_form | 16 | 79.071 | 1758 |
| azure_code.csv | same_form | 32 | 134.881 | 952 |
| azure_code.csv | same_form | 64 | 251.642 | 468 |
| azure_code.csv | same_form | 128 | 461.291 | 246 |
| azure_code.csv | same_form | 256 | 883.261 | 102 |
| azure_code.csv | same_form | 512 | 1660.056 | 32 |
| azure_code.csv | same_form | 1024 | 3707.636 | 12 |
| azure_code.csv | same_form | 2048 | 6077.390 | 1 |
| azure_code.csv | miscalibrated | 8 | 62.473 | 891 |
| azure_code.csv | miscalibrated | 16 | 93.783 | 1758 |
| azure_code.csv | miscalibrated | 32 | 163.422 | 952 |
| azure_code.csv | miscalibrated | 64 | 309.542 | 468 |
| azure_code.csv | miscalibrated | 128 | 571.609 | 246 |
| azure_code.csv | miscalibrated | 256 | 1099.231 | 102 |
| azure_code.csv | miscalibrated | 512 | 2070.688 | 32 |
| azure_code.csv | miscalibrated | 1024 | 4629.830 | 12 |
| azure_code.csv | miscalibrated | 2048 | 7592.048 | 1 |
| azure_conv.csv | same_form | 8 | 64.912 | 1 |
| azure_conv.csv | same_form | 16 | 93.980 | 6 |
| azure_conv.csv | same_form | 32 | 167.095 | 200 |
| azure_conv.csv | same_form | 64 | 284.748 | 1492 |
| azure_conv.csv | same_form | 128 | 496.933 | 4303 |
| azure_conv.csv | same_form | 256 | 862.090 | 1733 |
| azure_conv.csv | same_form | 512 | 2094.688 | 3957 |
| azure_conv.csv | same_form | 1024 | 3047.362 | 419 |
| azure_conv.csv | miscalibrated | 8 | 75.269 | 1 |
| azure_conv.csv | miscalibrated | 16 | 112.245 | 6 |
| azure_conv.csv | miscalibrated | 32 | 203.629 | 200 |
| azure_conv.csv | miscalibrated | 64 | 351.108 | 1492 |
| azure_conv.csv | miscalibrated | 128 | 616.181 | 4303 |
| azure_conv.csv | miscalibrated | 256 | 1072.583 | 1733 |
| azure_conv.csv | miscalibrated | 512 | 2613.352 | 3957 |
| azure_conv.csv | miscalibrated | 1024 | 3804.177 | 419 |

- azure_code.csv / same_form：slope=0.020950 ms/token，default_intercept=206.079 ms，池行数=4462
- azure_code.csv / miscalibrated：slope=0.021119 ms/token，default_intercept=242.824 ms，池行数=4462
- azure_conv.csv / same_form：slope=0.015713 ms/token，default_intercept=1147.378 ms，池行数=12111
- azure_conv.csv / miscalibrated：slope=0.014525 ms/token，default_intercept=1422.807 ms，池行数=12111

## 四、选择集与验证集（`shortest`，share 均值）

| 配置 | 选择集均值 | 验证集均值 | 差（选择−验证） |
| --- | --- | --- | --- |
| dur_b64_w8 | 0.302618 | 0.428002 | -0.125384 |
| dur_b64_w32 | 0.332286 | 0.418934 | -0.086648 |
| dur_b64_w128 | 0.335315 | 0.410039 | -0.074724 |
| dur_b128_w8 | 0.446062 | 0.494482 | -0.04842 |
| dur_b128_w32 | 0.477176 | 0.47438 | 0.002796 |
| dur_b128_w128 | 0.476424 | 0.467751 | 0.008673 |
| dur_b256_w8 | 0.591644 | 0.535978 | 0.055666 |
| dur_b256_w32 | 0.568468 | 0.525612 | 0.042856 |
| dur_b256_w128 | 0.578996 | 0.519606 | 0.05939 |
| dur_b512_w8 | 0.632239 | 0.572964 | 0.059275 |
| dur_b512_w32 | 0.631276 | 0.567008 | 0.064268 |
| dur_b512_w128 | 0.647259 | 0.570164 | 0.077095 |
| dur_b1024_w8 | 0.67109 | 0.610399 | 0.060691 |
| dur_b1024_w32 | 0.667317 | 0.610655 | 0.056662 |
| dur_b1024_w128 | 0.677532 | 0.611517 | 0.066015 |
| calib_ps0 | 0.777185 | 0.826477 | -0.049292 |
| calib_ps4 | 0.768329 | 0.812554 | -0.044225 |
| calib_ps16 | 0.766911 | 0.812119 | -0.045208 |
| miscalib_ps4 | 0.802882 | 0.802401 | 0.000481 |

选中配置：`miscalib_ps4`（选择集均值 0.802882）；不可选配置：[]。

## 五、判定

### H18.1（验证性）：通过

| trace | ρ | 选中/该臂 | 默认 | 差 | 满足 |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 1.0 | 0.965492 | 0.582975 | 0.382517 | True |
| azure_code.csv | 1.5 | 0.98158 | 0.43807 | 0.54351 | True |
| azure_conv.csv | 1.0 | 0.691317 | 0.584838 | 0.106479 | True |
| azure_conv.csv | 1.5 | 0.571216 | 0.496563 | 0.074653 | True |

### H18.2（探索性）：通过

| trace | ρ | 选中/该臂 | 默认 | 差 | 满足 |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 1.0 | 43.404 | 79.248 | -35.844 | True |
| azure_code.csv | 1.5 | 43.692 | 81.649 | -37.957 | True |
| azure_conv.csv | 1.0 | 197.013 | 237.771 | -40.758 | True |
| azure_conv.csv | 1.5 | 197.244 | 227.672 | -30.428 | True |

### H18.3（探索性）：通过

通过的校准臂配置：['calib_ps0', 'calib_ps4', 'calib_ps16']

- `calib_ps0`：azure_code.csv@1.0 0.987921 vs 0.582975 (满足)；azure_code.csv@1.5 0.980162 vs 0.43807 (满足)；azure_conv.csv@1.0 0.735755 vs 0.584838 (满足)；azure_conv.csv@1.5 0.602071 vs 0.496563 (满足)
- `calib_ps4`：azure_code.csv@1.0 0.962762 vs 0.582975 (满足)；azure_code.csv@1.5 0.982347 vs 0.43807 (满足)；azure_conv.csv@1.0 0.705413 vs 0.584838 (满足)；azure_conv.csv@1.5 0.599693 vs 0.496563 (满足)
- `calib_ps16`：azure_code.csv@1.0 0.96224 vs 0.582975 (满足)；azure_code.csv@1.5 0.982067 vs 0.43807 (满足)；azure_conv.csv@1.0 0.706055 vs 0.584838 (满足)；azure_conv.csv@1.5 0.598112 vs 0.496563 (满足)

### H18.4（探索性，机制）：通过

- bucket 方向均值：{'64': 0.323406, '128': 0.466554, '256': 0.579703, '512': 0.636925, '1024': 0.67198}
- window 方向均值：{'8': 0.528731, '32': 0.535304, '128': 0.543105}
- bucket 极差 0.348573 vs window 极差 0.014375

### H18.5（探索性，鲁棒性）：通过

| trace | ρ | 选中/该臂 | 默认 | 差 | 满足 |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 1.0 | 0.965492 | 0.582975 | 0.382517 | True |
| azure_code.csv | 1.5 | 0.98158 | 0.43807 | 0.54351 | True |
| azure_conv.csv | 1.0 | 0.691317 | 0.584838 | 0.106479 | True |
| azure_conv.csv | 1.5 | 0.571216 | 0.496563 | 0.074653 | True |

## 六、只报告的诊断

- 赢家诅咒：选中配置 `miscalib_ps4` 选择集 0.802882 → 验证集 0.802401；默认配置 0.568468 → 0.525612。
- 选择集排名与验证集排名的 Spearman：0.9719298245614033
- 验证集上的 bucket 均值：{'64': 0.418992, '128': 0.478871, '256': 0.527065, '512': 0.570045, '1024': 0.610857}；window 均值：{'8': 0.528365, '32': 0.519318, '128': 0.515815}

### 可部署候选（事后分析，不改变任何预注册判据）

- 事后分析：把预注册的选择规则限制在 15 个 duration 配置上重复一次，得到不依赖任何离线先验的候选；不改变任何预注册判据。
- 选中：`dur_b1024_w128`（选择集均值 0.677532）；验证集 4/4 格不低于默认。

| trace | ρ | 候选 | 默认 | 差 | 满足 |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 1.0 | 0.738526 | 0.582975 | 0.155552 | True |
| azure_code.csv | 1.5 | 0.557282 | 0.43807 | 0.119211 | True |
| azure_conv.csv | 1.0 | 0.645145 | 0.584838 | 0.060307 | True |
| azure_conv.csv | 1.5 | 0.505113 | 0.496563 | 0.008549 | True |

### 与 E15 解析上界的对照（`share_impl = share / share_info`）

下表只列默认、选中、可部署候选与两个校准臂；`summary.json` 的 `analytic_gap` 含全部 19 个配置 × 16 格。

| trace | ρ | policy | 配置 | share | share_info | share_impl |
| --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | shortest | dur_b256_w32 | 0.5805 | 0.8989 | 0.6458 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w128 | 0.7471 | 0.8989 | 0.8311 |
| azure_code.csv | 0.65 | shortest | calib_ps4 | 0.9188 | 0.8989 | 1.0221 |
| azure_code.csv | 0.65 | shortest | miscalib_ps4 | 0.9188 | 0.8989 | 1.0221 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w32 | 0.3046 | 0.6002 | 0.5075 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w128 | 0.4379 | 0.6002 | 0.7296 |
| azure_code.csv | 0.65 | hrrn | calib_ps4 | 0.6016 | 0.6002 | 1.0023 |
| azure_code.csv | 0.65 | hrrn | miscalib_ps4 | 0.6024 | 0.6002 | 1.0037 |
| azure_code.csv | 0.85 | shortest | dur_b256_w32 | 0.5708 | 0.9693 | 0.5889 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w128 | 0.7679 | 0.9693 | 0.7922 |
| azure_code.csv | 0.85 | shortest | calib_ps4 | 0.9456 | 0.9693 | 0.9755 |
| azure_code.csv | 0.85 | shortest | miscalib_ps4 | 0.9782 | 0.9693 | 1.0092 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w32 | 0.2957 | 0.6516 | 0.4538 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w128 | 0.4207 | 0.6516 | 0.6456 |
| azure_code.csv | 0.85 | hrrn | calib_ps4 | 0.6513 | 0.6516 | 0.9995 |
| azure_code.csv | 0.85 | hrrn | miscalib_ps4 | 0.6651 | 0.6516 | 1.0207 |
| azure_code.csv | 1.0 | shortest | dur_b256_w32 | 0.583 | 0.991 | 0.5883 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w128 | 0.7385 | 0.991 | 0.7452 |
| azure_code.csv | 1.0 | shortest | calib_ps4 | 0.9628 | 0.991 | 0.9715 |
| azure_code.csv | 1.0 | shortest | miscalib_ps4 | 0.9655 | 0.991 | 0.9743 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w32 | 0.2945 | 0.6786 | 0.434 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w128 | 0.3861 | 0.6786 | 0.569 |
| azure_code.csv | 1.0 | hrrn | calib_ps4 | 0.6896 | 0.6786 | 1.0162 |
| azure_code.csv | 1.0 | hrrn | miscalib_ps4 | 0.6951 | 0.6786 | 1.0243 |
| azure_code.csv | 1.5 | shortest | dur_b256_w32 | 0.4381 | 0.9932 | 0.4411 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w128 | 0.5573 | 0.9932 | 0.5611 |
| azure_code.csv | 1.5 | shortest | calib_ps4 | 0.9823 | 0.9932 | 0.989 |
| azure_code.csv | 1.5 | shortest | miscalib_ps4 | 0.9816 | 0.9932 | 0.9883 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w32 | 0.2898 | 0.7602 | 0.3812 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w128 | 0.3936 | 0.7602 | 0.5178 |
| azure_code.csv | 1.5 | hrrn | calib_ps4 | 0.7448 | 0.7602 | 0.9797 |
| azure_code.csv | 1.5 | hrrn | miscalib_ps4 | 0.7619 | 0.7602 | 1.0022 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w32 | 0.5972 | 0.7237 | 0.8252 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w128 | 0.6475 | 0.7237 | 0.8947 |
| azure_conv.csv | 0.65 | shortest | calib_ps4 | 0.5608 | 0.7237 | 0.7749 |
| azure_conv.csv | 0.65 | shortest | miscalib_ps4 | 0.6043 | 0.7237 | 0.835 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w32 | 0.2133 | 0.2795 | 0.7631 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w128 | 0.2645 | 0.2795 | 0.9463 |
| azure_conv.csv | 0.65 | hrrn | calib_ps4 | 0.2767 | 0.2795 | 0.99 |
| azure_conv.csv | 0.65 | hrrn | miscalib_ps4 | 0.2437 | 0.2795 | 0.8719 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w32 | 0.5253 | 0.8303 | 0.6327 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w128 | 0.5476 | 0.8303 | 0.6595 |
| azure_conv.csv | 0.85 | shortest | calib_ps4 | 0.6481 | 0.8303 | 0.7806 |
| azure_conv.csv | 0.85 | shortest | miscalib_ps4 | 0.7102 | 0.8303 | 0.8554 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w32 | 0.2021 | 0.2767 | 0.7304 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w128 | 0.225 | 0.2767 | 0.8132 |
| azure_conv.csv | 0.85 | hrrn | calib_ps4 | 0.2497 | 0.2767 | 0.9024 |
| azure_conv.csv | 0.85 | hrrn | miscalib_ps4 | 0.2434 | 0.2767 | 0.8797 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w32 | 0.5848 | 0.8535 | 0.6852 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w128 | 0.6451 | 0.8535 | 0.7558 |
| azure_conv.csv | 1.0 | shortest | calib_ps4 | 0.7054 | 0.8535 | 0.8265 |
| azure_conv.csv | 1.0 | shortest | miscalib_ps4 | 0.6913 | 0.8535 | 0.81 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w32 | 0.1825 | 0.249 | 0.7329 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w128 | 0.2187 | 0.249 | 0.8783 |
| azure_conv.csv | 1.0 | hrrn | calib_ps4 | 0.234 | 0.249 | 0.9398 |
| azure_conv.csv | 1.0 | hrrn | miscalib_ps4 | 0.229 | 0.249 | 0.9197 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w32 | 0.4966 | 0.7428 | 0.6686 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w128 | 0.5051 | 0.7428 | 0.68 |
| azure_conv.csv | 1.5 | shortest | calib_ps4 | 0.5997 | 0.7428 | 0.8074 |
| azure_conv.csv | 1.5 | shortest | miscalib_ps4 | 0.5712 | 0.7428 | 0.769 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w32 | 0.2216 | 0.3157 | 0.7019 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w128 | 0.2527 | 0.3157 | 0.8004 |
| azure_conv.csv | 1.5 | hrrn | calib_ps4 | 0.2769 | 0.3157 | 0.8771 |
| azure_conv.csv | 1.5 | hrrn | miscalib_ps4 | 0.2824 | 0.3157 | 0.8945 |

### 秩相关与份额的关系、以及各格的 oracle 差距（事后诊断，不改变任何预注册判据）

| trace | ρ | policy | 配置数 | 秩相关(Spearman) | oracle 差距 |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | shortest | 19 | 0.987719 | 0.0475 |
| azure_code.csv | 0.65 | hrrn | 19 | 0.964912 | 0.048 |
| azure_code.csv | 0.85 | shortest | 19 | 0.978947 | 0.182 |
| azure_code.csv | 0.85 | hrrn | 19 | 0.966667 | 0.2217 |
| azure_code.csv | 1.0 | shortest | 19 | 0.959649 | 0.4091 |
| azure_code.csv | 1.0 | hrrn | 19 | 0.968421 | 0.4283 |
| azure_code.csv | 1.5 | shortest | 19 | 0.953927 | 0.6608 |
| azure_code.csv | 1.5 | hrrn | 19 | 0.992982 | 0.6652 |
| azure_conv.csv | 0.65 | shortest | 19 | 0.549123 | 0.0111 |
| azure_conv.csv | 0.65 | hrrn | 19 | 0.932865 | 0.0237 |
| azure_conv.csv | 0.85 | shortest | 19 | 0.838596 | 0.0376 |
| azure_conv.csv | 0.85 | hrrn | 19 | 0.970175 | 0.0826 |
| azure_conv.csv | 1.0 | shortest | 19 | 0.9276 | 0.0948 |
| azure_conv.csv | 1.0 | hrrn | 19 | 0.964912 | 0.1933 |
| azure_conv.csv | 1.5 | shortest | 19 | 0.957895 | 0.1302 |
| azure_conv.csv | 1.5 | hrrn | 19 | 0.959649 | 0.2545 |

## 七、份额明细

| trace | ρ | policy | 配置 | flat | config | oracle | share | 逐种子中位 | 优于 flat 的种子数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | shortest | dur_b64_w8 | 0.9952 | 0.9814 | 0.9477 | 0.2912 | 0.3097 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b64_w32 | 0.9952 | 0.979 | 0.9477 | 0.3413 | 0.3649 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b64_w128 | 0.9952 | 0.9789 | 0.9477 | 0.3429 | 0.3901 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b128_w8 | 0.9952 | 0.9724 | 0.9477 | 0.4809 | 0.517 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b128_w32 | 0.9952 | 0.9709 | 0.9477 | 0.5114 | 0.5041 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b128_w128 | 0.9952 | 0.9717 | 0.9477 | 0.4953 | 0.5 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b256_w8 | 0.9952 | 0.9681 | 0.9477 | 0.5704 | 0.6249 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b256_w32 | 0.9952 | 0.9676 | 0.9477 | 0.5805 | 0.6142 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b256_w128 | 0.9952 | 0.9676 | 0.9477 | 0.582 | 0.7292 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b512_w8 | 0.9952 | 0.9623 | 0.9477 | 0.6924 | 0.815 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b512_w32 | 0.9952 | 0.9612 | 0.9477 | 0.7151 | 0.8342 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b512_w128 | 0.9952 | 0.9617 | 0.9477 | 0.7058 | 0.8756 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w8 | 0.9952 | 0.9597 | 0.9477 | 0.7468 | 0.8913 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w32 | 0.9952 | 0.9594 | 0.9477 | 0.7528 | 0.8297 | 10/10 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w128 | 0.9952 | 0.9597 | 0.9477 | 0.7471 | 0.894 | 10/10 |
| azure_code.csv | 0.65 | shortest | calib_ps0 | 0.9952 | 0.9508 | 0.9477 | 0.9353 | 0.9423 | 10/10 |
| azure_code.csv | 0.65 | shortest | calib_ps4 | 0.9952 | 0.9515 | 0.9477 | 0.9188 | 0.9568 | 10/10 |
| azure_code.csv | 0.65 | shortest | calib_ps16 | 0.9952 | 0.9514 | 0.9477 | 0.9212 | 0.949 | 10/10 |
| azure_code.csv | 0.65 | shortest | miscalib_ps4 | 0.9952 | 0.9515 | 0.9477 | 0.9188 | 0.9487 | 10/10 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w8 | 0.9957 | 0.9867 | 0.9477 | 0.1886 | 0.1751 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w32 | 0.9957 | 0.9868 | 0.9477 | 0.1845 | 0.1585 | 8/10 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w128 | 0.9957 | 0.9866 | 0.9477 | 0.1888 | 0.1618 | 8/10 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w8 | 0.9957 | 0.9814 | 0.9477 | 0.2985 | 0.3155 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w32 | 0.9957 | 0.9832 | 0.9477 | 0.2607 | 0.2763 | 8/10 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w128 | 0.9957 | 0.9828 | 0.9477 | 0.2689 | 0.2801 | 8/10 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w8 | 0.9957 | 0.9814 | 0.9477 | 0.2982 | 0.2984 | 10/10 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w32 | 0.9957 | 0.9811 | 0.9477 | 0.3046 | 0.3137 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w128 | 0.9957 | 0.981 | 0.9477 | 0.3072 | 0.2988 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w8 | 0.9957 | 0.9778 | 0.9477 | 0.3721 | 0.3454 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w32 | 0.9957 | 0.9786 | 0.9477 | 0.3572 | 0.3361 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w128 | 0.9957 | 0.9778 | 0.9477 | 0.3722 | 0.3463 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w8 | 0.9957 | 0.9733 | 0.9477 | 0.4666 | 0.405 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w32 | 0.9957 | 0.9748 | 0.9477 | 0.4359 | 0.3999 | 9/10 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w128 | 0.9957 | 0.9747 | 0.9477 | 0.4379 | 0.4148 | 9/10 |
| azure_code.csv | 0.65 | hrrn | calib_ps0 | 0.9957 | 0.9669 | 0.9477 | 0.6001 | 0.4914 | 9/10 |
| azure_code.csv | 0.65 | hrrn | calib_ps4 | 0.9957 | 0.9668 | 0.9477 | 0.6016 | 0.5161 | 9/10 |
| azure_code.csv | 0.65 | hrrn | calib_ps16 | 0.9957 | 0.9668 | 0.9477 | 0.6012 | 0.5138 | 9/10 |
| azure_code.csv | 0.65 | hrrn | miscalib_ps4 | 0.9957 | 0.9668 | 0.9477 | 0.6024 | 0.5132 | 9/10 |
| azure_code.csv | 0.85 | shortest | dur_b64_w8 | 0.9459 | 0.8895 | 0.7639 | 0.31 | 0.3266 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b64_w32 | 0.9459 | 0.886 | 0.7639 | 0.3293 | 0.3755 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b64_w128 | 0.9459 | 0.8837 | 0.7639 | 0.3418 | 0.3769 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b128_w8 | 0.9459 | 0.856 | 0.7639 | 0.4939 | 0.4501 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b128_w32 | 0.9459 | 0.8552 | 0.7639 | 0.4986 | 0.4548 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b128_w128 | 0.9459 | 0.8552 | 0.7639 | 0.4987 | 0.4627 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b256_w8 | 0.9459 | 0.835 | 0.7639 | 0.6093 | 0.6005 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b256_w32 | 0.9459 | 0.842 | 0.7639 | 0.5708 | 0.5807 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b256_w128 | 0.9459 | 0.84 | 0.7639 | 0.582 | 0.5991 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b512_w8 | 0.9459 | 0.8191 | 0.7639 | 0.6966 | 0.7509 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b512_w32 | 0.9459 | 0.818 | 0.7639 | 0.7027 | 0.7414 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b512_w128 | 0.9459 | 0.8184 | 0.7639 | 0.7008 | 0.7266 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w8 | 0.9459 | 0.8053 | 0.7639 | 0.7725 | 0.8084 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w32 | 0.9459 | 0.8065 | 0.7639 | 0.7661 | 0.7814 | 10/10 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w128 | 0.9459 | 0.8061 | 0.7639 | 0.7679 | 0.7957 | 10/10 |
| azure_code.csv | 0.85 | shortest | calib_ps0 | 0.9459 | 0.7749 | 0.7639 | 0.9394 | 0.9555 | 10/10 |
| azure_code.csv | 0.85 | shortest | calib_ps4 | 0.9459 | 0.7738 | 0.7639 | 0.9456 | 0.949 | 10/10 |
| azure_code.csv | 0.85 | shortest | calib_ps16 | 0.9459 | 0.7701 | 0.7639 | 0.966 | 0.9649 | 10/10 |
| azure_code.csv | 0.85 | shortest | miscalib_ps4 | 0.9459 | 0.7679 | 0.7639 | 0.9782 | 0.9655 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w8 | 0.9856 | 0.9413 | 0.7639 | 0.1997 | 0.1833 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w32 | 0.9856 | 0.9463 | 0.7639 | 0.1773 | 0.1558 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w128 | 0.9856 | 0.9473 | 0.7639 | 0.1729 | 0.1575 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w8 | 0.9856 | 0.9293 | 0.7639 | 0.2537 | 0.2617 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w32 | 0.9856 | 0.9343 | 0.7639 | 0.2315 | 0.2158 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w128 | 0.9856 | 0.9359 | 0.7639 | 0.2241 | 0.2115 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w8 | 0.9856 | 0.9198 | 0.7639 | 0.2969 | 0.3158 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w32 | 0.9856 | 0.92 | 0.7639 | 0.2957 | 0.3138 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w128 | 0.9856 | 0.9216 | 0.7639 | 0.2887 | 0.3053 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w8 | 0.9856 | 0.9004 | 0.7639 | 0.384 | 0.3963 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w32 | 0.9856 | 0.8996 | 0.7639 | 0.3878 | 0.3891 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w128 | 0.9856 | 0.9026 | 0.7639 | 0.3744 | 0.3772 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w8 | 0.9856 | 0.8921 | 0.7639 | 0.4216 | 0.42 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w32 | 0.9856 | 0.891 | 0.7639 | 0.4265 | 0.4303 | 10/10 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w128 | 0.9856 | 0.8923 | 0.7639 | 0.4207 | 0.423 | 10/10 |
| azure_code.csv | 0.85 | hrrn | calib_ps0 | 0.9856 | 0.8416 | 0.7639 | 0.6492 | 0.6126 | 10/10 |
| azure_code.csv | 0.85 | hrrn | calib_ps4 | 0.9856 | 0.8412 | 0.7639 | 0.6513 | 0.6031 | 10/10 |
| azure_code.csv | 0.85 | hrrn | calib_ps16 | 0.9856 | 0.8436 | 0.7639 | 0.6406 | 0.606 | 10/10 |
| azure_code.csv | 0.85 | hrrn | miscalib_ps4 | 0.9856 | 0.8381 | 0.7639 | 0.6651 | 0.6067 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b64_w8 | 0.9453 | 0.7822 | 0.5362 | 0.3988 | 0.39 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b64_w32 | 0.9453 | 0.7854 | 0.5362 | 0.391 | 0.3926 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b64_w128 | 0.9453 | 0.7917 | 0.5362 | 0.3756 | 0.3636 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b128_w8 | 0.9453 | 0.7325 | 0.5362 | 0.5203 | 0.4931 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b128_w32 | 0.9453 | 0.7382 | 0.5362 | 0.5063 | 0.4677 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b128_w128 | 0.9453 | 0.7469 | 0.5362 | 0.4852 | 0.4351 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b256_w8 | 0.9453 | 0.7074 | 0.5362 | 0.5816 | 0.6083 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b256_w32 | 0.9453 | 0.7068 | 0.5362 | 0.583 | 0.634 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b256_w128 | 0.9453 | 0.7099 | 0.5362 | 0.5754 | 0.6418 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b512_w8 | 0.9453 | 0.6669 | 0.5362 | 0.6805 | 0.6747 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b512_w32 | 0.9453 | 0.6719 | 0.5362 | 0.6684 | 0.6696 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b512_w128 | 0.9453 | 0.668 | 0.5362 | 0.6779 | 0.6936 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w8 | 0.9453 | 0.6392 | 0.5362 | 0.7483 | 0.7868 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w32 | 0.9453 | 0.6366 | 0.5362 | 0.7547 | 0.806 | 10/10 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w128 | 0.9453 | 0.6432 | 0.5362 | 0.7385 | 0.7735 | 10/10 |
| azure_code.csv | 1.0 | shortest | calib_ps0 | 0.9453 | 0.5412 | 0.5362 | 0.9879 | 0.969 | 10/10 |
| azure_code.csv | 1.0 | shortest | calib_ps4 | 0.9453 | 0.5515 | 0.5362 | 0.9628 | 0.9541 | 10/10 |
| azure_code.csv | 1.0 | shortest | calib_ps16 | 0.9453 | 0.5517 | 0.5362 | 0.9622 | 0.969 | 10/10 |
| azure_code.csv | 1.0 | shortest | miscalib_ps4 | 0.9453 | 0.5503 | 0.5362 | 0.9655 | 0.9815 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w8 | 0.9645 | 0.8936 | 0.5362 | 0.1656 | 0.1808 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w32 | 0.9645 | 0.8936 | 0.5362 | 0.1656 | 0.1847 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w128 | 0.9645 | 0.8944 | 0.5362 | 0.1635 | 0.181 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w8 | 0.9645 | 0.8633 | 0.5362 | 0.2362 | 0.2476 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w32 | 0.9645 | 0.8606 | 0.5362 | 0.2426 | 0.2555 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w128 | 0.9645 | 0.8617 | 0.5362 | 0.2401 | 0.252 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w8 | 0.9645 | 0.8385 | 0.5362 | 0.2943 | 0.3234 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w32 | 0.9645 | 0.8384 | 0.5362 | 0.2945 | 0.3077 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w128 | 0.9645 | 0.8407 | 0.5362 | 0.289 | 0.3051 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w8 | 0.9645 | 0.8133 | 0.5362 | 0.353 | 0.3624 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w32 | 0.9645 | 0.8183 | 0.5362 | 0.3413 | 0.341 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w128 | 0.9645 | 0.8177 | 0.5362 | 0.3426 | 0.3437 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w8 | 0.9645 | 0.7953 | 0.5362 | 0.3951 | 0.4181 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w32 | 0.9645 | 0.7962 | 0.5362 | 0.3929 | 0.4256 | 10/10 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w128 | 0.9645 | 0.7991 | 0.5362 | 0.3861 | 0.4172 | 10/10 |
| azure_code.csv | 1.0 | hrrn | calib_ps0 | 0.9645 | 0.6749 | 0.5362 | 0.6763 | 0.6716 | 10/10 |
| azure_code.csv | 1.0 | hrrn | calib_ps4 | 0.9645 | 0.6692 | 0.5362 | 0.6896 | 0.6784 | 10/10 |
| azure_code.csv | 1.0 | hrrn | calib_ps16 | 0.9645 | 0.6783 | 0.5362 | 0.6682 | 0.6568 | 10/10 |
| azure_code.csv | 1.0 | hrrn | miscalib_ps4 | 0.9645 | 0.6668 | 0.5362 | 0.6951 | 0.6677 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b64_w8 | 0.9419 | 0.7178 | 0.2811 | 0.3392 | 0.3375 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b64_w32 | 0.9419 | 0.7321 | 0.2811 | 0.3176 | 0.3082 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b64_w128 | 0.9419 | 0.7434 | 0.2811 | 0.3004 | 0.291 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b128_w8 | 0.9419 | 0.6456 | 0.2811 | 0.4484 | 0.4585 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b128_w32 | 0.9419 | 0.6804 | 0.2811 | 0.3958 | 0.4094 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b128_w128 | 0.9419 | 0.6961 | 0.2811 | 0.3721 | 0.398 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b256_w8 | 0.9419 | 0.6238 | 0.2811 | 0.4814 | 0.5236 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b256_w32 | 0.9419 | 0.6524 | 0.2811 | 0.4381 | 0.4489 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b256_w128 | 0.9419 | 0.6723 | 0.2811 | 0.4079 | 0.4082 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b512_w8 | 0.9419 | 0.6096 | 0.2811 | 0.5029 | 0.487 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b512_w32 | 0.9419 | 0.61 | 0.2811 | 0.5022 | 0.4967 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b512_w128 | 0.9419 | 0.6181 | 0.2811 | 0.49 | 0.4823 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w8 | 0.9419 | 0.5752 | 0.2811 | 0.5549 | 0.5386 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w32 | 0.9419 | 0.5739 | 0.2811 | 0.557 | 0.5332 | 10/10 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w128 | 0.9419 | 0.5737 | 0.2811 | 0.5573 | 0.5379 | 10/10 |
| azure_code.csv | 1.5 | shortest | calib_ps0 | 0.9419 | 0.2942 | 0.2811 | 0.9802 | 0.9798 | 10/10 |
| azure_code.csv | 1.5 | shortest | calib_ps4 | 0.9419 | 0.2928 | 0.2811 | 0.9823 | 0.9821 | 10/10 |
| azure_code.csv | 1.5 | shortest | calib_ps16 | 0.9419 | 0.293 | 0.2811 | 0.9821 | 0.9822 | 10/10 |
| azure_code.csv | 1.5 | shortest | miscalib_ps4 | 0.9419 | 0.2933 | 0.2811 | 0.9816 | 0.983 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w8 | 0.9463 | 0.8435 | 0.2811 | 0.1546 | 0.1774 | 9/10 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w32 | 0.9463 | 0.8361 | 0.2811 | 0.1656 | 0.1865 | 9/10 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w128 | 0.9463 | 0.8365 | 0.2811 | 0.165 | 0.1798 | 9/10 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w8 | 0.9463 | 0.8008 | 0.2811 | 0.2188 | 0.2385 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w32 | 0.9463 | 0.7915 | 0.2811 | 0.2328 | 0.2413 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w128 | 0.9463 | 0.792 | 0.2811 | 0.2319 | 0.2398 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w8 | 0.9463 | 0.7662 | 0.2811 | 0.2707 | 0.2907 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w32 | 0.9463 | 0.7536 | 0.2811 | 0.2898 | 0.2952 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w128 | 0.9463 | 0.7535 | 0.2811 | 0.2898 | 0.2945 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w8 | 0.9463 | 0.7192 | 0.2811 | 0.3414 | 0.3348 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w32 | 0.9463 | 0.7111 | 0.2811 | 0.3537 | 0.3466 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w128 | 0.9463 | 0.7108 | 0.2811 | 0.3541 | 0.3537 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w8 | 0.9463 | 0.6886 | 0.2811 | 0.3874 | 0.39 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w32 | 0.9463 | 0.6837 | 0.2811 | 0.3948 | 0.3922 | 10/10 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w128 | 0.9463 | 0.6845 | 0.2811 | 0.3936 | 0.3924 | 10/10 |
| azure_code.csv | 1.5 | hrrn | calib_ps0 | 0.9463 | 0.4538 | 0.2811 | 0.7404 | 0.7409 | 10/10 |
| azure_code.csv | 1.5 | hrrn | calib_ps4 | 0.9463 | 0.4509 | 0.2811 | 0.7448 | 0.7432 | 10/10 |
| azure_code.csv | 1.5 | hrrn | calib_ps16 | 0.9463 | 0.451 | 0.2811 | 0.7446 | 0.7436 | 10/10 |
| azure_code.csv | 1.5 | hrrn | miscalib_ps4 | 0.9463 | 0.4395 | 0.2811 | 0.7619 | 0.7578 | 10/10 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w8 | 0.9648 | 0.9612 | 0.9537 | 0.3209 | 0.129 | 5/10 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w32 | 0.9648 | 0.9613 | 0.9537 | 0.3158 | 0.129 | 5/10 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w128 | 0.9648 | 0.9612 | 0.9537 | 0.319 | 0.129 | 5/10 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w8 | 0.9648 | 0.9598 | 0.9537 | 0.4489 | 0.2151 | 7/10 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w32 | 0.9648 | 0.9594 | 0.9537 | 0.4817 | 0.3057 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w128 | 0.9648 | 0.9594 | 0.9537 | 0.4814 | 0.3057 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w8 | 0.9648 | 0.958 | 0.9537 | 0.614 | 0.5396 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w32 | 0.9648 | 0.9581 | 0.9537 | 0.5972 | 0.5252 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w128 | 0.9648 | 0.9581 | 0.9537 | 0.5985 | 0.5324 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w8 | 0.9648 | 0.9578 | 0.9537 | 0.6303 | 0.5756 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w32 | 0.9648 | 0.9579 | 0.9537 | 0.6174 | 0.6115 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w128 | 0.9648 | 0.9576 | 0.9537 | 0.6444 | 0.7554 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w8 | 0.9648 | 0.958 | 0.9537 | 0.6122 | 0.5805 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w32 | 0.9648 | 0.9576 | 0.9537 | 0.6417 | 0.6475 | 8/10 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w128 | 0.9648 | 0.9576 | 0.9537 | 0.6475 | 0.6475 | 8/10 |
| azure_conv.csv | 0.65 | shortest | calib_ps0 | 0.9648 | 0.9581 | 0.9537 | 0.5969 | 0.5971 | 7/10 |
| azure_conv.csv | 0.65 | shortest | calib_ps4 | 0.9648 | 0.9585 | 0.9537 | 0.5608 | 0.5057 | 7/10 |
| azure_conv.csv | 0.65 | shortest | calib_ps16 | 0.9648 | 0.9587 | 0.9537 | 0.547 | 0.5094 | 7/10 |
| azure_conv.csv | 0.65 | shortest | miscalib_ps4 | 0.9648 | 0.9581 | 0.9537 | 0.6043 | 0.6774 | 7/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w8 | 0.9774 | 0.9752 | 0.9537 | 0.0954 | 0.0532 | 6/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w32 | 0.9774 | 0.9747 | 0.9537 | 0.1145 | 0.0567 | 8/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w128 | 0.9774 | 0.9747 | 0.9537 | 0.1145 | 0.0567 | 8/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w8 | 0.9774 | 0.9733 | 0.9537 | 0.1717 | 0.1364 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w32 | 0.9774 | 0.9734 | 0.9537 | 0.1681 | 0.1531 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w128 | 0.9774 | 0.9734 | 0.9537 | 0.1688 | 0.1601 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w8 | 0.9774 | 0.972 | 0.9537 | 0.2303 | 0.2339 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w32 | 0.9774 | 0.9724 | 0.9537 | 0.2133 | 0.1808 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w128 | 0.9774 | 0.9722 | 0.9537 | 0.2196 | 0.1876 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w8 | 0.9774 | 0.9716 | 0.9537 | 0.2458 | 0.2636 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w32 | 0.9774 | 0.9718 | 0.9537 | 0.2356 | 0.2382 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w128 | 0.9774 | 0.972 | 0.9537 | 0.2298 | 0.2382 | 9/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w8 | 0.9774 | 0.9713 | 0.9537 | 0.2586 | 0.2552 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w32 | 0.9774 | 0.9711 | 0.9537 | 0.2678 | 0.2959 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w128 | 0.9774 | 0.9711 | 0.9537 | 0.2645 | 0.2959 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | calib_ps0 | 0.9774 | 0.971 | 0.9537 | 0.2714 | 0.3016 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | calib_ps4 | 0.9774 | 0.9709 | 0.9537 | 0.2767 | 0.2869 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | calib_ps16 | 0.9774 | 0.9712 | 0.9537 | 0.2602 | 0.2863 | 10/10 |
| azure_conv.csv | 0.65 | hrrn | miscalib_ps4 | 0.9774 | 0.9716 | 0.9537 | 0.2437 | 0.2564 | 9/10 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w8 | 0.873 | 0.8621 | 0.8354 | 0.2884 | 0.1926 | 8/10 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w32 | 0.873 | 0.8601 | 0.8354 | 0.3427 | 0.274 | 9/10 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w128 | 0.873 | 0.8603 | 0.8354 | 0.3375 | 0.2224 | 9/10 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w8 | 0.873 | 0.8594 | 0.8354 | 0.3605 | 0.1788 | 9/10 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w32 | 0.873 | 0.8573 | 0.8354 | 0.417 | 0.3335 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w128 | 0.873 | 0.8568 | 0.8354 | 0.4303 | 0.3633 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w8 | 0.873 | 0.8514 | 0.8354 | 0.5729 | 0.493 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w32 | 0.873 | 0.8532 | 0.8354 | 0.5253 | 0.4237 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w128 | 0.873 | 0.8522 | 0.8354 | 0.5535 | 0.5258 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w8 | 0.873 | 0.8538 | 0.8354 | 0.5096 | 0.3842 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w32 | 0.873 | 0.8546 | 0.8354 | 0.4899 | 0.3765 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w128 | 0.873 | 0.8528 | 0.8354 | 0.538 | 0.4556 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w8 | 0.873 | 0.8522 | 0.8354 | 0.5529 | 0.4177 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w32 | 0.873 | 0.8539 | 0.8354 | 0.5086 | 0.3459 | 10/10 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w128 | 0.873 | 0.8524 | 0.8354 | 0.5476 | 0.4358 | 10/10 |
| azure_conv.csv | 0.85 | shortest | calib_ps0 | 0.873 | 0.849 | 0.8354 | 0.6373 | 0.5901 | 10/10 |
| azure_conv.csv | 0.85 | shortest | calib_ps4 | 0.873 | 0.8486 | 0.8354 | 0.6481 | 0.5385 | 10/10 |
| azure_conv.csv | 0.85 | shortest | calib_ps16 | 0.873 | 0.8492 | 0.8354 | 0.6334 | 0.5512 | 10/10 |
| azure_conv.csv | 0.85 | shortest | miscalib_ps4 | 0.873 | 0.8463 | 0.8354 | 0.7102 | 0.6127 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w8 | 0.918 | 0.9096 | 0.8354 | 0.102 | 0.128 | 9/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w32 | 0.918 | 0.9112 | 0.8354 | 0.0817 | 0.0588 | 9/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w128 | 0.918 | 0.912 | 0.8354 | 0.0725 | 0.0631 | 9/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w8 | 0.918 | 0.9069 | 0.8354 | 0.1344 | 0.1668 | 9/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w32 | 0.918 | 0.9072 | 0.8354 | 0.1307 | 0.1385 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w128 | 0.918 | 0.9073 | 0.8354 | 0.1299 | 0.1363 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w8 | 0.918 | 0.9018 | 0.8354 | 0.1955 | 0.1857 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w32 | 0.918 | 0.9013 | 0.8354 | 0.2021 | 0.2042 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w128 | 0.918 | 0.9006 | 0.8354 | 0.2103 | 0.1979 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w8 | 0.918 | 0.9003 | 0.8354 | 0.2142 | 0.2265 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w32 | 0.918 | 0.9011 | 0.8354 | 0.2047 | 0.2093 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w128 | 0.918 | 0.9012 | 0.8354 | 0.2034 | 0.1977 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w8 | 0.918 | 0.9005 | 0.8354 | 0.2114 | 0.2287 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w32 | 0.918 | 0.8996 | 0.8354 | 0.2221 | 0.2234 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w128 | 0.918 | 0.8994 | 0.8354 | 0.225 | 0.2317 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | calib_ps0 | 0.918 | 0.8977 | 0.8354 | 0.2454 | 0.2516 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | calib_ps4 | 0.918 | 0.8974 | 0.8354 | 0.2497 | 0.2288 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | calib_ps16 | 0.918 | 0.8976 | 0.8354 | 0.2464 | 0.2296 | 10/10 |
| azure_conv.csv | 0.85 | hrrn | miscalib_ps4 | 0.918 | 0.8979 | 0.8354 | 0.2434 | 0.2517 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w8 | 0.7378 | 0.6864 | 0.643 | 0.5425 | 0.5764 | 9/10 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w32 | 0.7378 | 0.6867 | 0.643 | 0.5387 | 0.5761 | 9/10 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w128 | 0.7378 | 0.6867 | 0.643 | 0.5387 | 0.5522 | 9/10 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w8 | 0.7378 | 0.687 | 0.643 | 0.5356 | 0.4822 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w32 | 0.7378 | 0.6881 | 0.643 | 0.5243 | 0.5051 | 9/10 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w128 | 0.7378 | 0.6866 | 0.643 | 0.5407 | 0.5288 | 9/10 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w8 | 0.7378 | 0.6827 | 0.643 | 0.5814 | 0.5994 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w32 | 0.7378 | 0.6824 | 0.643 | 0.5848 | 0.5835 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w128 | 0.7378 | 0.6814 | 0.643 | 0.5951 | 0.574 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w8 | 0.7378 | 0.6807 | 0.643 | 0.6026 | 0.5853 | 9/10 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w32 | 0.7378 | 0.6813 | 0.643 | 0.5957 | 0.5943 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w128 | 0.7378 | 0.6803 | 0.643 | 0.6066 | 0.5811 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w8 | 0.7378 | 0.6784 | 0.643 | 0.6263 | 0.6031 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w32 | 0.7378 | 0.6783 | 0.643 | 0.6277 | 0.5602 | 10/10 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w128 | 0.7378 | 0.6767 | 0.643 | 0.6451 | 0.559 | 10/10 |
| azure_conv.csv | 1.0 | shortest | calib_ps0 | 0.7378 | 0.6681 | 0.643 | 0.7358 | 0.7921 | 10/10 |
| azure_conv.csv | 1.0 | shortest | calib_ps4 | 0.7378 | 0.6709 | 0.643 | 0.7054 | 0.7434 | 10/10 |
| azure_conv.csv | 1.0 | shortest | calib_ps16 | 0.7378 | 0.6709 | 0.643 | 0.7061 | 0.7346 | 10/10 |
| azure_conv.csv | 1.0 | shortest | miscalib_ps4 | 0.7378 | 0.6723 | 0.643 | 0.6913 | 0.7246 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w8 | 0.8363 | 0.8159 | 0.643 | 0.1056 | 0.0898 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w32 | 0.8363 | 0.8157 | 0.643 | 0.1064 | 0.0913 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w128 | 0.8363 | 0.8155 | 0.643 | 0.1074 | 0.0955 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w8 | 0.8363 | 0.8093 | 0.643 | 0.1395 | 0.135 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w32 | 0.8363 | 0.808 | 0.643 | 0.1465 | 0.1407 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w128 | 0.8363 | 0.8082 | 0.643 | 0.1451 | 0.1421 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w8 | 0.8363 | 0.7999 | 0.643 | 0.1883 | 0.1909 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w32 | 0.8363 | 0.801 | 0.643 | 0.1825 | 0.1869 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w128 | 0.8363 | 0.8018 | 0.643 | 0.1785 | 0.187 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w8 | 0.8363 | 0.7972 | 0.643 | 0.2022 | 0.2035 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w32 | 0.8363 | 0.7974 | 0.643 | 0.201 | 0.1997 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w128 | 0.8363 | 0.797 | 0.643 | 0.2032 | 0.2017 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w8 | 0.8363 | 0.7937 | 0.643 | 0.2202 | 0.236 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w32 | 0.8363 | 0.7948 | 0.643 | 0.2146 | 0.2254 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w128 | 0.8363 | 0.794 | 0.643 | 0.2187 | 0.2204 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | calib_ps0 | 0.8363 | 0.7891 | 0.643 | 0.2439 | 0.2393 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | calib_ps4 | 0.8363 | 0.7911 | 0.643 | 0.234 | 0.2404 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | calib_ps16 | 0.8363 | 0.7926 | 0.643 | 0.2263 | 0.2284 | 10/10 |
| azure_conv.csv | 1.0 | hrrn | miscalib_ps4 | 0.8363 | 0.792 | 0.643 | 0.229 | 0.2364 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w8 | 0.586 | 0.5298 | 0.4558 | 0.4315 | 0.4118 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w32 | 0.586 | 0.5302 | 0.4558 | 0.4284 | 0.3995 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w128 | 0.586 | 0.5306 | 0.4558 | 0.4255 | 0.3939 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w8 | 0.586 | 0.5243 | 0.4558 | 0.4735 | 0.4453 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w32 | 0.586 | 0.5247 | 0.4558 | 0.4711 | 0.455 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w128 | 0.586 | 0.5244 | 0.4558 | 0.4731 | 0.4539 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w8 | 0.586 | 0.521 | 0.4558 | 0.4995 | 0.5005 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w32 | 0.586 | 0.5213 | 0.4558 | 0.4966 | 0.4949 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w128 | 0.586 | 0.5209 | 0.4558 | 0.5001 | 0.5023 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w8 | 0.586 | 0.5201 | 0.4558 | 0.5059 | 0.5208 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w32 | 0.586 | 0.5207 | 0.4558 | 0.5018 | 0.5029 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w128 | 0.586 | 0.5201 | 0.4558 | 0.5061 | 0.5098 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w8 | 0.586 | 0.5193 | 0.4558 | 0.5121 | 0.5195 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w32 | 0.586 | 0.5205 | 0.4558 | 0.5033 | 0.5102 | 10/10 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w128 | 0.586 | 0.5202 | 0.4558 | 0.5051 | 0.5022 | 10/10 |
| azure_conv.csv | 1.5 | shortest | calib_ps0 | 0.586 | 0.5076 | 0.4558 | 0.6021 | 0.575 | 10/10 |
| azure_conv.csv | 1.5 | shortest | calib_ps4 | 0.586 | 0.5079 | 0.4558 | 0.5997 | 0.5545 | 10/10 |
| azure_conv.csv | 1.5 | shortest | calib_ps16 | 0.586 | 0.5081 | 0.4558 | 0.5981 | 0.5598 | 10/10 |
| azure_conv.csv | 1.5 | shortest | miscalib_ps4 | 0.586 | 0.5116 | 0.4558 | 0.5712 | 0.5429 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w8 | 0.7103 | 0.6761 | 0.4558 | 0.1342 | 0.1266 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w32 | 0.7103 | 0.6745 | 0.4558 | 0.1406 | 0.1336 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w128 | 0.7103 | 0.6736 | 0.4558 | 0.144 | 0.1393 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w8 | 0.7103 | 0.6651 | 0.4558 | 0.1775 | 0.1775 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w32 | 0.7103 | 0.6631 | 0.4558 | 0.1854 | 0.1846 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w128 | 0.7103 | 0.6625 | 0.4558 | 0.1876 | 0.1911 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w8 | 0.7103 | 0.6538 | 0.4558 | 0.2219 | 0.2133 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w32 | 0.7103 | 0.6539 | 0.4558 | 0.2216 | 0.2142 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w128 | 0.7103 | 0.6536 | 0.4558 | 0.2228 | 0.2174 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w8 | 0.7103 | 0.6494 | 0.4558 | 0.2395 | 0.2324 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w32 | 0.7103 | 0.649 | 0.4558 | 0.2407 | 0.231 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w128 | 0.7103 | 0.6493 | 0.4558 | 0.2396 | 0.2288 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w8 | 0.7103 | 0.6467 | 0.4558 | 0.2497 | 0.2414 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w32 | 0.7103 | 0.6459 | 0.4558 | 0.2531 | 0.2436 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w128 | 0.7103 | 0.646 | 0.4558 | 0.2527 | 0.2468 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | calib_ps0 | 0.7103 | 0.6391 | 0.4558 | 0.2797 | 0.2667 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | calib_ps4 | 0.7103 | 0.6398 | 0.4558 | 0.2769 | 0.27 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | calib_ps16 | 0.7103 | 0.6405 | 0.4558 | 0.2741 | 0.2775 | 10/10 |
| azure_conv.csv | 1.5 | hrrn | miscalib_ps4 | 0.7103 | 0.6384 | 0.4558 | 0.2824 | 0.2764 | 10/10 |

## 八、预测器质量

| trace | ρ | policy | 配置 | MAE(ms) | Spearman |
| --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | hrrn | calib_ps0 | 37.43 | 0.9128 |
| azure_code.csv | 0.65 | hrrn | calib_ps16 | 34.114 | 0.9301 |
| azure_code.csv | 0.65 | hrrn | calib_ps4 | 34.335 | 0.9273 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w128 | 66.905 | 0.8621 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w32 | 66.895 | 0.8622 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w8 | 67.505 | 0.8577 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w128 | 86.732 | 0.707 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w32 | 86.751 | 0.7083 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w8 | 88.492 | 0.6948 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w128 | 79.074 | 0.7957 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w32 | 78.966 | 0.7962 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w8 | 79.965 | 0.7876 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w128 | 71.066 | 0.8467 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w32 | 70.99 | 0.847 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w8 | 71.6 | 0.8405 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w128 | 95.808 | 0.5785 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w32 | 96.21 | 0.5777 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w8 | 98.662 | 0.5638 |
| azure_code.csv | 0.65 | hrrn | miscalib_ps4 | 43.408 | 0.9263 |
| azure_code.csv | 0.65 | hrrn | ref_flat | 134.361 | 0.2208 |
| azure_code.csv | 0.65 | shortest | calib_ps0 | 37.44 | 0.9128 |
| azure_code.csv | 0.65 | shortest | calib_ps16 | 34.114 | 0.9301 |
| azure_code.csv | 0.65 | shortest | calib_ps4 | 34.338 | 0.9273 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w128 | 66.909 | 0.8618 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w32 | 66.889 | 0.862 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w8 | 67.501 | 0.8576 |
| azure_code.csv | 0.65 | shortest | dur_b128_w128 | 86.674 | 0.7077 |
| azure_code.csv | 0.65 | shortest | dur_b128_w32 | 86.71 | 0.7087 |
| azure_code.csv | 0.65 | shortest | dur_b128_w8 | 88.456 | 0.696 |
| azure_code.csv | 0.65 | shortest | dur_b256_w128 | 79.057 | 0.7962 |
| azure_code.csv | 0.65 | shortest | dur_b256_w32 | 78.956 | 0.7966 |
| azure_code.csv | 0.65 | shortest | dur_b256_w8 | 80.02 | 0.788 |
| azure_code.csv | 0.65 | shortest | dur_b512_w128 | 71.109 | 0.8464 |
| azure_code.csv | 0.65 | shortest | dur_b512_w32 | 71.036 | 0.8468 |
| azure_code.csv | 0.65 | shortest | dur_b512_w8 | 71.621 | 0.8402 |
| azure_code.csv | 0.65 | shortest | dur_b64_w128 | 95.753 | 0.5791 |
| azure_code.csv | 0.65 | shortest | dur_b64_w32 | 96.142 | 0.5787 |
| azure_code.csv | 0.65 | shortest | dur_b64_w8 | 98.521 | 0.5664 |
| azure_code.csv | 0.65 | shortest | miscalib_ps4 | 43.408 | 0.9263 |
| azure_code.csv | 0.65 | shortest | ref_flat | 134.504 | 0.2206 |
| azure_code.csv | 0.85 | hrrn | calib_ps0 | 37.488 | 0.913 |
| azure_code.csv | 0.85 | hrrn | calib_ps16 | 34.115 | 0.9301 |
| azure_code.csv | 0.85 | hrrn | calib_ps4 | 34.338 | 0.9273 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w128 | 67.356 | 0.861 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w32 | 67.319 | 0.8613 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w8 | 67.889 | 0.8573 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w128 | 86.788 | 0.708 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w32 | 86.743 | 0.7092 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w8 | 88.472 | 0.6962 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w128 | 79.375 | 0.7962 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w32 | 79.22 | 0.7968 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w8 | 80.135 | 0.7888 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w128 | 71.485 | 0.845 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w32 | 71.369 | 0.8456 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w8 | 71.973 | 0.8394 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w128 | 95.714 | 0.5819 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w32 | 95.92 | 0.581 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w8 | 97.973 | 0.5706 |
| azure_code.csv | 0.85 | hrrn | miscalib_ps4 | 43.394 | 0.9264 |
| azure_code.csv | 0.85 | hrrn | ref_flat | 133.653 | 0.2215 |
| azure_code.csv | 0.85 | shortest | calib_ps0 | 37.455 | 0.913 |
| azure_code.csv | 0.85 | shortest | calib_ps16 | 34.111 | 0.9301 |
| azure_code.csv | 0.85 | shortest | calib_ps4 | 34.324 | 0.9274 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w128 | 67.233 | 0.8609 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w32 | 67.158 | 0.8613 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w8 | 67.642 | 0.8576 |
| azure_code.csv | 0.85 | shortest | dur_b128_w128 | 86.731 | 0.709 |
| azure_code.csv | 0.85 | shortest | dur_b128_w32 | 86.644 | 0.7101 |
| azure_code.csv | 0.85 | shortest | dur_b128_w8 | 88.354 | 0.6981 |
| azure_code.csv | 0.85 | shortest | dur_b256_w128 | 79.215 | 0.7961 |
| azure_code.csv | 0.85 | shortest | dur_b256_w32 | 79.165 | 0.7963 |
| azure_code.csv | 0.85 | shortest | dur_b256_w8 | 80.139 | 0.7881 |
| azure_code.csv | 0.85 | shortest | dur_b512_w128 | 71.329 | 0.845 |
| azure_code.csv | 0.85 | shortest | dur_b512_w32 | 71.204 | 0.8458 |
| azure_code.csv | 0.85 | shortest | dur_b512_w8 | 71.589 | 0.8406 |
| azure_code.csv | 0.85 | shortest | dur_b64_w128 | 95.595 | 0.583 |
| azure_code.csv | 0.85 | shortest | dur_b64_w32 | 95.819 | 0.5827 |
| azure_code.csv | 0.85 | shortest | dur_b64_w8 | 97.955 | 0.5688 |
| azure_code.csv | 0.85 | shortest | miscalib_ps4 | 43.406 | 0.9264 |
| azure_code.csv | 0.85 | shortest | ref_flat | 134.128 | 0.219 |
| azure_code.csv | 1.0 | hrrn | calib_ps0 | 37.402 | 0.913 |
| azure_code.csv | 1.0 | hrrn | calib_ps16 | 34.109 | 0.9301 |
| azure_code.csv | 1.0 | hrrn | calib_ps4 | 34.322 | 0.9274 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w128 | 67.4 | 0.8594 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w32 | 67.326 | 0.8597 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w8 | 67.921 | 0.856 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w128 | 86.92 | 0.7085 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w32 | 86.806 | 0.7096 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w8 | 88.571 | 0.6914 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w128 | 79.32 | 0.7959 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w32 | 79.139 | 0.7964 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w8 | 80.015 | 0.7873 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w128 | 71.5 | 0.8437 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w32 | 71.361 | 0.8443 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w8 | 71.977 | 0.8376 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w128 | 95.677 | 0.5829 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w32 | 95.956 | 0.5815 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w8 | 98.069 | 0.5652 |
| azure_code.csv | 1.0 | hrrn | miscalib_ps4 | 43.407 | 0.9264 |
| azure_code.csv | 1.0 | hrrn | ref_flat | 133.322 | 0.2191 |
| azure_code.csv | 1.0 | shortest | calib_ps0 | 37.351 | 0.9131 |
| azure_code.csv | 1.0 | shortest | calib_ps16 | 34.108 | 0.9302 |
| azure_code.csv | 1.0 | shortest | calib_ps4 | 34.312 | 0.9274 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w128 | 67.517 | 0.8592 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w32 | 67.413 | 0.8598 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w8 | 67.941 | 0.8557 |
| azure_code.csv | 1.0 | shortest | dur_b128_w128 | 86.972 | 0.7089 |
| azure_code.csv | 1.0 | shortest | dur_b128_w32 | 86.749 | 0.7103 |
| azure_code.csv | 1.0 | shortest | dur_b128_w8 | 88.73 | 0.6898 |
| azure_code.csv | 1.0 | shortest | dur_b256_w128 | 79.446 | 0.7953 |
| azure_code.csv | 1.0 | shortest | dur_b256_w32 | 79.248 | 0.7965 |
| azure_code.csv | 1.0 | shortest | dur_b256_w8 | 80.629 | 0.7843 |
| azure_code.csv | 1.0 | shortest | dur_b512_w128 | 71.796 | 0.8431 |
| azure_code.csv | 1.0 | shortest | dur_b512_w32 | 71.627 | 0.844 |
| azure_code.csv | 1.0 | shortest | dur_b512_w8 | 72.186 | 0.8362 |
| azure_code.csv | 1.0 | shortest | dur_b64_w128 | 95.539 | 0.5828 |
| azure_code.csv | 1.0 | shortest | dur_b64_w32 | 95.683 | 0.5822 |
| azure_code.csv | 1.0 | shortest | dur_b64_w8 | 97.773 | 0.5633 |
| azure_code.csv | 1.0 | shortest | miscalib_ps4 | 43.404 | 0.9265 |
| azure_code.csv | 1.0 | shortest | ref_flat | 134.262 | 0.2193 |
| azure_code.csv | 1.5 | hrrn | calib_ps0 | 37.284 | 0.9132 |
| azure_code.csv | 1.5 | hrrn | calib_ps16 | 34.117 | 0.9301 |
| azure_code.csv | 1.5 | hrrn | calib_ps4 | 34.32 | 0.9275 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w128 | 68.643 | 0.8544 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w32 | 68.622 | 0.8548 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w8 | 69.217 | 0.8446 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w128 | 87.495 | 0.7052 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w32 | 87.413 | 0.7062 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w8 | 89.011 | 0.6864 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w128 | 80.363 | 0.7904 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w32 | 80.434 | 0.7901 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w8 | 81.551 | 0.7731 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w128 | 72.808 | 0.8376 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w32 | 72.772 | 0.8366 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w8 | 73.655 | 0.8224 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w128 | 95.59 | 0.5785 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w32 | 95.61 | 0.5818 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w8 | 97.337 | 0.5637 |
| azure_code.csv | 1.5 | hrrn | miscalib_ps4 | 43.389 | 0.9264 |
| azure_code.csv | 1.5 | hrrn | ref_flat | 134.132 | 0.2242 |
| azure_code.csv | 1.5 | shortest | calib_ps0 | 36.974 | 0.9132 |
| azure_code.csv | 1.5 | shortest | calib_ps16 | 34.138 | 0.9301 |
| azure_code.csv | 1.5 | shortest | calib_ps4 | 34.369 | 0.9275 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w128 | 69.432 | 0.8469 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w32 | 69.418 | 0.8463 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w8 | 70.601 | 0.8306 |
| azure_code.csv | 1.5 | shortest | dur_b128_w128 | 88.181 | 0.6992 |
| azure_code.csv | 1.5 | shortest | dur_b128_w32 | 88.096 | 0.6983 |
| azure_code.csv | 1.5 | shortest | dur_b128_w8 | 89.564 | 0.6871 |
| azure_code.csv | 1.5 | shortest | dur_b256_w128 | 81.585 | 0.7824 |
| azure_code.csv | 1.5 | shortest | dur_b256_w32 | 81.649 | 0.7804 |
| azure_code.csv | 1.5 | shortest | dur_b256_w8 | 82.434 | 0.7631 |
| azure_code.csv | 1.5 | shortest | dur_b512_w128 | 74.116 | 0.8306 |
| azure_code.csv | 1.5 | shortest | dur_b512_w32 | 74.072 | 0.8294 |
| azure_code.csv | 1.5 | shortest | dur_b512_w8 | 75.004 | 0.8086 |
| azure_code.csv | 1.5 | shortest | dur_b64_w128 | 95.473 | 0.5773 |
| azure_code.csv | 1.5 | shortest | dur_b64_w32 | 95.515 | 0.5778 |
| azure_code.csv | 1.5 | shortest | dur_b64_w8 | 98.416 | 0.5661 |
| azure_code.csv | 1.5 | shortest | miscalib_ps4 | 43.692 | 0.9265 |
| azure_code.csv | 1.5 | shortest | ref_flat | 130.136 | 0.2282 |
| azure_conv.csv | 0.65 | hrrn | calib_ps0 | 177.027 | 0.9055 |
| azure_conv.csv | 0.65 | hrrn | calib_ps16 | 168.021 | 0.9077 |
| azure_conv.csv | 0.65 | hrrn | calib_ps4 | 169.858 | 0.907 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w128 | 209.303 | 0.857 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w32 | 210.485 | 0.8575 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w8 | 215.301 | 0.861 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w128 | 262.764 | 0.7839 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w32 | 264.179 | 0.7853 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w8 | 268.502 | 0.791 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w128 | 236.146 | 0.816 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w32 | 237.543 | 0.8158 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w8 | 241.947 | 0.8208 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w128 | 219.627 | 0.8403 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w32 | 220.894 | 0.8408 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w8 | 225.829 | 0.8446 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w128 | 290.336 | 0.7537 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w32 | 292.008 | 0.7547 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w8 | 295.279 | 0.7608 |
| azure_conv.csv | 0.65 | hrrn | miscalib_ps4 | 196.4 | 0.9068 |
| azure_conv.csv | 0.65 | hrrn | ref_flat | 344.88 | 0.6674 |
| azure_conv.csv | 0.65 | shortest | calib_ps0 | 176.914 | 0.9056 |
| azure_conv.csv | 0.65 | shortest | calib_ps16 | 167.984 | 0.9078 |
| azure_conv.csv | 0.65 | shortest | calib_ps4 | 169.815 | 0.9071 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w128 | 209.57 | 0.8567 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w32 | 210.731 | 0.8572 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w8 | 215.382 | 0.8609 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w128 | 262.885 | 0.7839 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w32 | 264.337 | 0.7852 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w8 | 268.798 | 0.7907 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w128 | 236.316 | 0.8156 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w32 | 237.759 | 0.8155 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w8 | 242.076 | 0.8205 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w128 | 219.79 | 0.84 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w32 | 221.06 | 0.8405 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w8 | 225.919 | 0.8446 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w128 | 289.99 | 0.7542 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w32 | 291.701 | 0.7551 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w8 | 295.591 | 0.7605 |
| azure_conv.csv | 0.65 | shortest | miscalib_ps4 | 196.419 | 0.9068 |
| azure_conv.csv | 0.65 | shortest | ref_flat | 345.191 | 0.6669 |
| azure_conv.csv | 0.85 | hrrn | calib_ps0 | 177.016 | 0.9061 |
| azure_conv.csv | 0.85 | hrrn | calib_ps16 | 167.948 | 0.9084 |
| azure_conv.csv | 0.85 | hrrn | calib_ps4 | 169.791 | 0.9078 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w128 | 209.918 | 0.8558 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w32 | 210.972 | 0.8562 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w8 | 215.6 | 0.8598 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w128 | 262.334 | 0.7824 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w32 | 263.858 | 0.7837 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w8 | 268.606 | 0.7886 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w128 | 236.549 | 0.8138 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w32 | 238.035 | 0.8137 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w8 | 242.388 | 0.8187 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w128 | 219.949 | 0.8392 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w32 | 221.215 | 0.8395 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w8 | 225.827 | 0.8431 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w128 | 290.153 | 0.7521 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w32 | 292.01 | 0.753 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w8 | 295.817 | 0.7582 |
| azure_conv.csv | 0.85 | hrrn | miscalib_ps4 | 196.476 | 0.907 |
| azure_conv.csv | 0.85 | hrrn | ref_flat | 345.408 | 0.6672 |
| azure_conv.csv | 0.85 | shortest | calib_ps0 | 177.041 | 0.9063 |
| azure_conv.csv | 0.85 | shortest | calib_ps16 | 167.855 | 0.9087 |
| azure_conv.csv | 0.85 | shortest | calib_ps4 | 169.606 | 0.9081 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w128 | 210.586 | 0.8552 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w32 | 211.68 | 0.8555 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w8 | 216.599 | 0.859 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w128 | 261.82 | 0.7823 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w32 | 263.51 | 0.7835 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w8 | 268.964 | 0.7877 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w128 | 237.063 | 0.8132 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w32 | 238.305 | 0.8137 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w8 | 243.049 | 0.8178 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w128 | 220.656 | 0.8382 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w32 | 221.909 | 0.8385 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w8 | 226.968 | 0.842 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w128 | 289.665 | 0.7526 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w32 | 291.577 | 0.7535 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w8 | 296.07 | 0.7585 |
| azure_conv.csv | 0.85 | shortest | miscalib_ps4 | 196.428 | 0.9072 |
| azure_conv.csv | 0.85 | shortest | ref_flat | 346.045 | 0.6655 |
| azure_conv.csv | 1.0 | hrrn | calib_ps0 | 177.314 | 0.906 |
| azure_conv.csv | 1.0 | hrrn | calib_ps16 | 168.037 | 0.9081 |
| azure_conv.csv | 1.0 | hrrn | calib_ps4 | 169.884 | 0.9076 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w128 | 210.231 | 0.8553 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w32 | 211.284 | 0.8557 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w8 | 216.604 | 0.8591 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w128 | 261.546 | 0.7827 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w32 | 263.303 | 0.7838 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w8 | 268.13 | 0.7881 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w128 | 236.174 | 0.8141 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w32 | 237.585 | 0.8143 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w8 | 242.29 | 0.8187 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w128 | 220.332 | 0.8386 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w32 | 221.514 | 0.8389 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w8 | 226.123 | 0.8426 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w128 | 288.364 | 0.7526 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w32 | 290.394 | 0.7537 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w8 | 294.293 | 0.7586 |
| azure_conv.csv | 1.0 | hrrn | miscalib_ps4 | 196.556 | 0.9072 |
| azure_conv.csv | 1.0 | hrrn | ref_flat | 345.977 | 0.6653 |
| azure_conv.csv | 1.0 | shortest | calib_ps0 | 177.456 | 0.9057 |
| azure_conv.csv | 1.0 | shortest | calib_ps16 | 167.831 | 0.9083 |
| azure_conv.csv | 1.0 | shortest | calib_ps4 | 169.681 | 0.908 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w128 | 210.751 | 0.8545 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w32 | 211.807 | 0.8545 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w8 | 216.68 | 0.8578 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w128 | 261.427 | 0.7818 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w32 | 263.102 | 0.7833 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w8 | 268.296 | 0.7887 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w128 | 236.271 | 0.8131 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w32 | 237.771 | 0.8135 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w8 | 243.036 | 0.8169 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w128 | 221.03 | 0.8375 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w32 | 222.326 | 0.838 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w8 | 227.423 | 0.8413 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w128 | 287.998 | 0.7528 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w32 | 290.215 | 0.7532 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w8 | 295.571 | 0.7591 |
| azure_conv.csv | 1.0 | shortest | miscalib_ps4 | 197.013 | 0.9074 |
| azure_conv.csv | 1.0 | shortest | ref_flat | 346.349 | 0.6651 |
| azure_conv.csv | 1.5 | hrrn | calib_ps0 | 176.76 | 0.9054 |
| azure_conv.csv | 1.5 | hrrn | calib_ps16 | 167.958 | 0.9082 |
| azure_conv.csv | 1.5 | hrrn | calib_ps4 | 169.827 | 0.9074 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w128 | 209.153 | 0.8557 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w32 | 210.278 | 0.8559 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w8 | 216.313 | 0.8585 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w128 | 250.13 | 0.7944 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w32 | 251.529 | 0.795 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w8 | 259.227 | 0.7974 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w128 | 229.647 | 0.8218 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w32 | 231.168 | 0.821 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w8 | 236.188 | 0.8249 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w128 | 216.891 | 0.8406 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w32 | 217.97 | 0.8412 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w8 | 223.02 | 0.8465 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w128 | 277.003 | 0.7674 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w32 | 278.392 | 0.7673 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w8 | 284.368 | 0.7703 |
| azure_conv.csv | 1.5 | hrrn | miscalib_ps4 | 196.776 | 0.907 |
| azure_conv.csv | 1.5 | hrrn | ref_flat | 344.291 | 0.6647 |
| azure_conv.csv | 1.5 | shortest | calib_ps0 | 176.736 | 0.9053 |
| azure_conv.csv | 1.5 | shortest | calib_ps16 | 167.287 | 0.9091 |
| azure_conv.csv | 1.5 | shortest | calib_ps4 | 168.488 | 0.9088 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w128 | 209.665 | 0.8574 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w32 | 210.618 | 0.8581 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w8 | 216.801 | 0.8597 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w128 | 246.582 | 0.8048 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w32 | 247.753 | 0.8035 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w8 | 253.028 | 0.8037 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w128 | 226.624 | 0.829 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w32 | 227.672 | 0.8283 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w8 | 233.086 | 0.8279 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w128 | 215.863 | 0.8454 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w32 | 217.178 | 0.8456 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w8 | 223.235 | 0.8461 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w128 | 271.13 | 0.7777 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w32 | 271.916 | 0.7769 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w8 | 275.821 | 0.7787 |
| azure_conv.csv | 1.5 | shortest | miscalib_ps4 | 197.244 | 0.9077 |
| azure_conv.csv | 1.5 | shortest | ref_flat | 343.365 | 0.665 |

## 九、计数器

| trace | ρ | policy | 配置 | 预测次数 | 键命中 | 全局回退 | 先验回退 | 冷启动 | 键数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| azure_code.csv | 0.65 | hrrn | calib_ps0 | 1228.6 | 918.4 | None | 310.2 | None | 116.6 |
| azure_code.csv | 0.65 | hrrn | calib_ps16 | 1227.6 | 917.2 | None | 310.4 | None | 116.6 |
| azure_code.csv | 0.65 | hrrn | calib_ps4 | 1227.4 | 917.4 | None | 310.0 | None | 116.6 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w128 | 1246.7 | 1132.1 | 109.6 | None | 5.0 | 46.0 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w32 | 1246.8 | 1131.8 | 110.0 | None | 5.0 | 46.0 |
| azure_code.csv | 0.65 | hrrn | dur_b1024_w8 | 1243.2 | 1128.2 | 110.0 | None | 5.0 | 46.0 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w128 | 1261.0 | 800.3 | 455.7 | None | 5.0 | 173.4 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w32 | 1262.1 | 801.7 | 455.4 | None | 5.0 | 173.4 |
| azure_code.csv | 0.65 | hrrn | dur_b128_w8 | 1257.7 | 797.1 | 455.6 | None | 5.0 | 173.4 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w128 | 1258.2 | 950.3 | 302.9 | None | 5.0 | 116.6 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w32 | 1258.3 | 950.8 | 302.5 | None | 5.0 | 116.6 |
| azure_code.csv | 0.65 | hrrn | dur_b256_w8 | 1257.4 | 948.7 | 303.7 | None | 5.0 | 116.6 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w128 | 1252.3 | 1061.6 | 185.7 | None | 5.0 | 73.6 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w32 | 1253.9 | 1062.8 | 186.1 | None | 5.0 | 73.6 |
| azure_code.csv | 0.65 | hrrn | dur_b512_w8 | 1251.7 | 1060.7 | 186.0 | None | 5.0 | 73.6 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w128 | 1266.4 | 629.8 | 631.6 | None | 5.0 | 240.4 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w32 | 1266.2 | 629.1 | 632.1 | None | 5.0 | 240.4 |
| azure_code.csv | 0.65 | hrrn | dur_b64_w8 | 1266.0 | 628.1 | 632.9 | None | 5.0 | 240.4 |
| azure_code.csv | 0.65 | hrrn | miscalib_ps4 | 1228.1 | 917.1 | None | 311.0 | None | 116.6 |
| azure_code.csv | 0.65 | hrrn | ref_flat | 1282.2 | 1209.0 | 68.2 | None | 5.0 | 29.1 |
| azure_code.csv | 0.65 | shortest | calib_ps0 | 1202.0 | 882.9 | None | 319.1 | None | 116.6 |
| azure_code.csv | 0.65 | shortest | calib_ps16 | 1204.0 | 889.0 | None | 315.0 | None | 116.6 |
| azure_code.csv | 0.65 | shortest | calib_ps4 | 1204.4 | 888.1 | None | 316.3 | None | 116.6 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w128 | 1222.6 | 1105.0 | 112.6 | None | 5.0 | 46.0 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w32 | 1222.0 | 1103.8 | 113.2 | None | 5.0 | 46.0 |
| azure_code.csv | 0.65 | shortest | dur_b1024_w8 | 1222.3 | 1105.1 | 112.2 | None | 5.0 | 46.0 |
| azure_code.csv | 0.65 | shortest | dur_b128_w128 | 1242.0 | 778.2 | 458.8 | None | 5.0 | 173.4 |
| azure_code.csv | 0.65 | shortest | dur_b128_w32 | 1240.3 | 775.1 | 460.2 | None | 5.0 | 173.4 |
| azure_code.csv | 0.65 | shortest | dur_b128_w8 | 1241.8 | 766.6 | 470.2 | None | 5.0 | 173.4 |
| azure_code.csv | 0.65 | shortest | dur_b256_w128 | 1237.3 | 929.3 | 303.0 | None | 5.0 | 116.6 |
| azure_code.csv | 0.65 | shortest | dur_b256_w32 | 1237.7 | 928.9 | 303.8 | None | 5.0 | 116.6 |
| azure_code.csv | 0.65 | shortest | dur_b256_w8 | 1239.0 | 926.9 | 307.1 | None | 5.0 | 116.6 |
| azure_code.csv | 0.65 | shortest | dur_b512_w128 | 1228.5 | 1039.5 | 184.0 | None | 5.0 | 73.6 |
| azure_code.csv | 0.65 | shortest | dur_b512_w32 | 1227.6 | 1037.4 | 185.2 | None | 5.0 | 73.6 |
| azure_code.csv | 0.65 | shortest | dur_b512_w8 | 1229.1 | 1040.2 | 183.9 | None | 5.0 | 73.6 |
| azure_code.csv | 0.65 | shortest | dur_b64_w128 | 1254.6 | 612.9 | 636.7 | None | 5.0 | 240.4 |
| azure_code.csv | 0.65 | shortest | dur_b64_w32 | 1254.8 | 611.8 | 638.0 | None | 5.0 | 240.4 |
| azure_code.csv | 0.65 | shortest | dur_b64_w8 | 1258.5 | 607.1 | 646.4 | None | 5.0 | 240.4 |
| azure_code.csv | 0.65 | shortest | miscalib_ps4 | 1203.9 | 888.3 | None | 315.6 | None | 116.6 |
| azure_code.csv | 0.65 | shortest | ref_flat | 1284.7 | 1209.2 | 70.5 | None | 5.0 | 29.1 |
| azure_code.csv | 0.85 | hrrn | calib_ps0 | 2118.5 | 1507.5 | None | 611.0 | None | 116.6 |
| azure_code.csv | 0.85 | hrrn | calib_ps16 | 2122.5 | 1513.7 | None | 608.8 | None | 116.6 |
| azure_code.csv | 0.85 | hrrn | calib_ps4 | 2115.7 | 1510.6 | None | 605.1 | None | 116.6 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w128 | 2329.9 | 2137.1 | 187.4 | None | 5.4 | 46.0 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w32 | 2328.1 | 2133.1 | 189.6 | None | 5.4 | 46.0 |
| azure_code.csv | 0.85 | hrrn | dur_b1024_w8 | 2331.9 | 2136.0 | 190.5 | None | 5.4 | 46.0 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w128 | 2502.5 | 1565.4 | 931.7 | None | 5.4 | 173.4 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w32 | 2497.3 | 1555.8 | 936.1 | None | 5.4 | 173.4 |
| azure_code.csv | 0.85 | hrrn | dur_b128_w8 | 2471.0 | 1524.6 | 941.0 | None | 5.4 | 173.4 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w128 | 2448.7 | 1853.0 | 590.3 | None | 5.4 | 116.6 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w32 | 2439.6 | 1841.6 | 592.6 | None | 5.4 | 116.6 |
| azure_code.csv | 0.85 | hrrn | dur_b256_w8 | 2440.3 | 1828.8 | 606.1 | None | 5.4 | 116.6 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w128 | 2370.1 | 2036.7 | 328.0 | None | 5.4 | 73.6 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w32 | 2357.4 | 2022.7 | 329.3 | None | 5.4 | 73.6 |
| azure_code.csv | 0.85 | hrrn | dur_b512_w8 | 2362.3 | 2021.7 | 335.2 | None | 5.4 | 73.6 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w128 | 2547.8 | 1221.8 | 1320.6 | None | 5.4 | 240.4 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w32 | 2541.2 | 1208.0 | 1327.8 | None | 5.4 | 240.4 |
| azure_code.csv | 0.85 | hrrn | dur_b64_w8 | 2517.6 | 1180.4 | 1331.8 | None | 5.4 | 240.4 |
| azure_code.csv | 0.85 | hrrn | miscalib_ps4 | 2107.8 | 1493.9 | None | 613.9 | None | 116.6 |
| azure_code.csv | 0.85 | hrrn | ref_flat | 2687.3 | 2564.6 | 117.3 | None | 5.4 | 29.1 |
| azure_code.csv | 0.85 | shortest | calib_ps0 | 1875.2 | 1249.6 | None | 625.6 | None | 116.6 |
| azure_code.csv | 0.85 | shortest | calib_ps16 | 1841.2 | 1217.7 | None | 623.5 | None | 116.6 |
| azure_code.csv | 0.85 | shortest | calib_ps4 | 1859.8 | 1224.3 | None | 635.5 | None | 116.6 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w128 | 1992.6 | 1814.7 | 172.5 | None | 5.4 | 46.0 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w32 | 2001.0 | 1819.2 | 176.4 | None | 5.4 | 46.0 |
| azure_code.csv | 0.85 | shortest | dur_b1024_w8 | 1990.7 | 1804.5 | 180.8 | None | 5.4 | 46.0 |
| azure_code.csv | 0.85 | shortest | dur_b128_w128 | 2192.9 | 1322.4 | 865.1 | None | 5.4 | 173.4 |
| azure_code.csv | 0.85 | shortest | dur_b128_w32 | 2188.5 | 1293.1 | 890.0 | None | 5.4 | 173.4 |
| azure_code.csv | 0.85 | shortest | dur_b128_w8 | 2187.6 | 1224.8 | 957.4 | None | 5.4 | 173.4 |
| azure_code.csv | 0.85 | shortest | dur_b256_w128 | 2127.0 | 1585.5 | 536.1 | None | 5.4 | 116.6 |
| azure_code.csv | 0.85 | shortest | dur_b256_w32 | 2132.2 | 1578.1 | 548.7 | None | 5.4 | 116.6 |
| azure_code.csv | 0.85 | shortest | dur_b256_w8 | 2101.6 | 1504.0 | 592.2 | None | 5.4 | 116.6 |
| azure_code.csv | 0.85 | shortest | dur_b512_w128 | 2042.1 | 1738.4 | 298.3 | None | 5.4 | 73.6 |
| azure_code.csv | 0.85 | shortest | dur_b512_w32 | 2040.9 | 1733.3 | 302.2 | None | 5.4 | 73.6 |
| azure_code.csv | 0.85 | shortest | dur_b512_w8 | 2050.6 | 1743.2 | 302.0 | None | 5.4 | 73.6 |
| azure_code.csv | 0.85 | shortest | dur_b64_w128 | 2305.7 | 1097.9 | 1202.4 | None | 5.4 | 240.4 |
| azure_code.csv | 0.85 | shortest | dur_b64_w32 | 2310.2 | 1069.2 | 1235.6 | None | 5.4 | 240.4 |
| azure_code.csv | 0.85 | shortest | dur_b64_w8 | 2320.6 | 955.3 | 1359.9 | None | 5.4 | 240.4 |
| azure_code.csv | 0.85 | shortest | miscalib_ps4 | 1830.4 | 1192.0 | None | 638.4 | None | 116.6 |
| azure_code.csv | 0.85 | shortest | ref_flat | 2512.6 | 2394.9 | 112.3 | None | 5.4 | 29.1 |
| azure_code.csv | 1.0 | hrrn | calib_ps0 | 3895.4 | 2744.7 | None | 1150.7 | None | 116.6 |
| azure_code.csv | 1.0 | hrrn | calib_ps16 | 3926.5 | 2778.9 | None | 1147.6 | None | 116.6 |
| azure_code.csv | 1.0 | hrrn | calib_ps4 | 3861.5 | 2726.4 | None | 1135.1 | None | 116.6 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w128 | 5091.6 | 4736.5 | 349.5 | None | 5.6 | 46.0 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w32 | 5067.4 | 4706.4 | 355.4 | None | 5.6 | 46.0 |
| azure_code.csv | 1.0 | hrrn | dur_b1024_w8 | 5064.0 | 4695.5 | 362.9 | None | 5.6 | 46.0 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w128 | 5597.4 | 3617.4 | 1974.4 | None | 5.6 | 173.4 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w32 | 5589.1 | 3582.9 | 2000.6 | None | 5.6 | 173.4 |
| azure_code.csv | 1.0 | hrrn | dur_b128_w8 | 5607.3 | 3589.9 | 2011.8 | None | 5.6 | 173.4 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w128 | 5405.7 | 4203.1 | 1197.0 | None | 5.6 | 116.6 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w32 | 5384.9 | 4169.5 | 1209.8 | None | 5.6 | 116.6 |
| azure_code.csv | 1.0 | hrrn | dur_b256_w8 | 5402.8 | 4176.8 | 1220.4 | None | 5.6 | 116.6 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w128 | 5201.8 | 4565.7 | 630.5 | None | 5.6 | 73.6 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w32 | 5201.5 | 4556.0 | 639.9 | None | 5.6 | 73.6 |
| azure_code.csv | 1.0 | hrrn | dur_b512_w8 | 5167.3 | 4519.0 | 642.7 | None | 5.6 | 73.6 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w128 | 5835.5 | 2885.4 | 2944.5 | None | 5.6 | 240.4 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w32 | 5830.9 | 2855.2 | 2970.1 | None | 5.6 | 240.4 |
| azure_code.csv | 1.0 | hrrn | dur_b64_w8 | 5832.6 | 2853.4 | 2973.6 | None | 5.6 | 240.4 |
| azure_code.csv | 1.0 | hrrn | miscalib_ps4 | 3801.5 | 2669.2 | None | 1132.3 | None | 116.6 |
| azure_code.csv | 1.0 | hrrn | ref_flat | 6320.7 | 6107.6 | 207.5 | None | 5.6 | 29.1 |
| azure_code.csv | 1.0 | shortest | calib_ps0 | 2882.5 | 1750.0 | None | 1132.5 | None | 116.6 |
| azure_code.csv | 1.0 | shortest | calib_ps16 | 2947.3 | 1777.3 | None | 1170.0 | None | 116.6 |
| azure_code.csv | 1.0 | shortest | calib_ps4 | 2950.6 | 1799.1 | None | 1151.5 | None | 116.6 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w128 | 3777.5 | 3493.3 | 278.6 | None | 5.6 | 46.0 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w32 | 3733.5 | 3445.3 | 282.6 | None | 5.6 | 46.0 |
| azure_code.csv | 1.0 | shortest | dur_b1024_w8 | 3748.7 | 3463.9 | 279.2 | None | 5.6 | 46.0 |
| azure_code.csv | 1.0 | shortest | dur_b128_w128 | 4647.0 | 2901.1 | 1740.3 | None | 5.6 | 173.4 |
| azure_code.csv | 1.0 | shortest | dur_b128_w32 | 4561.6 | 2727.7 | 1828.3 | None | 5.6 | 173.4 |
| azure_code.csv | 1.0 | shortest | dur_b128_w8 | 4518.1 | 2362.9 | 2149.6 | None | 5.6 | 173.4 |
| azure_code.csv | 1.0 | shortest | dur_b256_w128 | 4417.5 | 3420.8 | 991.1 | None | 5.6 | 116.6 |
| azure_code.csv | 1.0 | shortest | dur_b256_w32 | 4355.2 | 3305.0 | 1044.6 | None | 5.6 | 116.6 |
| azure_code.csv | 1.0 | shortest | dur_b256_w8 | 4315.4 | 3123.0 | 1186.8 | None | 5.6 | 116.6 |
| azure_code.csv | 1.0 | shortest | dur_b512_w128 | 4009.8 | 3488.3 | 515.9 | None | 5.6 | 73.6 |
| azure_code.csv | 1.0 | shortest | dur_b512_w32 | 4033.5 | 3513.1 | 514.8 | None | 5.6 | 73.6 |
| azure_code.csv | 1.0 | shortest | dur_b512_w8 | 4001.6 | 3464.3 | 531.7 | None | 5.6 | 73.6 |
| azure_code.csv | 1.0 | shortest | dur_b64_w128 | 5040.0 | 2524.8 | 2509.6 | None | 5.6 | 240.4 |
| azure_code.csv | 1.0 | shortest | dur_b64_w32 | 4986.5 | 2359.2 | 2621.7 | None | 5.6 | 240.4 |
| azure_code.csv | 1.0 | shortest | dur_b64_w8 | 4953.3 | 1863.4 | 3084.3 | None | 5.6 | 240.4 |
| azure_code.csv | 1.0 | shortest | miscalib_ps4 | 2918.4 | 1780.3 | None | 1138.1 | None | 116.6 |
| azure_code.csv | 1.0 | shortest | ref_flat | 6083.6 | 5865.9 | 212.1 | None | 5.6 | 29.1 |
| azure_code.csv | 1.5 | hrrn | calib_ps0 | 20580.5 | 13273.4 | None | 7307.1 | None | 116.6 |
| azure_code.csv | 1.5 | hrrn | calib_ps16 | 20472.4 | 13188.9 | None | 7283.5 | None | 116.6 |
| azure_code.csv | 1.5 | hrrn | calib_ps4 | 20466.9 | 13182.0 | None | 7284.9 | None | 116.6 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w128 | 29230.7 | 27484.8 | 1739.3 | None | 6.6 | 46.0 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w32 | 29168.4 | 27403.4 | 1758.4 | None | 6.6 | 46.0 |
| azure_code.csv | 1.5 | hrrn | dur_b1024_w8 | 29373.9 | 27698.7 | 1668.6 | None | 6.6 | 46.0 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w128 | 32794.7 | 20991.7 | 11796.4 | None | 6.6 | 173.4 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w32 | 32747.8 | 20864.9 | 11876.3 | None | 6.6 | 173.4 |
| azure_code.csv | 1.5 | hrrn | dur_b128_w8 | 33083.7 | 21355.2 | 11721.9 | None | 6.6 | 173.4 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w128 | 31453.5 | 24794.0 | 6652.9 | None | 6.6 | 116.6 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w32 | 31420.2 | 24709.7 | 6703.9 | None | 6.6 | 116.6 |
| azure_code.csv | 1.5 | hrrn | dur_b256_w8 | 31872.2 | 25400.8 | 6464.8 | None | 6.6 | 116.6 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w128 | 30083.9 | 26693.1 | 3384.2 | None | 6.6 | 73.6 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w32 | 30055.1 | 26638.3 | 3410.2 | None | 6.6 | 73.6 |
| azure_code.csv | 1.5 | hrrn | dur_b512_w8 | 30384.8 | 27172.2 | 3206.0 | None | 6.6 | 73.6 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w128 | 34211.4 | 16102.9 | 18101.9 | None | 6.6 | 240.4 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w32 | 34198.7 | 15940.9 | 18251.2 | None | 6.6 | 240.4 |
| azure_code.csv | 1.5 | hrrn | dur_b64_w8 | 34468.6 | 16174.3 | 18287.7 | None | 6.6 | 240.4 |
| azure_code.csv | 1.5 | hrrn | miscalib_ps4 | 19928.8 | 12471.6 | None | 7457.2 | None | 116.6 |
| azure_code.csv | 1.5 | hrrn | ref_flat | 37363.7 | 36582.1 | 775.0 | None | 6.6 | 29.1 |
| azure_code.csv | 1.5 | shortest | calib_ps0 | 12760.8 | 3294.0 | None | 9466.8 | None | 116.6 |
| azure_code.csv | 1.5 | shortest | calib_ps16 | 12699.2 | 3039.3 | None | 9659.9 | None | 116.6 |
| azure_code.csv | 1.5 | shortest | calib_ps4 | 12698.9 | 3012.0 | None | 9686.9 | None | 116.6 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w128 | 24356.1 | 23499.0 | 850.5 | None | 6.6 | 46.0 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w32 | 24368.5 | 23500.6 | 861.3 | None | 6.6 | 46.0 |
| azure_code.csv | 1.5 | shortest | dur_b1024_w8 | 24360.6 | 23364.4 | 989.6 | None | 6.6 | 46.0 |
| azure_code.csv | 1.5 | shortest | dur_b128_w128 | 27657.2 | 15869.7 | 11780.9 | None | 6.6 | 173.4 |
| azure_code.csv | 1.5 | shortest | dur_b128_w32 | 27302.0 | 14782.0 | 12513.4 | None | 6.6 | 173.4 |
| azure_code.csv | 1.5 | shortest | dur_b128_w8 | 26558.8 | 12000.8 | 14551.4 | None | 6.6 | 173.4 |
| azure_code.csv | 1.5 | shortest | dur_b256_w128 | 27038.0 | 21232.9 | 5798.5 | None | 6.6 | 116.6 |
| azure_code.csv | 1.5 | shortest | dur_b256_w32 | 26149.5 | 19659.9 | 6483.0 | None | 6.6 | 116.6 |
| azure_code.csv | 1.5 | shortest | dur_b256_w8 | 25386.6 | 17870.3 | 7509.7 | None | 6.6 | 116.6 |
| azure_code.csv | 1.5 | shortest | dur_b512_w128 | 25810.7 | 23705.5 | 2098.6 | None | 6.6 | 73.6 |
| azure_code.csv | 1.5 | shortest | dur_b512_w32 | 25427.4 | 23060.4 | 2360.4 | None | 6.6 | 73.6 |
| azure_code.csv | 1.5 | shortest | dur_b512_w8 | 25321.5 | 22918.1 | 2396.8 | None | 6.6 | 73.6 |
| azure_code.csv | 1.5 | shortest | dur_b64_w128 | 29782.7 | 11301.3 | 18474.8 | None | 6.6 | 240.4 |
| azure_code.csv | 1.5 | shortest | dur_b64_w32 | 29582.9 | 10377.9 | 19198.4 | None | 6.6 | 240.4 |
| azure_code.csv | 1.5 | shortest | dur_b64_w8 | 29519.1 | 7752.4 | 21760.1 | None | 6.6 | 240.4 |
| azure_code.csv | 1.5 | shortest | miscalib_ps4 | 12705.7 | 2855.7 | None | 9850.0 | None | 116.6 |
| azure_code.csv | 1.5 | shortest | ref_flat | 36984.3 | 35841.5 | 1136.2 | None | 6.6 | 29.1 |
| azure_conv.csv | 0.65 | hrrn | calib_ps0 | 1230.5 | 1104.6 | None | 125.9 | None | 52.1 |
| azure_conv.csv | 0.65 | hrrn | calib_ps16 | 1231.6 | 1105.7 | None | 125.9 | None | 52.1 |
| azure_conv.csv | 0.65 | hrrn | calib_ps4 | 1231.2 | 1105.3 | None | 125.9 | None | 52.1 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w128 | 1233.1 | 1172.6 | 55.9 | None | 4.6 | 23.3 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w32 | 1233.1 | 1172.6 | 55.9 | None | 4.6 | 23.3 |
| azure_conv.csv | 0.65 | hrrn | dur_b1024_w8 | 1232.4 | 1171.8 | 56.0 | None | 4.6 | 23.3 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w128 | 1236.5 | 1042.5 | 189.4 | None | 4.6 | 74.5 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w32 | 1234.7 | 1041.2 | 188.9 | None | 4.6 | 74.5 |
| azure_conv.csv | 0.65 | hrrn | dur_b128_w8 | 1235.1 | 1040.7 | 189.8 | None | 4.6 | 74.5 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w128 | 1232.9 | 1099.9 | 128.4 | None | 4.6 | 52.1 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w32 | 1232.5 | 1099.4 | 128.5 | None | 4.6 | 52.1 |
| azure_conv.csv | 0.65 | hrrn | dur_b256_w8 | 1233.1 | 1099.8 | 128.7 | None | 4.6 | 52.1 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w128 | 1232.4 | 1140.9 | 86.9 | None | 4.6 | 35.2 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w32 | 1232.2 | 1140.6 | 87.0 | None | 4.6 | 35.2 |
| azure_conv.csv | 0.65 | hrrn | dur_b512_w8 | 1232.7 | 1141.3 | 86.8 | None | 4.6 | 35.2 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w128 | 1239.1 | 986.2 | 248.3 | None | 4.6 | 98.5 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w32 | 1239.1 | 986.1 | 248.4 | None | 4.6 | 98.5 |
| azure_conv.csv | 0.65 | hrrn | dur_b64_w8 | 1239.5 | 985.8 | 249.1 | None | 4.6 | 98.5 |
| azure_conv.csv | 0.65 | hrrn | miscalib_ps4 | 1233.5 | 1106.3 | None | 127.2 | None | 52.1 |
| azure_conv.csv | 0.65 | hrrn | ref_flat | 1242.6 | 1191.6 | 46.4 | None | 4.6 | 18.5 |
| azure_conv.csv | 0.65 | shortest | calib_ps0 | 1210.8 | 1089.9 | None | 120.9 | None | 52.1 |
| azure_conv.csv | 0.65 | shortest | calib_ps16 | 1213.8 | 1092.8 | None | 121.0 | None | 52.1 |
| azure_conv.csv | 0.65 | shortest | calib_ps4 | 1213.2 | 1092.5 | None | 120.7 | None | 52.1 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w128 | 1211.0 | 1152.4 | 54.0 | None | 4.6 | 23.3 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w32 | 1211.3 | 1152.7 | 54.0 | None | 4.6 | 23.3 |
| azure_conv.csv | 0.65 | shortest | dur_b1024_w8 | 1211.8 | 1153.4 | 53.8 | None | 4.6 | 23.3 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w128 | 1213.8 | 1029.6 | 179.6 | None | 4.6 | 74.5 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w32 | 1213.7 | 1029.4 | 179.7 | None | 4.6 | 74.5 |
| azure_conv.csv | 0.65 | shortest | dur_b128_w8 | 1214.5 | 1031.0 | 178.9 | None | 4.6 | 74.5 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w128 | 1211.1 | 1083.9 | 122.6 | None | 4.6 | 52.1 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w32 | 1211.6 | 1084.4 | 122.6 | None | 4.6 | 52.1 |
| azure_conv.csv | 0.65 | shortest | dur_b256_w8 | 1211.9 | 1085.0 | 122.3 | None | 4.6 | 52.1 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w128 | 1210.6 | 1123.1 | 82.9 | None | 4.6 | 35.2 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w32 | 1211.1 | 1123.4 | 83.1 | None | 4.6 | 35.2 |
| azure_conv.csv | 0.65 | shortest | dur_b512_w8 | 1211.5 | 1124.3 | 82.6 | None | 4.6 | 35.2 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w128 | 1216.5 | 975.5 | 236.4 | None | 4.6 | 98.5 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w32 | 1216.4 | 974.9 | 236.9 | None | 4.6 | 98.5 |
| azure_conv.csv | 0.65 | shortest | dur_b64_w8 | 1215.8 | 976.4 | 234.8 | None | 4.6 | 98.5 |
| azure_conv.csv | 0.65 | shortest | miscalib_ps4 | 1212.1 | 1090.3 | None | 121.8 | None | 52.1 |
| azure_conv.csv | 0.65 | shortest | ref_flat | 1224.6 | 1178.2 | 41.8 | None | 4.6 | 18.5 |
| azure_conv.csv | 0.85 | hrrn | calib_ps0 | 1993.3 | 1822.7 | None | 170.6 | None | 52.1 |
| azure_conv.csv | 0.85 | hrrn | calib_ps16 | 1995.1 | 1823.5 | None | 171.6 | None | 52.1 |
| azure_conv.csv | 0.85 | hrrn | calib_ps4 | 1996.5 | 1825.2 | None | 171.3 | None | 52.1 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w128 | 2003.1 | 1913.8 | 83.7 | None | 5.6 | 23.3 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w32 | 2003.7 | 1914.1 | 84.0 | None | 5.6 | 23.3 |
| azure_conv.csv | 0.85 | hrrn | dur_b1024_w8 | 2004.7 | 1913.5 | 85.6 | None | 5.6 | 23.3 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w128 | 2025.8 | 1734.4 | 285.8 | None | 5.6 | 74.5 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w32 | 2027.4 | 1734.1 | 287.7 | None | 5.6 | 74.5 |
| azure_conv.csv | 0.85 | hrrn | dur_b128_w8 | 2028.7 | 1729.4 | 293.7 | None | 5.6 | 74.5 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w128 | 1999.8 | 1798.1 | 196.1 | None | 5.6 | 52.1 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w32 | 2001.4 | 1799.3 | 196.5 | None | 5.6 | 52.1 |
| azure_conv.csv | 0.85 | hrrn | dur_b256_w8 | 2009.4 | 1804.5 | 199.3 | None | 5.6 | 52.1 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w128 | 2002.6 | 1865.6 | 131.4 | None | 5.6 | 35.2 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w32 | 2005.6 | 1868.1 | 131.9 | None | 5.6 | 35.2 |
| azure_conv.csv | 0.85 | hrrn | dur_b512_w8 | 2000.6 | 1862.1 | 132.9 | None | 5.6 | 35.2 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w128 | 2039.2 | 1649.2 | 384.4 | None | 5.6 | 98.5 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w32 | 2035.7 | 1644.4 | 385.7 | None | 5.6 | 98.5 |
| azure_conv.csv | 0.85 | hrrn | dur_b64_w8 | 2040.1 | 1646.9 | 387.6 | None | 5.6 | 98.5 |
| azure_conv.csv | 0.85 | hrrn | miscalib_ps4 | 1995.2 | 1818.0 | None | 177.2 | None | 52.1 |
| azure_conv.csv | 0.85 | hrrn | ref_flat | 2065.5 | 1994.2 | 65.7 | None | 5.6 | 18.5 |
| azure_conv.csv | 0.85 | shortest | calib_ps0 | 1831.8 | 1675.2 | None | 156.6 | None | 52.1 |
| azure_conv.csv | 0.85 | shortest | calib_ps16 | 1835.4 | 1672.3 | None | 163.1 | None | 52.1 |
| azure_conv.csv | 0.85 | shortest | calib_ps4 | 1830.8 | 1674.1 | None | 156.7 | None | 52.1 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w128 | 1839.6 | 1761.0 | 73.0 | None | 5.6 | 23.3 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w32 | 1846.1 | 1768.0 | 72.5 | None | 5.6 | 23.3 |
| azure_conv.csv | 0.85 | shortest | dur_b1024_w8 | 1845.6 | 1767.1 | 72.9 | None | 5.6 | 23.3 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w128 | 1858.0 | 1613.7 | 238.7 | None | 5.6 | 74.5 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w32 | 1861.0 | 1616.5 | 238.9 | None | 5.6 | 74.5 |
| azure_conv.csv | 0.85 | shortest | dur_b128_w8 | 1865.9 | 1623.4 | 236.9 | None | 5.6 | 74.5 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w128 | 1838.8 | 1674.6 | 158.6 | None | 5.6 | 52.1 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w32 | 1840.8 | 1676.6 | 158.6 | None | 5.6 | 52.1 |
| azure_conv.csv | 0.85 | shortest | dur_b256_w8 | 1836.4 | 1672.9 | 157.9 | None | 5.6 | 52.1 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w128 | 1842.6 | 1726.9 | 110.1 | None | 5.6 | 35.2 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w32 | 1847.7 | 1732.3 | 109.8 | None | 5.6 | 35.2 |
| azure_conv.csv | 0.85 | shortest | dur_b512_w8 | 1847.4 | 1732.5 | 109.3 | None | 5.6 | 35.2 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w128 | 1874.7 | 1553.2 | 315.9 | None | 5.6 | 98.5 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w32 | 1872.6 | 1552.0 | 315.0 | None | 5.6 | 98.5 |
| azure_conv.csv | 0.85 | shortest | dur_b64_w8 | 1884.1 | 1559.5 | 319.0 | None | 5.6 | 98.5 |
| azure_conv.csv | 0.85 | shortest | miscalib_ps4 | 1824.1 | 1650.0 | None | 174.1 | None | 52.1 |
| azure_conv.csv | 0.85 | shortest | ref_flat | 1916.2 | 1857.8 | 52.8 | None | 5.6 | 18.5 |
| azure_conv.csv | 1.0 | hrrn | calib_ps0 | 4940.8 | 4629.3 | None | 311.5 | None | 52.1 |
| azure_conv.csv | 1.0 | hrrn | calib_ps16 | 4965.3 | 4650.2 | None | 315.1 | None | 52.1 |
| azure_conv.csv | 1.0 | hrrn | calib_ps4 | 4959.4 | 4644.9 | None | 314.5 | None | 52.1 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w128 | 4981.1 | 4831.0 | 144.5 | None | 5.6 | 23.3 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w32 | 4996.1 | 4843.3 | 147.2 | None | 5.6 | 23.3 |
| azure_conv.csv | 1.0 | hrrn | dur_b1024_w8 | 4987.5 | 4831.8 | 150.1 | None | 5.6 | 23.3 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w128 | 5105.2 | 4495.6 | 604.0 | None | 5.6 | 74.5 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w32 | 5104.9 | 4488.9 | 610.4 | None | 5.6 | 74.5 |
| azure_conv.csv | 1.0 | hrrn | dur_b128_w8 | 5109.1 | 4487.2 | 616.3 | None | 5.6 | 74.5 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w128 | 5054.8 | 4651.0 | 398.2 | None | 5.6 | 52.1 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w32 | 5052.8 | 4644.7 | 402.5 | None | 5.6 | 52.1 |
| azure_conv.csv | 1.0 | hrrn | dur_b256_w8 | 5035.8 | 4624.1 | 406.1 | None | 5.6 | 52.1 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w128 | 5013.6 | 4757.6 | 250.4 | None | 5.6 | 35.2 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w32 | 5012.9 | 4755.0 | 252.3 | None | 5.6 | 35.2 |
| azure_conv.csv | 1.0 | hrrn | dur_b512_w8 | 5015.3 | 4751.1 | 258.6 | None | 5.6 | 35.2 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w128 | 5162.2 | 4319.2 | 837.4 | None | 5.6 | 98.5 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w32 | 5166.4 | 4314.6 | 846.2 | None | 5.6 | 98.5 |
| azure_conv.csv | 1.0 | hrrn | dur_b64_w8 | 5171.0 | 4318.6 | 846.8 | None | 5.6 | 98.5 |
| azure_conv.csv | 1.0 | hrrn | miscalib_ps4 | 4972.5 | 4633.0 | None | 339.5 | None | 52.1 |
| azure_conv.csv | 1.0 | hrrn | ref_flat | 5330.4 | 5201.9 | 122.9 | None | 5.6 | 18.5 |
| azure_conv.csv | 1.0 | shortest | calib_ps0 | 3899.7 | 3571.1 | None | 328.6 | None | 52.1 |
| azure_conv.csv | 1.0 | shortest | calib_ps16 | 3941.7 | 3565.3 | None | 376.4 | None | 52.1 |
| azure_conv.csv | 1.0 | shortest | calib_ps4 | 3923.8 | 3553.1 | None | 370.7 | None | 52.1 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w128 | 3988.2 | 3882.2 | 100.4 | None | 5.6 | 23.3 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w32 | 3996.2 | 3890.7 | 99.9 | None | 5.6 | 23.3 |
| azure_conv.csv | 1.0 | shortest | dur_b1024_w8 | 4003.4 | 3897.8 | 100.0 | None | 5.6 | 23.3 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w128 | 4055.1 | 3733.9 | 315.6 | None | 5.6 | 74.5 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w32 | 4059.8 | 3735.4 | 318.8 | None | 5.6 | 74.5 |
| azure_conv.csv | 1.0 | shortest | dur_b128_w8 | 4067.4 | 3753.5 | 308.3 | None | 5.6 | 74.5 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w128 | 4009.7 | 3781.3 | 222.8 | None | 5.6 | 52.1 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w32 | 4017.9 | 3792.7 | 219.6 | None | 5.6 | 52.1 |
| azure_conv.csv | 1.0 | shortest | dur_b256_w8 | 4021.8 | 3799.4 | 216.8 | None | 5.6 | 52.1 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w128 | 4008.4 | 3840.0 | 162.8 | None | 5.6 | 35.2 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w32 | 4012.5 | 3845.7 | 161.2 | None | 5.6 | 35.2 |
| azure_conv.csv | 1.0 | shortest | dur_b512_w8 | 4012.6 | 3845.5 | 161.5 | None | 5.6 | 35.2 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w128 | 4063.8 | 3633.2 | 425.0 | None | 5.6 | 98.5 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w32 | 4068.6 | 3637.7 | 425.3 | None | 5.6 | 98.5 |
| azure_conv.csv | 1.0 | shortest | dur_b64_w8 | 4068.8 | 3636.3 | 426.9 | None | 5.6 | 98.5 |
| azure_conv.csv | 1.0 | shortest | miscalib_ps4 | 3955.9 | 3413.1 | None | 542.8 | None | 52.1 |
| azure_conv.csv | 1.0 | shortest | ref_flat | 4476.4 | 4393.5 | 77.3 | None | 5.6 | 18.5 |
| azure_conv.csv | 1.5 | hrrn | calib_ps0 | 28454.1 | 26933.6 | None | 1520.5 | None | 52.1 |
| azure_conv.csv | 1.5 | hrrn | calib_ps16 | 28472.0 | 26952.6 | None | 1519.4 | None | 52.1 |
| azure_conv.csv | 1.5 | hrrn | calib_ps4 | 28458.7 | 26944.1 | None | 1514.6 | None | 52.1 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w128 | 28883.5 | 28353.1 | 524.0 | None | 6.4 | 23.3 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w32 | 28870.0 | 28331.2 | 532.4 | None | 6.4 | 23.3 |
| azure_conv.csv | 1.5 | hrrn | dur_b1024_w8 | 28911.2 | 28372.1 | 532.7 | None | 6.4 | 23.3 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w128 | 29663.6 | 27028.6 | 2628.6 | None | 6.4 | 74.5 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w32 | 29691.0 | 27006.3 | 2678.3 | None | 6.4 | 74.5 |
| azure_conv.csv | 1.5 | hrrn | dur_b128_w8 | 29717.9 | 27001.1 | 2710.4 | None | 6.4 | 74.5 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w128 | 29285.3 | 27681.6 | 1597.3 | None | 6.4 | 52.1 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w32 | 29308.6 | 27671.3 | 1630.9 | None | 6.4 | 52.1 |
| azure_conv.csv | 1.5 | hrrn | dur_b256_w8 | 29264.6 | 27615.1 | 1643.1 | None | 6.4 | 52.1 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w128 | 29056.8 | 28098.9 | 951.5 | None | 6.4 | 35.2 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w32 | 29053.0 | 28074.9 | 971.7 | None | 6.4 | 35.2 |
| azure_conv.csv | 1.5 | hrrn | dur_b512_w8 | 29067.2 | 28078.8 | 982.0 | None | 6.4 | 35.2 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w128 | 30259.3 | 26481.1 | 3771.8 | None | 6.4 | 98.5 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w32 | 30301.4 | 26452.7 | 3842.3 | None | 6.4 | 98.5 |
| azure_conv.csv | 1.5 | hrrn | dur_b64_w8 | 30231.7 | 26317.9 | 3907.4 | None | 6.4 | 98.5 |
| azure_conv.csv | 1.5 | hrrn | miscalib_ps4 | 28410.6 | 26515.0 | None | 1895.6 | None | 52.1 |
| azure_conv.csv | 1.5 | hrrn | ref_flat | 31482.2 | 31020.4 | 455.4 | None | 6.4 | 18.5 |
| azure_conv.csv | 1.5 | shortest | calib_ps0 | 21826.6 | 18046.9 | None | 3779.7 | None | 52.1 |
| azure_conv.csv | 1.5 | shortest | calib_ps16 | 21833.7 | 17338.2 | None | 4495.5 | None | 52.1 |
| azure_conv.csv | 1.5 | shortest | calib_ps4 | 21828.8 | 17370.7 | None | 4458.1 | None | 52.1 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w128 | 22378.9 | 22220.0 | 152.5 | None | 6.4 | 23.3 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w32 | 22388.7 | 22229.0 | 153.3 | None | 6.4 | 23.3 |
| azure_conv.csv | 1.5 | shortest | dur_b1024_w8 | 22373.9 | 22210.0 | 157.5 | None | 6.4 | 23.3 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w128 | 22506.6 | 22042.8 | 457.4 | None | 6.4 | 74.5 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w32 | 22518.7 | 22048.7 | 463.6 | None | 6.4 | 74.5 |
| azure_conv.csv | 1.5 | shortest | dur_b128_w8 | 22541.5 | 22052.3 | 482.8 | None | 6.4 | 74.5 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w128 | 22402.2 | 22089.0 | 306.8 | None | 6.4 | 52.1 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w32 | 22403.8 | 22092.2 | 305.2 | None | 6.4 | 52.1 |
| azure_conv.csv | 1.5 | shortest | dur_b256_w8 | 22385.7 | 22054.6 | 324.7 | None | 6.4 | 52.1 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w128 | 22376.3 | 22159.6 | 210.3 | None | 6.4 | 35.2 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w32 | 22380.2 | 22159.8 | 214.0 | None | 6.4 | 35.2 |
| azure_conv.csv | 1.5 | shortest | dur_b512_w8 | 22376.4 | 22150.8 | 219.2 | None | 6.4 | 35.2 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w128 | 22807.1 | 22149.3 | 651.4 | None | 6.4 | 98.5 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w32 | 22799.0 | 22132.1 | 660.5 | None | 6.4 | 98.5 |
| azure_conv.csv | 1.5 | shortest | dur_b64_w8 | 22780.2 | 22105.6 | 668.2 | None | 6.4 | 98.5 |
| azure_conv.csv | 1.5 | shortest | miscalib_ps4 | 22001.1 | 14380.0 | None | 7621.1 | None | 52.1 |
| azure_conv.csv | 1.5 | shortest | ref_flat | 24683.9 | 24548.5 | 129.0 | None | 6.4 | 18.5 |

## 十、局限

1. 校准数据由本项目自己的线性代价模型生成，校准臂是**同形先验诊断**，不能作为"离线校准在生产上有效"的证据。
2. 错配臂只测了一个方向（输出系数 ×1.25），没有测截距、上下文系数或噪声强度方向的错配。
3. 判据只覆盖 `shortest`；`hrrn` 只报告，不参与选择与判定。
4. 池的规模由 trace 决定（code 与 conv 不同），拟合精度不可直接跨 trace 比较。
5. 选择集与验证集都在同两条 trace 上，只隔离了 ρ，不隔离 trace 本身。
6. 份额是差值之比；选择集两格的 oracle 差距很小（见第六节的表），因此选中配置的排序对这两格高度敏感，不能读作"错配先验优于同形先验"。
