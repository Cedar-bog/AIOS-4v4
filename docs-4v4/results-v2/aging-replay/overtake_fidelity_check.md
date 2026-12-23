# 补充诊断 J：E3c 保真自检 H3c-8 ① 的口径 T 复核

**预注册、确定性重放**；口径与判据见 `PREREG_v2.md` 的「补充诊断 J」（在看到任何重放结果之前写定）。
脚本 `benchmark/diagnostics_e3c_overtake_fidelity.py`；不修改 `aging-replay/` 的任何既有文件，不重跑墙钟实验，不调用任何真实 API。

## 零、自检

- 重放 73 个 `fifo` 运行，口径 R 三列与归档逐位一致：**是**。
- 重放 73 个 `fifo` 运行，`NUMERIC_COLUMNS` 全部 23 列与归档逐位一致：**是**。

## 一、按变体汇总

| 变体 | fifo 运行数 | 口径 R 越位 > 0 | T-strict 越位 > 0 | T-tie 越位 > 0 | 事件序列与 R0 不同 |
| --- | --- | --- | --- | --- | --- |
| R0 | 33 | 0 | 0 | 0 | 0 |
| R1 | 8 | 0 | 0 | 0 | 0 |
| R2 | 8 | 0 | 0 | 0 | 8 |
| R3 | 8 | 8 | 0 | 0 | 0 |
| R3b | 8 | 8 | 0 | 0 | 0 |
| R3c-post | 8 | 8 | 0 | 0 | 0 |

## 二、口径 R 判为违反的运行（逐条）

| 变体 | 场景 | 种子 | seed_set | 口径 R `overtake_pairs` | T-strict | T-tie | 事件序列与 R0 相同 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R3 | v2_continuous_overload | 0 | main | 16 | 0 | 0 | 是 |
| R3 | v2_continuous_overload | 1 | main | 20 | 0 | 0 | 是 |
| R3 | v2_continuous_overload | 2 | main | 11 | 0 | 0 | 是 |
| R3 | v2_continuous_overload | 3 | main | 20 | 0 | 0 | 是 |
| R3 | v2_continuous_overload | 4 | main | 17 | 0 | 0 | 是 |
| R3 | v2_continuous_long_heavy | 0 | main | 13 | 0 | 0 | 是 |
| R3 | v2_continuous_long_heavy | 1 | main | 19 | 0 | 0 | 是 |
| R3 | v2_continuous_long_heavy | 2 | main | 20 | 0 | 0 | 是 |
| R3b | v2_continuous_overload | 0 | main | 18 | 0 | 0 | 是 |
| R3b | v2_continuous_overload | 1 | main | 17 | 0 | 0 | 是 |
| R3b | v2_continuous_overload | 2 | main | 12 | 0 | 0 | 是 |
| R3b | v2_continuous_overload | 3 | main | 16 | 0 | 0 | 是 |
| R3b | v2_continuous_overload | 4 | main | 15 | 0 | 0 | 是 |
| R3b | v2_continuous_long_heavy | 0 | main | 18 | 0 | 0 | 是 |
| R3b | v2_continuous_long_heavy | 1 | main | 19 | 0 | 0 | 是 |
| R3b | v2_continuous_long_heavy | 2 | main | 17 | 0 | 0 | 是 |
| R3c-post | v2_continuous_overload | 0 | main | 16 | 0 | 0 | 是 |
| R3c-post | v2_continuous_overload | 1 | main | 20 | 0 | 0 | 是 |
| R3c-post | v2_continuous_overload | 2 | main | 11 | 0 | 0 | 是 |
| R3c-post | v2_continuous_overload | 3 | main | 20 | 0 | 0 | 是 |
| R3c-post | v2_continuous_overload | 4 | main | 17 | 0 | 0 | 是 |
| R3c-post | v2_continuous_long_heavy | 0 | main | 13 | 0 | 0 | 是 |
| R3c-post | v2_continuous_long_heavy | 1 | main | 19 | 0 | 0 | 是 |
| R3c-post | v2_continuous_long_heavy | 2 | main | 20 | 0 | 0 | 是 |

## 三、口径 T 判为违反的运行（若有）

- 无：T-strict 与 T-tie 在全部运行上都是 0。

## 四、判据结论

- 口径 R 判为违反：24 / 73；T-strict：0 / 73；T-tie：0 / 73。
- 事件序列与 R0 不同的运行：8 / 73。
- 成立的假设：**H-J1**。
- H3c-8 ① 的违反全部是口径 R 的伪影；该检查作废，R3 / R3b / R3c-post 的作废理由必须改写，并按补充诊断 K 做敏感性复核。
- 口径 R 的三列在 E3c 归档中一律作废；`aging-replay/` 的既有文件未修改。

