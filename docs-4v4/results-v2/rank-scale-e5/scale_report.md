# E11 预测值变换下的不变性

离线、确定性重放。19 个实现 × 3 个基线估计器 × 6 个策略 × 14 个变换，共 4788 次重放。
确定性自检（同一配置重放两次逐请求相同）：通过。
标定口径：replay（逐位沿用 E5/E6/E7 重放的 `real_replay.calibration_for`，标定根 `docs-4v4/results-v2/real`；loocv root：real）。
重放容量：C=1（覆盖源容量，与 E5/E7 重放同口径）。

## H11.1 只看序的策略对任意严格递增变换不变（验证性）

- 比较数 2223，轨迹逐请求相同 2223。
- 最大起点差 0.000e+00 s，最大终点差 0.000e+00 s。
- 同一批比较里 MAE/服务均值的最大值 11004.5961。
- 判定：**通过**。

## H11.2 hrrn 对正缩放不变、对非线性单调变换敏感（验证性）

- 缩放族且未触发截断：342/342 逐请求相同，最大起点差 0.000e+00 s。
- 其余族（幂/平移/对数）：272/285 轨迹改变，响应均值最大改变 7508.85 ms。
- 判定：**通过**。

## H11.3 ratio_threshold 对缩放等变（k → k·c）（验证性）

- 未触发截断的比较：684/684 逐请求相同。
- 全部比较 912，其中触发截断 228 次、截断下仍相同 12 次。
- 判定：**通过**。

## H11.4 幂变换能否改善 hrrn（探索性）

- 单元数 114，其中响应均值改善 51 个。
- 最好的一格：real-v3/seed0/fifo / oracle / pow_2，Δ响应均值 -1196.012 ms。
- 探索性假设，不判定通过与否；无论结果如何都按原样报告。

## H11.5 max(1.0, ·) 截断破坏缩放不变性（验证性，边界）

- hrrn 在缩放族下触发截断 114 次，其中轨迹改变 108 次。
- ratio_threshold 等变检验中触发截断 228 次，其中轨迹改变 216 次。
- 判定：**通过**。

| 实现 | 估计器 | 变换 | 截断比例 | 起点改变数 | Δ响应均值 ms |
| --- | --- | --- | --- | --- | --- |
| real/overload_policies/bounded_aging_shortest | oracle | scale_1e-6 | 1.0 | 21 | 2921.075 |
| real/overload_policies/bounded_aging_shortest | oracle | scale_1e-4 | 0.675 | 21 | 2921.075 |
| real/overload_policies/bounded_aging_shortest | calibrated | scale_1e-6 | 1.0 | 17 | 2378.575 |
| real/overload_policies/bounded_aging_shortest | calibrated | scale_1e-4 | 0.75 | 17 | 2378.575 |
| real/overload_policies/bounded_aging_shortest | sliding | scale_1e-6 | 1.0 | 8 | 1294.175 |
| real/overload_policies/bounded_aging_shortest | sliding | scale_1e-4 | 0.725 | 8 | 1294.175 |
| real/overload_policies/bounded_fifo | oracle | scale_1e-6 | 1.0 | 17 | 2270.725 |
| real/overload_policies/bounded_fifo | oracle | scale_1e-4 | 0.675 | 17 | 2270.725 |
