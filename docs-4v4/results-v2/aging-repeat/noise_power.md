# E3b 补充诊断：E3 胜出阈值在实测噪声下是否可分辨（只读；2026-12-23）

**事后补充诊断，未预注册**；脚本 `benchmark/experiments_aging_noise_power.py`。只读 E3 归档与 E3b-2 噪声带，不发起任何运行，不修改任何归档。

## 一、口径

- 单次运行标准差 `σ̂(m) = N(m) / 1.693`（`N(m)` 是 E3b-2 中 3 次重复的极差，`d2(n=3) = 1.693`）。
- 均值差标准误 `se = √2 · σ̂ / √n`（条件与 fifo 是两次独立运行）；最小可分辨效应 `MDE = 1.96 · se`。
- 比值型指标把 MDE 除以 fifo 均值换算到比值尺度；jain 用绝对差尺度。
- 判据：`MDE < |阈值 − 1|`（jain 为 `MDE < 0.05`）时该阈值**可分辨**，否则该阈值在当前种子数下**不可分辨**。
- 偏置方向：`N(m)` 取 4 组极差的最大值，除以 `d2` 后略高估 σ（对 MDE 保守）；但 `identity_noise` 显示 `I(m) > N(m)`（18/23 指标），噪声尾比正态假设更厚，故下表 MDE 是**乐观下界**。
- 噪声带只在 `v2_continuous_overload` 的 `shortest` / `ratio_inf` 上测得；`v2_continuous_long_heavy` 行属于**外推**。

## 二、逐（场景, 判据指标）的可分辨性

| 场景 | 指标 | 阈值 | 种子数 | N(m) | σ̂ | fifo 均值 | MDE | 阈值余量 | 可分辨 | 需要的种子数 | I(m)/N(m) | 噪声带实测于本场景 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | response_mean | 0.95 | 5 | 359.7660 | 212.5021 | 1656.0766 | 0.1591 | 0.0500 | 否 | 51 | 4.64 | 是 |
| v2_continuous_overload | response_p95 | 1.05 | 5 | 1015.0000 | 599.5275 | 2706.2000 | 0.2746 | 0.0500 | 否 | 151 | 5.65 | 是 |
| v2_continuous_overload | long_p99_queue_wait_ms | 1.2 | 5 | 984.0000 | 581.2168 | 2559.6000 | 0.2815 | 0.2000 | 否 | 10 | 6.05 | 是 |
| v2_continuous_overload | jain_slowdown | -0.05 | 5 | 0.0758 | 0.0448 | 0.5446 | 0.0555 | 0.0500 | 否 | 7 | 3.95 | 是 |
| v2_continuous_long_heavy | response_mean | 0.95 | 3 | 359.7660 | 212.5021 | 1256.2040 | 0.2707 | 0.0500 | 否 | 88 | 4.64 | 否（外推） |
| v2_continuous_long_heavy | response_p95 | 1.05 | 3 | 1015.0000 | 599.5275 | 2213.3333 | 0.4335 | 0.0500 | 否 | 226 | 5.65 | 否（外推） |
| v2_continuous_long_heavy | long_p99_queue_wait_ms | 1.2 | 3 | 984.0000 | 581.2168 | 1911.6667 | 0.4866 | 0.2000 | 否 | 18 | 6.05 | 否（外推） |
| v2_continuous_long_heavy | jain_slowdown | -0.05 | 3 | 0.0758 | 0.0448 | 0.5274 | 0.0717 | 0.0500 | 否 | 7 | 3.95 | 否（外推） |

- `v2_continuous_overload`：4 个胜出阈值中 **0 个可分辨**、4 个不可分辨（噪声带实测于本场景）。
- `v2_continuous_long_heavy`：4 个胜出阈值中 **0 个可分辨**、4 个不可分辨（噪声带为外推）。

## 三、逐条件的观测效应 vs MDE

「观测值」= 条件均值 ÷ fifo 均值（jain 为绝对差）；「效应」= |观测值 − 无效应值|；「效应可分辨」= 效应 > MDE。

| 场景 | 条件 | 指标 | 观测值 | 阈值 | 是否满足阈值 | 效应 | MDE | 效应可分辨 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | shortest | response_mean | 0.7618 | 0.95 | 是 | 0.2382 | 0.1591 | 是 |
| v2_continuous_overload | shortest | response_p95 | 1.5820 | 1.05 | 否 | 0.5820 | 0.2746 | 是 |
| v2_continuous_overload | shortest | long_p99_queue_wait_ms | 1.8985 | 1.2 | 否 | 0.8985 | 0.2815 | 是 |
| v2_continuous_overload | shortest | jain_slowdown | -0.2224 | -0.05 | 否 | 0.2224 | 0.0555 | 是 |
| v2_continuous_overload | hrrn | response_mean | 0.9388 | 0.95 | 是 | 0.0612 | 0.1591 | 否 |
| v2_continuous_overload | hrrn | response_p95 | 1.1986 | 1.05 | 否 | 0.1986 | 0.2746 | 否 |
| v2_continuous_overload | hrrn | long_p99_queue_wait_ms | 1.3381 | 1.2 | 否 | 0.3381 | 0.2815 | 是 |
| v2_continuous_overload | hrrn | jain_slowdown | -0.0407 | -0.05 | 是 | 0.0407 | 0.0555 | 否 |
| v2_continuous_overload | aging_0.25 | response_mean | 0.8862 | 0.95 | 是 | 0.1138 | 0.1591 | 否 |
| v2_continuous_overload | aging_0.25 | response_p95 | 0.8916 | 1.05 | 是 | 0.1084 | 0.2746 | 否 |
| v2_continuous_overload | aging_0.25 | long_p99_queue_wait_ms | 0.8779 | 1.2 | 是 | 0.1221 | 0.2815 | 否 |
| v2_continuous_overload | aging_0.25 | jain_slowdown | 0.0069 | -0.05 | 是 | 0.0069 | 0.0555 | 否 |
| v2_continuous_overload | aging_1.0 | response_mean | 0.7929 | 0.95 | 是 | 0.2071 | 0.1591 | 是 |
| v2_continuous_overload | aging_1.0 | response_p95 | 0.8673 | 1.05 | 是 | 0.1327 | 0.2746 | 否 |
| v2_continuous_overload | aging_1.0 | long_p99_queue_wait_ms | 0.8387 | 1.2 | 是 | 0.1613 | 0.2815 | 否 |
| v2_continuous_overload | aging_1.0 | jain_slowdown | -0.0397 | -0.05 | 是 | 0.0397 | 0.0555 | 否 |
| v2_continuous_overload | aging_5.0 | response_mean | 0.6668 | 0.95 | 是 | 0.3332 | 0.1591 | 是 |
| v2_continuous_overload | aging_5.0 | response_p95 | 1.4711 | 1.05 | 否 | 0.4711 | 0.2746 | 是 |
| v2_continuous_overload | aging_5.0 | long_p99_queue_wait_ms | 1.7214 | 1.2 | 否 | 0.7214 | 0.2815 | 是 |
| v2_continuous_overload | aging_5.0 | jain_slowdown | -0.2514 | -0.05 | 否 | 0.2514 | 0.0555 | 是 |
| v2_continuous_overload | ratio_0 | response_mean | 0.9539 | 0.95 | 否 | 0.0461 | 0.1591 | 否 |
| v2_continuous_overload | ratio_0 | response_p95 | 1.3915 | 1.05 | 否 | 0.3915 | 0.2746 | 是 |
| v2_continuous_overload | ratio_0 | long_p99_queue_wait_ms | 1.5493 | 1.2 | 否 | 0.5493 | 0.2815 | 是 |
| v2_continuous_overload | ratio_0 | jain_slowdown | -0.0864 | -0.05 | 否 | 0.0864 | 0.0555 | 是 |
| v2_continuous_overload | ratio_0.5 | response_mean | 0.7999 | 0.95 | 是 | 0.2001 | 0.1591 | 是 |
| v2_continuous_overload | ratio_0.5 | response_p95 | 1.0323 | 1.05 | 是 | 0.0323 | 0.2746 | 否 |
| v2_continuous_overload | ratio_0.5 | long_p99_queue_wait_ms | 1.1477 | 1.2 | 是 | 0.1477 | 0.2815 | 否 |
| v2_continuous_overload | ratio_0.5 | jain_slowdown | -0.0631 | -0.05 | 否 | 0.0631 | 0.0555 | 是 |
| v2_continuous_overload | ratio_1 | response_mean | 0.7050 | 0.95 | 是 | 0.2950 | 0.1591 | 是 |
| v2_continuous_overload | ratio_1 | response_p95 | 0.9318 | 1.05 | 是 | 0.0682 | 0.2746 | 否 |
| v2_continuous_overload | ratio_1 | long_p99_queue_wait_ms | 1.0158 | 1.2 | 是 | 0.0158 | 0.2815 | 否 |
| v2_continuous_overload | ratio_1 | jain_slowdown | -0.0342 | -0.05 | 是 | 0.0342 | 0.0555 | 否 |
| v2_continuous_overload | ratio_2 | response_mean | 0.7169 | 0.95 | 是 | 0.2831 | 0.1591 | 是 |
| v2_continuous_overload | ratio_2 | response_p95 | 0.9792 | 1.05 | 是 | 0.0208 | 0.2746 | 否 |
| v2_continuous_overload | ratio_2 | long_p99_queue_wait_ms | 1.0840 | 1.2 | 是 | 0.0840 | 0.2815 | 否 |
| v2_continuous_overload | ratio_2 | jain_slowdown | -0.0477 | -0.05 | 是 | 0.0477 | 0.0555 | 否 |
| v2_continuous_overload | ratio_4 | response_mean | 0.7225 | 0.95 | 是 | 0.2775 | 0.1591 | 是 |
| v2_continuous_overload | ratio_4 | response_p95 | 1.0012 | 1.05 | 是 | 0.0012 | 0.2746 | 否 |
| v2_continuous_overload | ratio_4 | long_p99_queue_wait_ms | 1.1331 | 1.2 | 是 | 0.1331 | 0.2815 | 否 |
| v2_continuous_overload | ratio_4 | jain_slowdown | -0.0861 | -0.05 | 否 | 0.0861 | 0.0555 | 是 |
| v2_continuous_overload | ratio_inf | response_mean | 0.6885 | 0.95 | 是 | 0.3115 | 0.1591 | 是 |
| v2_continuous_overload | ratio_inf | response_p95 | 1.4676 | 1.05 | 否 | 0.4676 | 0.2746 | 是 |
| v2_continuous_overload | ratio_inf | long_p99_queue_wait_ms | 1.8105 | 1.2 | 否 | 0.8105 | 0.2815 | 是 |
| v2_continuous_overload | ratio_inf | jain_slowdown | -0.2278 | -0.05 | 否 | 0.2278 | 0.0555 | 是 |
| v2_continuous_long_heavy | shortest | response_mean | 0.8024 | 0.95 | 是 | 0.1976 | 0.2707 | 否 |
| v2_continuous_long_heavy | shortest | response_p95 | 1.6989 | 1.05 | 否 | 0.6989 | 0.4335 | 是 |
| v2_continuous_long_heavy | shortest | long_p99_queue_wait_ms | 2.6129 | 1.2 | 否 | 1.6129 | 0.4866 | 是 |
| v2_continuous_long_heavy | shortest | jain_slowdown | -0.2915 | -0.05 | 否 | 0.2915 | 0.0717 | 是 |
| v2_continuous_long_heavy | hrrn | response_mean | 0.8731 | 0.95 | 是 | 0.1269 | 0.2707 | 否 |
| v2_continuous_long_heavy | hrrn | response_p95 | 0.9883 | 1.05 | 是 | 0.0117 | 0.4335 | 否 |
| v2_continuous_long_heavy | hrrn | long_p99_queue_wait_ms | 1.2532 | 1.2 | 否 | 0.2532 | 0.4866 | 否 |
| v2_continuous_long_heavy | hrrn | jain_slowdown | -0.0105 | -0.05 | 是 | 0.0105 | 0.0717 | 否 |
| v2_continuous_long_heavy | aging_0.25 | response_mean | 0.9210 | 0.95 | 是 | 0.0790 | 0.2707 | 否 |
| v2_continuous_long_heavy | aging_0.25 | response_p95 | 0.9485 | 1.05 | 是 | 0.0515 | 0.4335 | 否 |
| v2_continuous_long_heavy | aging_0.25 | long_p99_queue_wait_ms | 0.9428 | 1.2 | 是 | 0.0572 | 0.4866 | 否 |
| v2_continuous_long_heavy | aging_0.25 | jain_slowdown | -0.0333 | -0.05 | 是 | 0.0333 | 0.0717 | 否 |
| v2_continuous_long_heavy | aging_1.0 | response_mean | 0.8539 | 0.95 | 是 | 0.1461 | 0.2707 | 否 |
| v2_continuous_long_heavy | aging_1.0 | response_p95 | 0.9226 | 1.05 | 是 | 0.0774 | 0.4335 | 否 |
| v2_continuous_long_heavy | aging_1.0 | long_p99_queue_wait_ms | 0.8800 | 1.2 | 是 | 0.1200 | 0.4866 | 否 |
| v2_continuous_long_heavy | aging_1.0 | jain_slowdown | -0.0681 | -0.05 | 否 | 0.0681 | 0.0717 | 否 |
| v2_continuous_long_heavy | aging_5.0 | response_mean | 0.7989 | 0.95 | 是 | 0.2011 | 0.2707 | 否 |
| v2_continuous_long_heavy | aging_5.0 | response_p95 | 1.7248 | 1.05 | 否 | 0.7248 | 0.4335 | 是 |
| v2_continuous_long_heavy | aging_5.0 | long_p99_queue_wait_ms | 2.5501 | 1.2 | 否 | 1.5501 | 0.4866 | 是 |
| v2_continuous_long_heavy | aging_5.0 | jain_slowdown | -0.2926 | -0.05 | 否 | 0.2926 | 0.0717 | 是 |
| v2_continuous_long_heavy | ratio_0 | response_mean | 0.9704 | 0.95 | 否 | 0.0296 | 0.2707 | 否 |
| v2_continuous_long_heavy | ratio_0 | response_p95 | 1.0684 | 1.05 | 否 | 0.0684 | 0.4335 | 否 |
| v2_continuous_long_heavy | ratio_0 | long_p99_queue_wait_ms | 1.4249 | 1.2 | 否 | 0.4249 | 0.4866 | 否 |
| v2_continuous_long_heavy | ratio_0 | jain_slowdown | -0.0289 | -0.05 | 是 | 0.0289 | 0.0717 | 否 |
| v2_continuous_long_heavy | ratio_0.5 | response_mean | 0.8584 | 0.95 | 是 | 0.1416 | 0.2707 | 否 |
| v2_continuous_long_heavy | ratio_0.5 | response_p95 | 0.9765 | 1.05 | 是 | 0.0235 | 0.4335 | 否 |
| v2_continuous_long_heavy | ratio_0.5 | long_p99_queue_wait_ms | 1.2342 | 1.2 | 否 | 0.2342 | 0.4866 | 否 |
| v2_continuous_long_heavy | ratio_0.5 | jain_slowdown | -0.0174 | -0.05 | 是 | 0.0174 | 0.0717 | 否 |
| v2_continuous_long_heavy | ratio_1 | response_mean | 0.8559 | 0.95 | 是 | 0.1441 | 0.2707 | 否 |
| v2_continuous_long_heavy | ratio_1 | response_p95 | 0.9834 | 1.05 | 是 | 0.0166 | 0.4335 | 否 |
| v2_continuous_long_heavy | ratio_1 | long_p99_queue_wait_ms | 1.2260 | 1.2 | 否 | 0.2260 | 0.4866 | 否 |
| v2_continuous_long_heavy | ratio_1 | jain_slowdown | -0.0196 | -0.05 | 是 | 0.0196 | 0.0717 | 否 |
| v2_continuous_long_heavy | ratio_2 | response_mean | 0.8597 | 0.95 | 是 | 0.1403 | 0.2707 | 否 |
| v2_continuous_long_heavy | ratio_2 | response_p95 | 0.9765 | 1.05 | 是 | 0.0235 | 0.4335 | 否 |
| v2_continuous_long_heavy | ratio_2 | long_p99_queue_wait_ms | 1.2150 | 1.2 | 否 | 0.2150 | 0.4866 | 否 |
| v2_continuous_long_heavy | ratio_2 | jain_slowdown | -0.0211 | -0.05 | 是 | 0.0211 | 0.0717 | 否 |
| v2_continuous_long_heavy | ratio_4 | response_mean | 0.8396 | 0.95 | 是 | 0.1604 | 0.2707 | 否 |
| v2_continuous_long_heavy | ratio_4 | response_p95 | 1.0494 | 1.05 | 是 | 0.0494 | 0.4335 | 否 |
| v2_continuous_long_heavy | ratio_4 | long_p99_queue_wait_ms | 1.2614 | 1.2 | 否 | 0.2614 | 0.4866 | 否 |
| v2_continuous_long_heavy | ratio_4 | jain_slowdown | -0.1005 | -0.05 | 否 | 0.1005 | 0.0717 | 是 |
| v2_continuous_long_heavy | ratio_inf | response_mean | 0.8111 | 0.95 | 是 | 0.1889 | 0.2707 | 否 |
| v2_continuous_long_heavy | ratio_inf | response_p95 | 1.7227 | 1.05 | 否 | 0.7227 | 0.4335 | 是 |
| v2_continuous_long_heavy | ratio_inf | long_p99_queue_wait_ms | 2.6045 | 1.2 | 否 | 1.6045 | 0.4866 | 是 |
| v2_continuous_long_heavy | ratio_inf | jain_slowdown | -0.3042 | -0.05 | 否 | 0.3042 | 0.0717 | 是 |

- `v2_continuous_overload`：满足阈值的 (条件, 指标) 共 27 个，其中效应可分辨的只有 **8** 个。
- `v2_continuous_long_heavy`：满足阈值的 (条件, 指标) 共 25 个，其中效应可分辨的只有 **0** 个。

## 四、读法

- 阈值不可分辨**不是**「策略无差异」的证据，也**不是**「策略有差异」的证据；它只说明在 E3 的墙钟框架与当前种子数下，该阈值无法与噪声区分，相应判定只能记为**不可判定**。
- 「需要的种子数」按正态假设与 `N(m)` 给出；由于 `I(m) > N(m)`，实际需要更多，且增加种子数只能压低随机噪声，不能消除框架的系统性偏差。

