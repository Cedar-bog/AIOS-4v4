# E13b 退化格机制诊断（探索性，运行后追加）

由 `python -m benchmark.degenerate_cells` 生成。在 E12 同一个确定性重放器上重放 γ=1，
记录每次派发的候选数、候选预测值与等待时长，把「γ=1 与 FIFO 逐请求相同」的格分成
`no_opportunity`（队列里从来没有第二个请求）、`flat_score`（有候选可比但队首恒胜）、
`reorders`（至少一次选了非队首）。**这是看到 E13 结果之后才提出的问题，全部按探索性处理。**

## 两种口径下的机制分布

| 口径 | 估计器 | no_opportunity | flat_score | reorders |
| --- | --- | --- | --- | --- |
| pool/source | oracle | 2 | 0 | 16 |
| pool/source | calibrated | 2 | 2 | 14 |
| pool/source | sliding | 2 | 0 | 16 |
| replay/C=1 | oracle | 0 | 0 | 18 |
| replay/C=1 | calibrated | 0 | 2 | 16 |
| replay/C=1 | sliding | 0 | 0 | 18 |

## 退化格的逐格细节

**pool/source**（8 格）

| 实现 | 估计器 | 机制 | 容量 | 有候选的派发 | 重排 | 平均候选 | 预测 min/max ms | 预测极差比 | 最小领先余量 | 派发内预测极差 中位/最大 | 派发内等待极差 中位 | 最强竞争者比值 最大 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| real/steady_mechanism/batched | oracle | no_opportunity | 3 | 0 | 0 | 1.0 | 594.0 / 17266.0 | 29.0673 | None | None / None | None | None |
| real/steady_mechanism/batched | calibrated | no_opportunity | 3 | 0 | 0 | 1.0 | 604.114 / 11188.8 | 18.521 | None | None / None | None | None |
| real/steady_mechanism/batched | sliding | no_opportunity | 3 | 0 | 0 | 1.0 | 500.0 / 11924.333 | 23.8487 | None | None / None | None | None |
| real/steady_mechanism/bounded_fifo | oracle | no_opportunity | 3 | 0 | 0 | 1.0 | 687.0 / 13062.0 | 19.0131 | None | None / None | None | None |
| real/steady_mechanism/bounded_fifo | calibrated | no_opportunity | 3 | 0 | 0 | 1.0 | 617.507 / 10762.744 | 17.4293 | None | None / None | None | None |
| real/steady_mechanism/bounded_fifo | sliding | no_opportunity | 3 | 0 | 0 | 1.0 | 500.0 / 11687.0 | 23.374 | None | None / None | None | None |
| real-v7/seed0/fifo | calibrated | flat_score | 1 | 75 | 0 | 3.45 | 6518.761 / 8900.036 | 1.3653 | 1.050509 | 1.0863 / 1.2568 | 6.0844 | 0.945 |
| real-v7/seed0/hrrn_sliding | calibrated | flat_score | 1 | 66 | 0 | 2.562 | 6135.837 / 8148.618 | 1.328 | 1.070659 | 1.0439 / 1.2025 | 5.0375 | 0.922048 |

**replay/C=1**（2 格）

| 实现 | 估计器 | 机制 | 容量 | 有候选的派发 | 重排 | 平均候选 | 预测 min/max ms | 预测极差比 | 最小领先余量 | 派发内预测极差 中位/最大 | 派发内等待极差 中位 | 最强竞争者比值 最大 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| real-v7/seed0/fifo | calibrated | flat_score | 1 | 75 | 0 | 3.45 | 7255.883 / 10586.164 | 1.459 | 1.026278 | 1.1111 / 1.2303 | 6.0844 | 0.970427 |
| real-v7/seed0/hrrn_sliding | calibrated | flat_score | 1 | 66 | 0 | 2.562 | 7018.093 / 10358.164 | 1.4759 | 1.012564 | 1.0693 / 1.3141 | 5.0375 | 0.985066 |

## 派发内离散度（全部格，按 root × 估计器 × 口径）

`派发内预测极差` 与 `派发内等待极差` 只在有 ≥2 个候选的派发上统计，取各格中位数再取平均；
`最强竞争者比值` = max_i (w_i/p_i) / (w_h/p_h)，>1 即出现重排。

| root | 估计器 | 口径 | 格数 | 有重排的格 | 派发内预测极差 | 派发内等待极差 | 最强竞争者比值（格内最大值的平均） |
| --- | --- | --- | --- | --- | --- | --- | --- |
| real | oracle | pool/source | 5 | 3 | 1.445 | 5.4182 | 6.6487 |
| real-v3 | oracle | pool/source | 8 | 8 | 1.5648 | 6.4688 | 7.9933 |
| real-v7 | oracle | pool/source | 5 | 5 | 1.3728 | 5.6877 | 7.3051 |
| real | calibrated | pool/source | 5 | 3 | 1.0916 | 5.3189 | 9.4222 |
| real-v3 | calibrated | pool/source | 8 | 8 | 1.6525 | 6.4034 | 10.8428 |
| real-v7 | calibrated | pool/source | 5 | 3 | 1.1131 | 5.8347 | 0.9828 |
| real | sliding | pool/source | 5 | 3 | 1.1318 | 5.1292 | 3.4637 |
| real-v3 | sliding | pool/source | 8 | 8 | 1.2426 | 6.3586 | 6.9512 |
| real-v7 | sliding | pool/source | 5 | 5 | 1.1629 | 5.8904 | 1.2173 |
| real | oracle | replay/C=1 | 5 | 5 | 1.507 | 5.7303 | 6.7511 |
| real-v3 | oracle | replay/C=1 | 8 | 8 | 1.5648 | 6.4688 | 7.9933 |
| real-v7 | oracle | replay/C=1 | 5 | 5 | 1.3728 | 5.6877 | 7.3051 |
| real | calibrated | replay/C=1 | 5 | 5 | 1.1143 | 5.6707 | 8.7672 |
| real-v3 | calibrated | replay/C=1 | 8 | 8 | 1.5738 | 6.4034 | 7.1946 |
| real-v7 | calibrated | replay/C=1 | 5 | 3 | 1.1154 | 5.8347 | 1.0242 |
| real | sliding | replay/C=1 | 5 | 5 | 1.1528 | 5.8405 | 4.3247 |
| real-v3 | sliding | replay/C=1 | 8 | 8 | 1.2426 | 6.3586 | 6.9512 |
| real-v7 | sliding | replay/C=1 | 5 | 5 | 1.1629 | 5.8904 | 1.2173 |

- `最强竞争者比值 > 1` 与 `n_reorder > 0` 不一致的格：0 个。

## 与 E12 已写出 CSV 的交叉校验

- `docs-4v4/results-v2/hrrn-gamma-18`：54 格，`n_reorder == 0` 与 `n_start_changed_vs_fifo == 0` 不一致的格 0 个。
- `docs-4v4/results-v2/hrrn-gamma-e5-18`：54 格，`n_reorder == 0` 与 `n_start_changed_vs_fifo == 0` 不一致的格 0 个。
