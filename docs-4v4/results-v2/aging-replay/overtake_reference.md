# 只读诊断：实盘 `overtake_pairs` 的参考顺序（E8 hires 运行）

脚本 `benchmark/diagnostics_overtake_reference.py`；**事后、只读、未预注册**。
不修改 E3 / E3b / E8 任何归档。E8 场景为 `v2_continuous_steady`（ρ = 0.85），
与 E3 的过载场景不同，因此本表只用于判定**指标定义**，不用于比较条件优劣。

| 条件 | 种子 | A 复刻 `_overtaking` | A 最大被越 | B enqueue `ts` | C enqueue `ts_hr` | D 计划到达 + `ts_hr` | C 最大被越 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `bounded_fifo` | 0 | 18 | 3 | 0 | 0 | 4 | 0 |
| `bounded_fifo` | 1 | 21 | 2 | 0 | 0 | 2 | 0 |
| `bounded_fifo` | 2 | 13 | 2 | 0 | 0 | 3 | 0 |
| `bounded_fifo` | 3 | 12 | 2 | 0 | 0 | 0 | 0 |
| `bounded_fifo` | 4 | 13 | 2 | 0 | 0 | 2 | 0 |
| `bounded_hrrn_calibrated` | 0 | 212 | 11 | 179 | 209 | 211 | 11 |
| `bounded_hrrn_calibrated` | 1 | 65 | 4 | 42 | 56 | 61 | 4 |
| `bounded_hrrn_calibrated` | 2 | 105 | 8 | 68 | 104 | 106 | 8 |
| `bounded_hrrn_calibrated` | 3 | 30 | 4 | 16 | 26 | 26 | 4 |
| `bounded_hrrn_calibrated` | 4 | 63 | 5 | 50 | 65 | 69 | 5 |

## 合计（5 个种子）

| 条件 | A | B | C | D |
| --- | --- | --- | --- | --- |
| `bounded_fifo` | 77 | 0 | 0 | 11 |
| `bounded_hrrn_calibrated` | 475 | 355 | 460 | 473 |
