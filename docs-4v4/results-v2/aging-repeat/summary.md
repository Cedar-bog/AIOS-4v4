# E3b 诊断结果（2026-12-23）

预注册见 `PREREG_v2.md` §E3b；脚本 `benchmark/experiments_aging_repeat.py`。
E3b 是事后诊断，不得用于加强任何验证性结论。

## 一、E3b-1 策略等价性单元检验（确定性）

| 预测区间 | 比较 | 队列数 | argmax 不一致 |
| --- | --- | --- | --- |
| measured | hrrn_vs_ratio0 | 2000 | 0 |
| measured | shortest_vs_ratio_inf | 2000 | 0 |
| stress | hrrn_vs_ratio0 | 2000 | 0 |
| stress | shortest_vs_ratio_inf | 2000 | 477 |

- `stress/shortest_vs_ratio_inf` 首个不一致样例：`{"length": 3, "now": 100.0, "preds": [788.633908, 0.662576, 0.495075], "waits": [2.019158, 4.123771, 6.97384], "left_index": 2, "right_index": 1}`

## 二、E3b-2 墙钟重复运行噪声

- 场景 `v2_continuous_overload`、种子 [0, 1]、条件 ['shortest', 'ratio_inf']、每个 (种子, 条件) 重复 3 次，共 12 次运行。

### 同条件重复的一致性

| 种子 | 条件 | 重复数 | 数值列 | 完全相同的列 |
| --- | --- | --- | --- | --- |
| 0 | ratio_inf | 3 | 24 | 6 |
| 0 | shortest | 3 | 24 | 6 |
| 1 | ratio_inf | 3 | 24 | 6 |
| 1 | shortest | 3 | 24 | 6 |

### 关键指标的 run-to-run 极差

| 种子 | 条件 | 指标 | min | max | 极差 | 相对极差 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | ratio_inf | response_mean | 1006.456 | 1366.222 | 359.766 | 0.3021 |
| 0 | ratio_inf | response_p95 | 3110.000 | 4125.000 | 1015.000 | 0.2772 |
| 0 | ratio_inf | queue_mean | 776.489 | 1090.011 | 313.522 | 0.3346 |
| 0 | ratio_inf | queue_max | 4296.000 | 5109.000 | 813.000 | 0.1717 |
| 0 | ratio_inf | long_p99_queue_wait_ms | 3891.000 | 4875.000 | 984.000 | 0.2228 |
| 0 | ratio_inf | jain_slowdown | 0.264 | 0.337 | 0.072 | 0.2423 |
| 0 | ratio_inf | goodput_rps | 26.482 | 31.646 | 5.164 | 0.1798 |
| 0 | ratio_inf | pred_mae | 122.207 | 135.655 | 13.448 | 0.1033 |
| 0 | ratio_inf | overtake_pairs | 3588.000 | 4174.000 | 586.000 | 0.1547 |
| 0 | shortest | response_mean | 1021.194 | 1326.372 | 305.178 | 0.2658 |
| 0 | shortest | response_p95 | 3234.000 | 4000.000 | 766.000 | 0.2138 |
| 0 | shortest | queue_mean | 790.894 | 1072.189 | 281.295 | 0.3093 |
| 0 | shortest | queue_max | 4343.000 | 4938.000 | 595.000 | 0.1307 |
| 0 | shortest | long_p99_queue_wait_ms | 3844.000 | 4578.000 | 734.000 | 0.1777 |
| 0 | shortest | jain_slowdown | 0.298 | 0.328 | 0.030 | 0.0971 |
| 0 | shortest | goodput_rps | 29.615 | 32.362 | 2.747 | 0.0879 |
| 0 | shortest | pred_mae | 123.158 | 140.184 | 17.026 | 0.1321 |
| 0 | shortest | overtake_pairs | 3645.000 | 4063.000 | 418.000 | 0.1078 |
| 1 | ratio_inf | response_mean | 955.817 | 1218.533 | 262.716 | 0.2512 |
| 1 | ratio_inf | response_p95 | 3766.000 | 3906.000 | 140.000 | 0.0367 |
| 1 | ratio_inf | queue_mean | 737.233 | 981.672 | 244.439 | 0.2976 |
| 1 | ratio_inf | queue_max | 4125.000 | 4375.000 | 250.000 | 0.0583 |
| 1 | ratio_inf | long_p99_queue_wait_ms | 4125.000 | 4375.000 | 250.000 | 0.0583 |
| 1 | ratio_inf | jain_slowdown | 0.258 | 0.334 | 0.076 | 0.2663 |
| 1 | ratio_inf | goodput_rps | 31.735 | 32.544 | 0.809 | 0.0251 |
| 1 | ratio_inf | pred_mae | 110.161 | 121.112 | 10.951 | 0.0962 |
| 1 | ratio_inf | overtake_pairs | 4007.000 | 4644.000 | 637.000 | 0.1507 |
| 1 | shortest | response_mean | 961.461 | 1259.967 | 298.506 | 0.2811 |
| 1 | shortest | response_p95 | 3766.000 | 3922.000 | 156.000 | 0.0409 |
| 1 | shortest | queue_mean | 743.317 | 1019.300 | 275.983 | 0.3300 |
| 1 | shortest | queue_max | 4391.000 | 4531.000 | 140.000 | 0.0315 |
| 1 | shortest | long_p99_queue_wait_ms | 4391.000 | 4531.000 | 140.000 | 0.0315 |
| 1 | shortest | jain_slowdown | 0.258 | 0.332 | 0.074 | 0.2588 |
| 1 | shortest | goodput_rps | 31.304 | 32.450 | 1.146 | 0.0357 |
| 1 | shortest | pred_mae | 110.451 | 128.617 | 18.166 | 0.1557 |
| 1 | shortest | overtake_pairs | 4028.000 | 4533.000 | 505.000 | 0.1203 |

### `shortest` 与 `ratio_inf` 逐次对比

| 种子 | 重复序号 | 不同的列 | 总列数 | 示例 |
| --- | --- | --- | --- | --- |
| 0 | 0 | 17 | 24 | response_mean, response_p50, response_p95, response_p99, queue_mean, queue_p95 |
| 0 | 1 | 18 | 24 | response_mean, response_p50, response_p95, response_p99, queue_mean, queue_p95 |
| 0 | 2 | 18 | 24 | response_mean, response_p50, response_p95, response_p99, queue_mean, queue_p95 |
| 1 | 0 | 18 | 24 | response_mean, response_p50, response_p95, response_p99, queue_mean, queue_p95 |
| 1 | 1 | 13 | 24 | response_mean, response_p99, queue_mean, queue_p95, queue_max, long_p99_queue_wait_ms |
| 1 | 2 | 14 | 24 | response_mean, response_p95, queue_mean, queue_p95, queue_max, long_p99_queue_wait_ms |

### 执行顺序（交错）与漂移

| 全局序号 | 种子 | 条件 | 重复 | response_mean | queue_max |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | shortest | 0 | 1096.278 | 4375.0 |
| 1 | 0 | ratio_inf | 0 | 1006.456 | 4296.0 |
| 2 | 0 | shortest | 1 | 1021.194 | 4343.0 |
| 3 | 0 | ratio_inf | 1 | 1200.189 | 4797.0 |
| 4 | 0 | shortest | 2 | 1326.372 | 4938.0 |
| 5 | 0 | ratio_inf | 2 | 1366.222 | 5109.0 |
| 6 | 1 | shortest | 0 | 1259.967 | 4531.0 |
| 7 | 1 | ratio_inf | 0 | 1218.533 | 4125.0 |
| 8 | 1 | shortest | 1 | 961.461 | 4391.0 |
| 9 | 1 | ratio_inf | 1 | 955.817 | 4375.0 |
| 10 | 1 | shortest | 2 | 964.861 | 4391.0 |
| 11 | 1 | ratio_inf | 2 | 963.178 | 4375.0 |

| 种子 | 条件 | 首次序号 | 末次序号 | 首次 response_mean | 末次 | 差 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | shortest | 0 | 4 | 1096.278 | 1326.372 | 230.094 |
| 0 | ratio_inf | 1 | 5 | 1006.456 | 1366.222 | 359.766 |
| 1 | shortest | 6 | 10 | 1259.967 | 964.861 | -295.106 |
| 1 | ratio_inf | 7 | 11 | 1218.533 | 963.178 | -255.355 |

