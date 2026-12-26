# 补充诊断 I：越位列污染的全归档清点与 E3b-2 自身聚合的重算

**事后修正、只读**；口径与判据见 `PREREG_v2.md` 的「补充诊断 I」（在看到任何重算结果之前写定）。
脚本 `benchmark/diagnostics_overtake_sweep.py`；不修改任何归档，不发起任何运行。

## 零、自检

- 用全部 24 列重算，`repeat_summary.columns` 与归档一致：**是**。
- 用全部 24 列重算，`repeat_summary` 与归档逐位一致：**是**。

## 一、清点（按产生脚本的代码判定来源）

| 文件 | 产生脚本 | 来源判定 | 口径 T 可重算 |
| --- | --- | --- | --- |
| `benchmark/cross_impl_check.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/diagnostics_dispatch_reconstruction.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/diagnostics_identity_diff_no_overtake.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/diagnostics_identity_noise_no_overtake.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/diagnostics_overtake_reference.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/diagnostics_overtake_sweep.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/diagnostics_rejudge_no_overtake.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_aging.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_aging_identity_noise.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_aging_noise_rejudge.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_aging_repeat.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_aging_replay.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_aging_verdicts.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/experiments_rank_scale.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/real_replay.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `benchmark/real_replay_mask.py` | `—` | 产生脚本源码（非数据） | 不适用 |
| `docs-4v4/results-v2/_scratch_replay_v3_seed0/replay_fidelity.csv` | `benchmark/real_replay.py` | 口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms） | 是：实测侧可用口径 T 重算（已由补充诊断 F 处置） |
| `docs-4v4/results-v2/_scratch_replay_v3_seed0/replay_runs.csv` | `benchmark/real_replay.py` | 口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms） | 是：实测侧可用口径 T 重算（已由补充诊断 F 处置） |
| `docs-4v4/results-v2/_scratch_replay_v3_seed0/replay_summary.json` | `benchmark/real_replay.py` | 口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms） | 是：实测侧可用口径 T 重算（已由补充诊断 F 处置） |
| `docs-4v4/results-v2/aging/aging_paired.csv` | `benchmark/experiments_aging.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：同上 |
| `docs-4v4/results-v2/aging/aging_summary.csv` | `benchmark/experiments_aging.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：同上 |
| `docs-4v4/results-v2/aging/identity_diff_no_overtake.json` | `benchmark/diagnostics_identity_diff_no_overtake.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging/identity_diff_no_overtake.md` | `benchmark/diagnostics_identity_diff_no_overtake.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging/raw_runs.csv` | `benchmark/experiments_aging.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：E3 的 job 目录已删除，归档内无 events.jsonl |
| `docs-4v4/results-v2/aging/verdicts.json` | `benchmark/experiments_aging_verdicts.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：读 raw_runs.csv 的口径 R 列 |
| `docs-4v4/results-v2/aging/verdicts.md` | `benchmark/experiments_aging_verdicts.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：读 raw_runs.csv 的口径 R 列 |
| `docs-4v4/results-v2/aging-repeat/attempt1_label_major/raw_runs.csv` | `benchmark/experiments_aging.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：失败尝试归档（label-major 顺序），仅作审计留痕 |
| `docs-4v4/results-v2/aging-repeat/attempt1_label_major/run.log` | `benchmark/experiments_aging_repeat.py` | 运行日志（打印口径 R 数值） | 否：失败尝试归档的日志文本 |
| `docs-4v4/results-v2/aging-repeat/identity_noise.json` | `benchmark/experiments_aging_identity_noise.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：噪声带来自 E3b-2 归档 |
| `docs-4v4/results-v2/aging-repeat/identity_noise.md` | `benchmark/experiments_aging_identity_noise.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：噪声带来自 E3b-2 归档 |
| `docs-4v4/results-v2/aging-repeat/identity_noise_no_overtake.json` | `benchmark/diagnostics_identity_noise_no_overtake.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging-repeat/identity_noise_no_overtake.md` | `benchmark/diagnostics_identity_noise_no_overtake.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging-repeat/raw_runs.csv` | `benchmark/experiments_aging.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：E3b-2 的 job 目录已删除（列由 `_run_job` 产生，`run_repeats` 写出） |
| `docs-4v4/results-v2/aging-repeat/rejudge.json` | `benchmark/experiments_aging_noise_rejudge.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：噪声带来自 E3b-2 归档 |
| `docs-4v4/results-v2/aging-repeat/rejudge.md` | `benchmark/experiments_aging_noise_rejudge.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：噪声带来自 E3b-2 归档 |
| `docs-4v4/results-v2/aging-repeat/rejudge_no_overtake.json` | `benchmark/diagnostics_rejudge_no_overtake.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging-repeat/rejudge_no_overtake.md` | `benchmark/diagnostics_rejudge_no_overtake.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging-repeat/summary.json` | `benchmark/experiments_aging_repeat.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：同上（本诊断重算对象） |
| `docs-4v4/results-v2/aging-repeat/summary.md` | `benchmark/experiments_aging_repeat.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：同上（本诊断重算对象） |
| `docs-4v4/results-v2/aging-replay/overtake_reference.md` | `benchmark/diagnostics_overtake_reference.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/aging-replay/raw_runs.csv` | `benchmark/experiments_aging_replay.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：job 目录已删除；可用确定性重放重新生成（需另行预注册） |
| `docs-4v4/results-v2/aging-replay/summary.md` | `benchmark/experiments_aging_replay.py` | 口径 R：experiments_aging._overtaking（计划到达 + queue_wait_ms） | 否：同上 |
| `docs-4v4/results-v2/aging_repeat_run.log` | `benchmark/experiments_aging_repeat.py` | 运行日志（打印口径 R 数值） | 否：日志文本 |
| `docs-4v4/results-v2/aging_run_long_heavy.log` | `benchmark/experiments_aging.py` | 运行日志（打印口径 R 数值） | 否：日志文本 |
| `docs-4v4/results-v2/aging_run_overload.log` | `benchmark/experiments_aging.py` | 运行日志（打印口径 R 数值） | 否：日志文本 |
| `docs-4v4/results-v2/AUDIT_v2.md` | `—` | 文本引用（报告 / 预注册 / 审计记录） | 不适用 |
| `docs-4v4/results-v2/cross-impl/cross_impl_cells.csv` | `benchmark/cross_impl_check.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：两侧均为离线重放 |
| `docs-4v4/results-v2/dispatch-reconstruction/dispatch_reconstruction.json` | `benchmark/diagnostics_dispatch_reconstruction.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/dispatch-reconstruction/dispatch_reconstruction.md` | `benchmark/diagnostics_dispatch_reconstruction.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/dispatch-reconstruction/overtake_contamination_sweep.json` | `benchmark/diagnostics_dispatch_reconstruction.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/dispatch-reconstruction/overtake_contamination_sweep.md` | `benchmark/diagnostics_dispatch_reconstruction.py` | 审计产物（本轮或既有诊断自身） | 不适用 |
| `docs-4v4/results-v2/PREREG_v2.md` | `—` | 文本引用（报告 / 预注册 / 审计记录） | 不适用 |
| `docs-4v4/results-v2/rank-scale/scale_runs.csv` | `benchmark/experiments_rank_scale.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：离线重放 |
| `docs-4v4/results-v2/rank-scale-18/scale_runs.csv` | `benchmark/experiments_rank_scale.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：离线重放 |
| `docs-4v4/results-v2/rank-scale-19/scale_runs.csv` | `benchmark/experiments_rank_scale.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：离线重放 |
| `docs-4v4/results-v2/rank-scale-e5/scale_runs.csv` | `benchmark/experiments_rank_scale.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：离线重放 |
| `docs-4v4/results-v2/rank-scale-e5-18/scale_runs.csv` | `benchmark/experiments_rank_scale.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：离线重放 |
| `docs-4v4/results-v2/real-replay/replay_fidelity.csv` | `benchmark/real_replay.py` | 口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms） | 是：实测侧可用口径 T 重算（已由补充诊断 F 处置） |
| `docs-4v4/results-v2/real-replay/replay_runs.csv` | `benchmark/real_replay.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：重放侧构造上自洽 |
| `docs-4v4/results-v2/real-replay/replay_summary.json` | `benchmark/real_replay.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：重放侧构造上自洽 |
| `docs-4v4/results-v2/real-replay-mask/mask_runs.csv` | `benchmark/real_replay_mask.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：replay_policy 离线重放 |
| `docs-4v4/results-v2/real-replay-v3/replay_fidelity.csv` | `benchmark/real_replay.py` | 口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms） | 是：实测侧可用口径 T 重算（已由补充诊断 F 处置） |
| `docs-4v4/results-v2/real-replay-v3/replay_runs.csv` | `benchmark/real_replay.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：重放侧构造上自洽 |
| `docs-4v4/results-v2/real-replay-v3/replay_summary.json` | `benchmark/real_replay.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：重放侧构造上自洽 |
| `docs-4v4/results-v2/real-replay-v7/replay_fidelity.csv` | `benchmark/real_replay.py` | 口径 R：real_replay.measured_metrics（计划到达 + queue_wait_ms） | 是：实测侧可用口径 T 重算（已由补充诊断 F 处置） |
| `docs-4v4/results-v2/real-replay-v7/replay_runs.csv` | `benchmark/real_replay.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：重放侧构造上自洽 |
| `docs-4v4/results-v2/real-replay-v7/replay_summary.json` | `benchmark/real_replay.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：重放侧构造上自洽 |
| `docs-4v4/results-v2/real-v3-rho/rho_sweep_runs.csv` | `benchmark/real_rho_sweep.py` | 离线重放：real_replay.overtaking（到达即入队，构造上自洽） | 不适用：replay_policy 离线重放 |
| `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md` | `—` | 文本引用（报告 / 预注册 / 审计记录） | 不适用 |
| `README.md` | `—` | 文本引用（报告 / 预注册 / 审计记录） | 不适用 |

- 命中文件 70 个；来源判定的 marker 校验失败 0 个；未归类 0 个。

## 二、E3b-2 自身聚合的重算（`aging-repeat/summary.json`）

数值列 24 → **21**（剔除 overtake_pairs, overtaken_requests, max_overtaken）。

### 同条件重复的一致性

| 种子 | 条件 | 重复数 | 列数 前→后 | 完全相同的列 前→后 | 三列中完全相同的 |
| --- | --- | --- | --- | --- | --- |
| 0 | ratio_inf | 3 | 24 → 21 | 6 → **6** | 0 |
| 0 | shortest | 3 | 24 → 21 | 6 → **6** | 0 |
| 1 | ratio_inf | 3 | 24 → 21 | 6 → **6** | 0 |
| 1 | shortest | 3 | 24 → 21 | 6 → **6** | 0 |

### `shortest` 与 `ratio_inf` 逐次对比

| 种子 | 重复序号 | 列数 前→后 | 不同的列 前→后 |
| --- | --- | --- | --- |
| 0 | 0 | 24 → 21 | 17 → **15** |
| 0 | 1 | 24 → 21 | 18 → **15** |
| 0 | 2 | 24 → 21 | 18 → **15** |
| 1 | 0 | 24 → 21 | 18 → **15** |
| 1 | 1 | 24 → 21 | 13 → **11** |
| 1 | 2 | 24 → 21 | 14 → **13** |

### 作废的三列的 run-to-run 极差（剔除前，仅供对照）

| 种子 | 条件 | 指标 | 极差 |
| --- | --- | --- | --- |
| 0 | ratio_inf | `overtake_pairs` | 586.000 |
| 0 | ratio_inf | `overtaken_requests` | 4.000 |
| 0 | ratio_inf | `max_overtaken` | 6.000 |
| 0 | shortest | `overtake_pairs` | 418.000 |
| 0 | shortest | `overtaken_requests` | 10.000 |
| 0 | shortest | `max_overtaken` | 1.000 |
| 1 | ratio_inf | `overtake_pairs` | 637.000 |
| 1 | ratio_inf | `overtaken_requests` | 14.000 |
| 1 | ratio_inf | `max_overtaken` | 24.000 |
| 1 | shortest | `overtake_pairs` | 505.000 |
| 1 | shortest | `overtaken_requests` | 5.000 |
| 1 | shortest | `max_overtaken` | 11.000 |

### 剔除后的关键指标极差（判据要求：仍须 ≥ 1 列不完全相同）

| 种子 | 条件 | 指标 | min | max | 极差 | 相对极差 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | ratio_inf | `response_mean` | 1006.456 | 1366.222 | 359.766 | 0.3021 |
| 0 | ratio_inf | `response_p95` | 3110.000 | 4125.000 | 1015.000 | 0.2772 |
| 0 | ratio_inf | `queue_mean` | 776.489 | 1090.011 | 313.522 | 0.3346 |
| 0 | ratio_inf | `queue_max` | 4296.000 | 5109.000 | 813.000 | 0.1717 |
| 0 | ratio_inf | `long_p99_queue_wait_ms` | 3891.000 | 4875.000 | 984.000 | 0.2228 |
| 0 | ratio_inf | `jain_slowdown` | 0.264 | 0.337 | 0.072 | 0.2423 |
| 0 | ratio_inf | `goodput_rps` | 26.482 | 31.646 | 5.164 | 0.1798 |
| 0 | ratio_inf | `pred_mae` | 122.207 | 135.655 | 13.448 | 0.1033 |
| 0 | shortest | `response_mean` | 1021.194 | 1326.372 | 305.178 | 0.2658 |
| 0 | shortest | `response_p95` | 3234.000 | 4000.000 | 766.000 | 0.2138 |
| 0 | shortest | `queue_mean` | 790.894 | 1072.189 | 281.295 | 0.3093 |
| 0 | shortest | `queue_max` | 4343.000 | 4938.000 | 595.000 | 0.1307 |
| 0 | shortest | `long_p99_queue_wait_ms` | 3844.000 | 4578.000 | 734.000 | 0.1777 |
| 0 | shortest | `jain_slowdown` | 0.298 | 0.328 | 0.030 | 0.0971 |
| 0 | shortest | `goodput_rps` | 29.615 | 32.362 | 2.747 | 0.0879 |
| 0 | shortest | `pred_mae` | 123.158 | 140.184 | 17.026 | 0.1321 |
| 1 | ratio_inf | `response_mean` | 955.817 | 1218.533 | 262.716 | 0.2512 |
| 1 | ratio_inf | `response_p95` | 3766.000 | 3906.000 | 140.000 | 0.0367 |
| 1 | ratio_inf | `queue_mean` | 737.233 | 981.672 | 244.439 | 0.2976 |
| 1 | ratio_inf | `queue_max` | 4125.000 | 4375.000 | 250.000 | 0.0583 |
| 1 | ratio_inf | `long_p99_queue_wait_ms` | 4125.000 | 4375.000 | 250.000 | 0.0583 |
| 1 | ratio_inf | `jain_slowdown` | 0.258 | 0.334 | 0.076 | 0.2663 |
| 1 | ratio_inf | `goodput_rps` | 31.735 | 32.544 | 0.809 | 0.0251 |
| 1 | ratio_inf | `pred_mae` | 110.161 | 121.112 | 10.951 | 0.0962 |
| 1 | shortest | `response_mean` | 961.461 | 1259.967 | 298.506 | 0.2811 |
| 1 | shortest | `response_p95` | 3766.000 | 3922.000 | 156.000 | 0.0409 |
| 1 | shortest | `queue_mean` | 743.317 | 1019.300 | 275.983 | 0.3300 |
| 1 | shortest | `queue_max` | 4391.000 | 4531.000 | 140.000 | 0.0315 |
| 1 | shortest | `long_p99_queue_wait_ms` | 4391.000 | 4531.000 | 140.000 | 0.0315 |
| 1 | shortest | `jain_slowdown` | 0.258 | 0.332 | 0.074 | 0.2588 |
| 1 | shortest | `goodput_rps` | 31.304 | 32.450 | 1.146 | 0.0357 |
| 1 | shortest | `pred_mae` | 110.451 | 128.617 | 18.166 | 0.1557 |

## 三、噪声带 `N(m)`

- `overtake_pairs`：`N(m) = 637.000`（seed1/ratio_inf）→ **作废**，不得再用于任何可分辨性判定。
- `overtaken_requests`：`N(m) = 14.000`（seed1/ratio_inf）→ **作废**，不得再用于任何可分辨性判定。
- `max_overtaken`：`N(m) = 24.000`（seed1/ratio_inf）→ **作废**，不得再用于任何可分辨性判定。
- 剔除三列后其余 20 个指标的 `N(m)` 发生变化的有 **0** 个。

## 四、判据结论

- 「完全相同的列」计数：6 / 24 → **6 / 21**（四个分组一致）。
- 剔除后仍有数值列在 3 次重复之间不完全相同：**是**（判据：仍不完全相同 → E3b-2 的定性结论不变；全部相同 → 须重新审视并新增附录 C 一行）。
- 报告与 AUDIT 引用的「24 个数值列只有 6 列完全相同」必须改为剔除后口径（21 列中 6 列），原文数值保留。

## 五、新发现的已归档且被引用的口径 R 数字（判据第 4 条）

| 项 | 归档位置 | 归档值 | 说明 | 被引用于 | 处置 |
| --- | --- | --- | --- | --- | --- |
| E3c H3c-8 ①「`fifo` 的 `overtake_pairs != 0`」违反数 | `docs-4v4/results-v2/aging-replay/summary.{json,md}` | 24 | 24 / 73 个 fifo 运行违反，全部落在变体 R3, R3b, R3c-post | `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md`、`docs-4v4/results-v2/AUDIT_v2.md` | 作废；该数由已作废的口径 R 列产生，H3c-8 ① 的判定须重新审视 |
| E3c H3c-1 / H3c-2 恒等性的比较值分母（含三列） | `docs-4v4/results-v2/aging-replay/identity.md` | 69 / 115 | 比较列 `NUMERIC_COLUMNS` 共 23 列，含三个已作废列 | `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md`、`docs-4v4/results-v2/AUDIT_v2.md` | 作废；三列不再计入分母，重算须另行预注册 |
| E3b-2「24 个数值列只有 6 列完全相同」 | `docs-4v4/results-v2/aging-repeat/summary.{json,md}` | 6 / 24 | 剔除三列后为 6 / 21（见本诊断第二节） | `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md`、`docs-4v4/results-v2/AUDIT_v2.md` | 以剔除后为准，原文数值保留 |
| E3b-2 噪声带 `overtake_pairs` N(m) | `docs-4v4/results-v2/aging-repeat/summary.json` | 637.0 | 由 seed1/ratio_inf 的 run-to-run 极差派生 | `docs-4v4/results-v2/AUDIT_v2.md` | 作废；不得再用于任何可分辨性判定 |
| E3b-2 极差表中的三列行（586 / 418 / 637 / 505 等） | `docs-4v4/results-v2/aging-repeat/summary.md` | 见归档 | 归档保留，仅供对照 | 仅归档 | 作废；归档不改 |
| E3b-2 attempt 1（label-major）归档中的三列 | `docs-4v4/results-v2/aging-repeat/attempt1_label_major/` | 见归档 | 失败尝试的审计留痕 | 仅归档 | 作废；归档保留 |
| E3 / E3b-2 运行日志中打印的 `overtake_pairs=` | `docs-4v4/results-v2/aging_*.log` | 见日志 | 日志文本，不是聚合 | 仅归档 | 作废；日志保留 |

- 本诊断只列出并作废这些数字，**不在本节重算 E3c 的任何聚合**（预注册的重算范围只有 E3b-2 自身聚合）。
- E3c 的 job 目录已删除，归档内没有 `events.jsonl`，因此**不能**在归档上外推口径 T；E3c 是确定性模型实验，可用同一份代码重新生成事件流，该重算必须另行预注册。

