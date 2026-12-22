# E3b 补充诊断：`aging_shortest(θ)` 与 `shortest` 的等价边界（2026-12-23）

**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_unit.py`。只用于解释 E3b-D3 重判里 H3.1 的结果，不发起任何运行，不修改 E3 归档。

## 一、确定性单元检验

| θ (s) | 区间 | 队列数 | 老化分支触发 | argmax 不一致 |
| --- | --- | --- | --- | --- |
| 0.25 | sub | 2000 | 0 | 0 |
| 0.25 | super | 2000 | 1772 | 1278 |
| 1.0 | sub | 2000 | 0 | 0 |
| 1.0 | super | 2000 | 1772 | 1278 |
| 5.0 | sub | 2000 | 0 | 0 |
| 5.0 | super | 2000 | 1772 | 1278 |

- θ=0.25 `super` 首个不一致样例：`{"length": 2, "preds": [768.972586, 611.604335], "waits": [0.428191, 0.300955], "aging_index": 0, "shortest_index": 1}`
- θ=1.0 `super` 首个不一致样例：`{"length": 2, "preds": [768.972586, 611.604335], "waits": [1.712765, 1.203818], "aging_index": 0, "shortest_index": 1}`
- θ=5.0 `super` 首个不一致样例：`{"length": 2, "preds": [768.972586, 611.604335], "waits": [8.563823, 6.019091], "aging_index": 0, "shortest_index": 1}`

## 二、E3 归档中老化分支可能生效的运行数（只读）

老化分支只有在存在等待 ≥ θ 的请求时才可能与 `shortest` 不同，因此 `queue_max ≥ θ` 的运行数是「该条件下两者可能不等价」的运行数上界。

| 场景 | 条件 | 运行数 | queue_max (ms) | queue_max ≥ 0.25s | queue_max ≥ 1.0s | queue_max ≥ 5.0s |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_long_heavy | aging_0.25 | 3 | 2141.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | aging_1.0 | 3 | 2110.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | aging_5.0 | 3 | 5062.0 | 3 | 3 | 3 |
| v2_continuous_long_heavy | fifo | 3 | 2828.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | hrrn | 3 | 3000.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | ratio_0 | 3 | 3000.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | ratio_0.5 | 3 | 3031.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | ratio_1 | 3 | 3015.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | ratio_2 | 3 | 2984.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | ratio_4 | 3 | 3250.0 | 3 | 3 | 0 |
| v2_continuous_long_heavy | ratio_inf | 3 | 5265.0 | 3 | 3 | 3 |
| v2_continuous_long_heavy | shortest | 3 | 5266.0 | 3 | 3 | 3 |
| v2_continuous_overload | aging_0.25 | 5 | 3718.0 | 5 | 5 | 0 |
| v2_continuous_overload | aging_1.0 | 5 | 3610.0 | 5 | 5 | 0 |
| v2_continuous_overload | aging_5.0 | 5 | 5203.0 | 5 | 5 | 1 |
| v2_continuous_overload | fifo | 5 | 3454.0 | 5 | 5 | 0 |
| v2_continuous_overload | hrrn | 5 | 4375.0 | 5 | 5 | 0 |
| v2_continuous_overload | ratio_0 | 5 | 7750.0 | 5 | 5 | 1 |
| v2_continuous_overload | ratio_0.5 | 5 | 4625.0 | 5 | 5 | 0 |
| v2_continuous_overload | ratio_1 | 5 | 3563.0 | 5 | 5 | 0 |
| v2_continuous_overload | ratio_2 | 5 | 3610.0 | 5 | 5 | 0 |
| v2_continuous_overload | ratio_4 | 5 | 3641.0 | 5 | 5 | 0 |
| v2_continuous_overload | ratio_inf | 5 | 5156.0 | 5 | 5 | 1 |
| v2_continuous_overload | shortest | 5 | 5859.0 | 5 | 5 | 3 |

