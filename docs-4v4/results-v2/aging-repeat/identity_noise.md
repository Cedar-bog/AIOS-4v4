# E3b 补充诊断：E3 归档内的恒等对噪声下限（只读；2026-12-23）

**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_identity_noise.py`。只读 E3 归档，不发起任何运行，不修改 E3 归档。

## 一、三对策略在 E3 口径下决策恒等的依据

- `ratio_0` vs `hrrn`：`argmax(1 + wait*1000/pred)` 与 `argmax(wait*1000/pred)` 同解（加常数不改变 argmax），两侧同用 `max(1.0, predict)`，同分都取最靠前下标——对任意估计器恒等。
- `ratio_inf` vs `shortest`：E3 用 `k = 1e9`；比值上界 = 最大等待 ms / 最小预测 ms，而 `CalibratedPredictor.prior/predict` 均以 `max(1.0, ...)` 收尾，故比值上界 ≤ `queue_max_ms` ≪ 1e9，比值分支永不触发，退回 `argmin(max(1.0, predict))`；预测恒 ≥ 1.0 时截断是恒等映射，与 `make_shortest_first` 的 `argmin(predict)` 相同。
- `aging_5.0` vs `shortest`：非老化分支直接复用 `make_shortest_first`；当该次运行 `queue_max < 5000 ms` 时，任何请求在任何选择时刻的等待都 < 5 s，老化分支永不触发。

## 二、逐（场景, 比较, 种子）的实测差异

| 场景 | 比较 | 种子 | 决策恒等 | 依据 | 不同列/总列 | 超出 E3b-2 噪声带 | 最大 |Δ| (指标) | response_mean Δ | queue_max Δ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | ratio_0 vs hrrn | 0 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 18/23 | 1 | 443.000 (overtake_pairs) | 52.983 | -282.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 1 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 18/23 | 13 | -1374.000 (queue_max) | -757.822 | -1374.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 2 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 18/23 | 7 | -953.000 (queue_max) | -393.400 | -953.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 3 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 18/23 | 16 | 5953.000 (queue_max) | 1668.606 | 5953.0 |
| v2_continuous_overload | ratio_0 vs hrrn | 4 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 18/23 | 5 | -766.000 (queue_p95) | -445.339 | -641.0 |
| v2_continuous_overload | ratio_inf vs shortest | 0 | 是 | 比值上界 5156.0 << k=1e9，比值分支永不触发 | 18/23 | 0 | -751.000 (response_p95) | -248.839 | -703.0 |
| v2_continuous_overload | ratio_inf vs shortest | 1 | 是 | 比值上界 4625.0 << k=1e9，比值分支永不触发 | 18/23 | 5 | -1015.000 (total_completion_ms) | -458.356 | -547.0 |
| v2_continuous_overload | ratio_inf vs shortest | 2 | 是 | 比值上界 4984.0 << k=1e9，比值分支永不触发 | 17/23 | 0 | -343.000 (response_p95) | 18.572 | 62.0 |
| v2_continuous_overload | ratio_inf vs shortest | 3 | 是 | 比值上界 4875.0 << k=1e9，比值分支永不触发 | 18/23 | 7 | 1234.000 (total_completion_ms) | 352.678 | 875.0 |
| v2_continuous_overload | ratio_inf vs shortest | 4 | 是 | 比值上界 4468.0 << k=1e9，比值分支永不触发 | 18/23 | 2 | -813.000 (long_p99_queue_wait_ms) | -271.383 | -735.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 0 | 否 | queue_max 5203.0 ms ≥ θ=5000 ms，老化分支可能触发 | 18/23 | 4 | -656.000 (queue_max) | 107.866 | -656.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 1 | 是 | queue_max 4375.0 ms < θ=5000 ms，老化分支永不触发 | 18/23 | 9 | -1250.000 (total_completion_ms) | -578.611 | -797.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 2 | 是 | queue_max 4890.0 ms < θ=5000 ms，老化分支永不触发 | 18/23 | 0 | -202.000 (response_p95) | -5.406 | -32.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 3 | 是 | queue_max 4000.0 ms < θ=5000 ms，老化分支永不触发 | 14/23 | 0 | -124.000 (overtake_pairs) | -13.911 | 0.0 |
| v2_continuous_overload | aging_5.0 vs shortest | 4 | 是 | queue_max 4485.0 ms < θ=5000 ms，老化分支永不触发 | 18/23 | 2 | -781.000 (long_p99_queue_wait_ms) | -297.028 | -718.0 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 0 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 16/23 | 0 | -47.000 (response_p99) | -3.272 | 0.0 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 1 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 18/23 | 3 | 953.000 (response_p99) | 351.139 | 813.0 |
| v2_continuous_long_heavy | ratio_0 vs hrrn | 2 | 是 | argmax(1+r) ≡ argmax(r)，两侧同用 max(1.0, pred) | 17/23 | 0 | 172.000 (queue_max) | 18.811 | 172.0 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 0 | 是 | 比值上界 5218.0 << k=1e9，比值分支永不触发 | 17/23 | 0 | 391.000 (response_p95) | 40.550 | -48.0 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 1 | 是 | 比值上界 5265.0 << k=1e9，比值分支永不触发 | 17/23 | 0 | -32.000 (overtake_pairs) | -2.722 | -1.0 |
| v2_continuous_long_heavy | ratio_inf vs shortest | 2 | 是 | 比值上界 5031.0 << k=1e9，比值分支永不触发 | 18/23 | 0 | -234.000 (response_p95) | -4.844 | 31.0 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 0 | 否 | queue_max 5062.0 ms ≥ θ=5000 ms，老化分支可能触发 | 17/23 | 0 | 281.000 (response_p95) | 31.789 | -204.0 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 1 | 否 | queue_max 5047.0 ms ≥ θ=5000 ms，老化分支可能触发 | 18/23 | 0 | -266.000 (queue_p95) | -22.150 | -219.0 |
| v2_continuous_long_heavy | aging_5.0 vs shortest | 2 | 否 | queue_max 5016.0 ms ≥ θ=5000 ms，老化分支可能触发 | 18/23 | 0 | -125.000 (queue_p95) | -22.822 | 16.0 |

- 决策恒等的比较 20 / 24 个；其中「不同列 = 0」的比较 0 个。

## 三、恒等对噪声 I(m) 与 E3b-2 噪声带 N(m)

`I(m)` = 全部**决策恒等**比较中 `|Δ|` 的最大值；`N(m)` = E3b-2 重复运行的极差。

| 指标 | I(m) | 中位 |Δ| | 超出 N(m) 的比较数 | 取最大值处 | N(m) | I(m) > N(m) |
| --- | --- | --- | --- | --- | --- | --- |
| response_mean | 1668.6060 | 271.3830 | 6 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 359.7660 | 是 |
| response_p50 | 781.0000 | 188.0000 | 6 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed1 | 313.0000 | 是 |
| response_p95 | 5734.0000 | 515.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1015.0000 | 是 |
| response_p99 | 5906.0000 | 250.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1062.0000 | 是 |
| queue_mean | 1412.7450 | 263.4890 | 8 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 313.5220 | 是 |
| queue_p95 | 5922.0000 | 439.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1016.0000 | 是 |
| queue_max | 5953.0000 | 641.0000 | 4 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 813.0000 | 是 |
| long_p99_queue_wait_ms | 5953.0000 | 641.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 984.0000 | 是 |
| jain_slowdown | 0.2994 | 0.0356 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 0.0758 | 是 |
| jain_response | 0.2896 | 0.0111 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 0.0889 | 是 |
| goodput_rps | 16.4350 | 1.7300 | 4 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 5.1640 | 是 |
| total_completion_ms | 5594.0000 | 437.0000 | 4 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 1109.0000 | 是 |
| peak_concurrency | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| pred_mae | 321.9860 | 16.2410 | 9 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 18.1660 | 是 |
| pred_bias | 174.4770 | 2.5260 | 3 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 7.1910 | 是 |
| pred_spearman | 0.0875 | 0.0151 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed4 | 0.0488 | 是 |
| overtake_pairs | 1038.0000 | 393.0000 | 5 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed1 | 637.0000 | 是 |
| overtaken_requests | 25.0000 | 6.0000 | 5 / 20 | v2_continuous_overload/aging_5.0 vs shortest/seed1 | 14.0000 | 是 |
| max_overtaken | 33.0000 | 4.0000 | 2 / 20 | v2_continuous_overload/ratio_0 vs hrrn/seed3 | 24.0000 | 是 |
| delivered | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| requests | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| notify_missing | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |
| notify_duplicate | 0.0000 | 0.0000 | 0 / 20 | None | 0.0000 | 否 |

- 决策恒等的比较值共 460 个，其中 **70 个**（15.2%）超出 E3b-2 噪声带；`I(m) > N(m)` 的指标 18 / 23 个。因此 E3b-2 的噪声带低估了 E3 框架的噪声尾，「超出噪声带」不得读作策略效应。

