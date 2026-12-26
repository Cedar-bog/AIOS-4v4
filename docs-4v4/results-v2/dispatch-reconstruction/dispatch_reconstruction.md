# 补充诊断 F：重建派发时刻口径的爆炸半径（只读）

脚本 `benchmark/diagnostics_dispatch_reconstruction.py`；假设与判据见 `PREREG_v2.md` 的「补充诊断 F」一节，**在看到任何结果之前写定**。
不修改任何归档，不发起任何运行。

- 口径 R（重建）= 计划 `arrival_offset_ms` + `queue_wait_ms`，参考顺序 = 计划到达；
- 口径 T（真实，预注册）= `events.jsonl` 的 `enqueue` / `exec_start` 时间戳（有 `ts_hr` 用 `ts_hr`，否则用 `ts`）；
- 口径 T'（事后敏感性，未预注册）= 同 T，但一律用 1 ms 量化的 `ts`。`requests.csv` 的 `queue_wait_ms` 恰好等于 `(exec_start.ts - enqueue.ts) * 1000`（实测最大差 0.000000 ms），因此 T' 与 R 共享同一个派发时间基准，R 与 T' 的差别只来自「参考顺序用计划到达」；T' 与 T 的差别只来自量化。

## 表 1：越位对数（`overtake_pairs`）

| root | 运行 | 请求 | 事件时钟 | R | T | T' | R/T | 计划参考+真派发 | 真参考+重建派发 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `real` | `overload_policies/bounded_aging_shortest` | 40/40 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real` | `overload_policies/bounded_fifo` | 40/40 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real` | `overload_policies/bounded_hrrn` | 40/40 | ts | 5 | 5 | 5 | 1.00 | 5 | 5 |
| `real` | `steady_mechanism/batched` | 40/40 | ts | 3 | 0 | 0 | ∞ | 0 | 3 |
| `real` | `steady_mechanism/bounded_fifo` | 40/40 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real-v3` | `seed0/fifo` | 80/80 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real-v3` | `seed0/hrrn_calibrated` | 80/80 | ts | 38 | 38 | 38 | 1.00 | 38 | 38 |
| `real-v3` | `seed0/hrrn_sliding` | 80/80 | ts | 57 | 57 | 57 | 1.00 | 57 | 57 |
| `real-v3` | `seed0/shortest_calibrated` | 80/80 | ts | 128 | 128 | 128 | 1.00 | 128 | 128 |
| `real-v3` | `seed1/fifo` | 80/80 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real-v3` | `seed1/hrrn_calibrated` | 80/80 | ts | 28 | 28 | 28 | 1.00 | 28 | 28 |
| `real-v3` | `seed1/hrrn_sliding` | 80/80 | ts | 22 | 22 | 22 | 1.00 | 22 | 22 |
| `real-v3` | `seed1/shortest_calibrated` | 80/80 | ts | 69 | 69 | 69 | 1.00 | 69 | 69 |
| `real-v7` | `seed0/fifo` | 80/80 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real-v7` | `seed0/hrrn_calibrated` | 80/80 | ts | 2 | 2 | 2 | 1.00 | 2 | 2 |
| `real-v7` | `seed0/hrrn_sliding` | 80/80 | ts | 1 | 1 | 1 | 1.00 | 1 | 1 |
| `real-v7` | `seed1/fifo` | 80/80 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real-v7` | `seed1/hrrn_calibrated` | 80/80 | ts | 0 | 0 | 0 | — | 0 | 0 |
| `real-v7` | `seed1/hrrn_sliding` | 80/80 | ts | 3 | 3 | 3 | 1.00 | 3 | 3 |
| `hires` | `batched/seed0` | 180/180 | ts_hr | 315 | 0 | 0 | ∞ | 3 | 318 |
| `hires` | `batched/seed1` | 180/180 | ts_hr | 282 | 0 | 0 | ∞ | 3 | 285 |
| `hires` | `batched/seed2` | 180/180 | ts_hr | 318 | 0 | 0 | ∞ | 1 | 319 |
| `hires` | `batched/seed3` | 180/180 | ts_hr | 306 | 0 | 0 | ∞ | 1 | 307 |
| `hires` | `batched/seed4` | 180/180 | ts_hr | 320 | 0 | 0 | ∞ | 0 | 320 |
| `hires` | `bounded_fifo/seed0` | 180/180 | ts_hr | 18 | 0 | 0 | ∞ | 4 | 14 |
| `hires` | `bounded_fifo/seed1` | 180/180 | ts_hr | 21 | 0 | 0 | ∞ | 2 | 21 |
| `hires` | `bounded_fifo/seed2` | 180/180 | ts_hr | 13 | 0 | 0 | ∞ | 3 | 12 |
| `hires` | `bounded_fifo/seed3` | 180/180 | ts_hr | 12 | 0 | 0 | ∞ | 0 | 12 |
| `hires` | `bounded_fifo/seed4` | 180/180 | ts_hr | 13 | 0 | 0 | ∞ | 2 | 13 |
| `hires` | `bounded_hrrn_calibrated/seed0` | 180/180 | ts_hr | 212 | 209 | 179 | 1.01 | 211 | 214 |
| `hires` | `bounded_hrrn_calibrated/seed1` | 180/180 | ts_hr | 65 | 56 | 42 | 1.16 | 61 | 66 |
| `hires` | `bounded_hrrn_calibrated/seed2` | 180/180 | ts_hr | 105 | 104 | 68 | 1.01 | 106 | 103 |
| `hires` | `bounded_hrrn_calibrated/seed3` | 180/180 | ts_hr | 30 | 26 | 16 | 1.15 | 26 | 32 |
| `hires` | `bounded_hrrn_calibrated/seed4` | 180/180 | ts_hr | 63 | 65 | 50 | 0.97 | 69 | 65 |
| `hires` | `notify/seed0` | 180/180 | ts_hr | 2856 | 0 | 0 | ∞ | 1 | 2857 |
| `hires` | `notify/seed1` | 180/180 | ts_hr | 1484 | 0 | 0 | ∞ | 1 | 1485 |
| `hires` | `notify/seed2` | 180/180 | ts_hr | 1351 | 0 | 0 | ∞ | 6 | 1357 |
| `hires` | `notify/seed3` | 180/180 | ts_hr | 1591 | 2 | 0 | 795.50 | 14 | 1607 |
| `hires` | `notify/seed4` | 180/180 | ts_hr | 1733 | 0 | 0 | ∞ | 4 | 1737 |
| `hires` | `original/seed0` | 180/180 | ts_hr | 1827 | 0 | 0 | ∞ | 1 | 1828 |
| `hires` | `original/seed1` | 180/180 | ts_hr | 1551 | 0 | 0 | ∞ | 2 | 1553 |
| `hires` | `original/seed2` | 180/180 | ts_hr | 1654 | 0 | 0 | ∞ | 2 | 1656 |
| `hires` | `original/seed3` | 180/180 | ts_hr | 1695 | 0 | 0 | ∞ | 1 | 1694 |
| `hires` | `original/seed4` | 180/180 | ts_hr | 2218 | 0 | 0 | ∞ | 2 | 2220 |

## 表 2：派发顺序的不一致对数

| root | 运行 | R vs T | 占比 | R vs T' | 占比 | T' vs T | 派发并列(ts) | 入队偏移 σ(ms) | 入队偏移极差(ms) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `real` | `overload_policies/bounded_aging_shortest` | 0/780 | 0.000% | 0/780 | 0.000% | 0 | 0 | 6.458 | 26.374 |
| `real` | `overload_policies/bounded_fifo` | 0/780 | 0.000% | 0/780 | 0.000% | 0 | 0 | 6.167 | 22.978 |
| `real` | `overload_policies/bounded_hrrn` | 0/780 | 0.000% | 0/780 | 0.000% | 0 | 0 | 6.256 | 23.377 |
| `real` | `steady_mechanism/batched` | 3/780 | 0.385% | 3/780 | 0.385% | 0 | 8 | 7.233 | 29.265 |
| `real` | `steady_mechanism/bounded_fifo` | 0/780 | 0.000% | 0/780 | 0.000% | 0 | 0 | 6.12 | 25.871 |
| `real-v3` | `seed0/fifo` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.306 | 28.198 |
| `real-v3` | `seed0/hrrn_calibrated` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.58 | 29.675 |
| `real-v3` | `seed0/hrrn_sliding` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.485 | 27.915 |
| `real-v3` | `seed0/shortest_calibrated` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.166 | 24.534 |
| `real-v3` | `seed1/fifo` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.142 | 28.749 |
| `real-v3` | `seed1/hrrn_calibrated` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 5.789 | 25.666 |
| `real-v3` | `seed1/hrrn_sliding` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.121 | 27.755 |
| `real-v3` | `seed1/shortest_calibrated` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.09 | 26.061 |
| `real-v7` | `seed0/fifo` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.492 | 27.342 |
| `real-v7` | `seed0/hrrn_calibrated` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 24.379 | 225.117 |
| `real-v7` | `seed0/hrrn_sliding` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 38.518 | 355.157 |
| `real-v7` | `seed1/fifo` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.062 | 31.258 |
| `real-v7` | `seed1/hrrn_calibrated` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 6.37 | 29.428 |
| `real-v7` | `seed1/hrrn_sliding` | 0/3160 | 0.000% | 0/3160 | 0.000% | 0 | 0 | 23.433 | 207.776 |
| `hires` | `batched/seed0` | 318/16110 | 1.974% | 318/16110 | 1.974% | 0 | 155 | 4.678 | 16.273 |
| `hires` | `batched/seed1` | 285/16110 | 1.769% | 282/16110 | 1.750% | 3 | 153 | 4.949 | 16.613 |
| `hires` | `batched/seed2` | 319/16110 | 1.980% | 318/16110 | 1.974% | 1 | 156 | 4.449 | 15.929 |
| `hires` | `batched/seed3` | 307/16110 | 1.906% | 306/16110 | 1.899% | 1 | 150 | 4.422 | 16.325 |
| `hires` | `batched/seed4` | 320/16110 | 1.986% | 320/16110 | 1.986% | 0 | 156 | 4.279 | 16.685 |
| `hires` | `bounded_fifo/seed0` | 14/16110 | 0.087% | 14/16110 | 0.087% | 0 | 35 | 4.512 | 16.681 |
| `hires` | `bounded_fifo/seed1` | 21/16110 | 0.130% | 21/16110 | 0.130% | 0 | 34 | 4.843 | 15.823 |
| `hires` | `bounded_fifo/seed2` | 12/16110 | 0.074% | 11/16110 | 0.068% | 1 | 31 | 4.469 | 16.216 |
| `hires` | `bounded_fifo/seed3` | 12/16110 | 0.074% | 12/16110 | 0.074% | 0 | 31 | 4.308 | 15.981 |
| `hires` | `bounded_fifo/seed4` | 13/16110 | 0.081% | 12/16110 | 0.074% | 1 | 29 | 4.631 | 16.715 |
| `hires` | `bounded_hrrn_calibrated/seed0` | 17/16110 | 0.106% | 14/16110 | 0.087% | 13 | 35 | 4.528 | 15.7 |
| `hires` | `bounded_hrrn_calibrated/seed1` | 14/16110 | 0.087% | 17/16110 | 0.106% | 9 | 34 | 4.622 | 15.87 |
| `hires` | `bounded_hrrn_calibrated/seed2` | 21/16110 | 0.130% | 16/16110 | 0.099% | 17 | 32 | 4.668 | 17.156 |
| `hires` | `bounded_hrrn_calibrated/seed3` | 10/16110 | 0.062% | 8/16110 | 0.050% | 4 | 31 | 4.012 | 15.583 |
| `hires` | `bounded_hrrn_calibrated/seed4` | 10/16110 | 0.062% | 7/16110 | 0.043% | 9 | 29 | 4.502 | 17.406 |
| `hires` | `notify/seed0` | 2857/16110 | 17.734% | 2856/16110 | 17.728% | 1 | 175 | 4.415 | 16.857 |
| `hires` | `notify/seed1` | 1485/16110 | 9.218% | 1484/16110 | 9.212% | 1 | 172 | 4.046 | 15.78 |
| `hires` | `notify/seed2` | 1357/16110 | 8.423% | 1352/16110 | 8.392% | 5 | 171 | 15.156 | 136.398 |
| `hires` | `notify/seed3` | 1605/16110 | 9.963% | 1591/16110 | 9.876% | 14 | 172 | 218.665 | 971.871 |
| `hires` | `notify/seed4` | 1737/16110 | 10.782% | 1736/16110 | 10.776% | 1 | 174 | 4.494 | 16.582 |
| `hires` | `original/seed0` | 1828/16110 | 11.347% | 1828/16110 | 11.347% | 0 | 172 | 4.491 | 16.673 |
| `hires` | `original/seed1` | 1553/16110 | 9.640% | 1551/16110 | 9.628% | 2 | 172 | 4.249 | 16.197 |
| `hires` | `original/seed2` | 1656/16110 | 10.279% | 1656/16110 | 10.279% | 0 | 171 | 4.689 | 16.341 |
| `hires` | `original/seed3` | 1694/16110 | 10.515% | 1694/16110 | 10.515% | 0 | 171 | 4.856 | 16.091 |
| `hires` | `original/seed4` | 2220/16110 | 13.780% | 2218/16110 | 13.768% | 2 | 173 | 4.59 | 16.425 |

## 表 3：E5 家族 `fixed_order` 保真度的重算（仅 R vs T 顺序不一致的运行）

`重算 R` 应当与归档逐位一致（脚本自身正确性的检验）；`重算 T` 用真实派发顺序。

| root | 运行 | 归档 replay resp | 重算 R | 重算 T | T 相对归档 | 归档 measured 越位 | 重算 measured 越位 | replay 越位 R | replay 越位 T |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `real` | `steady_mechanism/batched` | 8178.275 | 8178.275 | 8178.275 | 0.0% | 3 | 3 | 0 | 0 |
| `hires` | `batched/seed0` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `batched/seed1` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `batched/seed2` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `batched/seed3` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `batched/seed4` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_fifo/seed0` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_fifo/seed1` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_fifo/seed2` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_fifo/seed3` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_fifo/seed4` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_hrrn_calibrated/seed0` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_hrrn_calibrated/seed1` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_hrrn_calibrated/seed2` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_hrrn_calibrated/seed3` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `bounded_hrrn_calibrated/seed4` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `notify/seed0` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `notify/seed1` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `notify/seed2` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `notify/seed3` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `notify/seed4` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `original/seed0` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `original/seed1` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `original/seed2` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `original/seed3` | 无归档 | — | — | — | — | — | — | — |
| `hires` | `original/seed4` | 无归档 | — | — | — | — | — | — | — |

## 判据结论（预注册口径 T）

- **H-F1**：26/44 个运行的重建顺序与真实顺序不同 → 成立。
- **H-F2**：顺序不一致运行中的最大不一致占比 = 17.734%（阈值 1%）→ 不成立（必须重算保真度）。
- **H-F3**：21 个运行的 R/T 越位比落在 [0.5, 2] 之外 → 成立。
- **H-F4（探索性）**：伪差幅度与入队偏移 σ 的 Spearman ρ = -0.6061（p = 1.3e-05，n = 44）。

## 敏感性（事后、未预注册）：把伪差拆成两个缺陷

- 只换参考顺序（口径 T'，派发仍用 1 ms 量化的 `ts`）：26/44 个运行顺序仍不一致，最大不一致占比 17.728%；21 个运行的 R/T' 越位比落在 [0.5, 2] 之外。
- 只换时间分辨率（T' vs T）：最大 17 对顺序不一致，最大 175 个相邻派发并列（量化后）。
- 机制：批量/通知型调度器把同一批请求几乎同时派发，重建式 `计划到达 + queue_wait_ms` 在批内按 `计划到达 − 真实入队` 的抖动排序，而该抖动与入队顺序近似反相关，于是把「同时派发」变成「晚到先派发」。

