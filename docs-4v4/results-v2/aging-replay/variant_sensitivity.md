# 补充诊断 K：E3c 三个变体处置的敏感性复核

**预注册、只读**；口径与判据见 `PREREG_v2.md` 的「补充诊断 K」（在看到任何结果之前写定）。触发条件：补充诊断 J 判定 H-J1 成立。
脚本 `benchmark/diagnostics_e3c_variant_sensitivity.py`；数据来源只有归档 `aging-replay/raw_runs.csv`，不重放、不发起任何运行，不修改 `aging-replay/` 的任何既有文件。

## 零、自检

- 全部 876 行、23 列重算的 `_identity` 与归档 `summary.json` 逐位一致：**是**。
- 全部 876 行重算的 `_monotone` 与归档 `summary.json` 逐位一致：**是**。
- 附加自检（不在预注册判据内）：`_fidelity_checks` 与归档逐位一致：**是**；归档的 `fifo_overtake_violations` = 24 是口径 R 数值，已作废。

## 一、口径

- 比较列：`NUMERIC_COLUMNS` 23 → **20**（剔除 `overtake_pairs` / `overtaken_requests` / `max_overtaken`）。
- 口径 (a) **排除**：仅 R0 / R1 / R2，588 行。
- 口径 (b) **包含**：全部六个变体，876 行。
- `_crosscheck` 与 `_verdicts` 在源码里硬编码 `variant == "R0"`，两种口径下完全相同，本诊断不重复计算。

## 二、H-K1：恒等性（`_identity`）

共有条目 12 条（R0 / R1 / R2），两种口径下逐条不一致的条目数：**0**。

| 变体 | 场景 | 比较 | 种子 | (a) 比较值 / 不一致 | (b) 比较值 / 不一致 | 相同 |
| --- | --- | --- | --- | --- | --- | --- |
| R0 | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 60 / 0 | 60 / 0 | 是 |
| R0 | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 60 / 0 | 60 / 0 | 是 |
| R0 | v2_continuous_overload | ratio_0 vs hrrn | 5 | 100 / 0 | 100 / 0 | 是 |
| R0 | v2_continuous_overload | ratio_inf vs shortest | 5 | 100 / 0 | 100 / 0 | 是 |
| R1 | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 60 / 0 | 60 / 0 | 是 |
| R1 | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 60 / 0 | 60 / 0 | 是 |
| R1 | v2_continuous_overload | ratio_0 vs hrrn | 5 | 100 / 0 | 100 / 0 | 是 |
| R1 | v2_continuous_overload | ratio_inf vs shortest | 5 | 100 / 0 | 100 / 0 | 是 |
| R2 | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 60 / 0 | 60 / 0 | 是 |
| R2 | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 60 / 0 | 60 / 0 | 是 |
| R2 | v2_continuous_overload | ratio_0 vs hrrn | 5 | 100 / 0 | 100 / 0 | 是 |
| R2 | v2_continuous_overload | ratio_inf vs shortest | 5 | 100 / 0 | 100 / 0 | 是 |

仅口径 (b) 有的条目 12 条（重新纳入的 R3 / R3b / R3c-post）：

| 变体 | 场景 | 比较 | 种子 | 比较值 | 不一致 | 仍不一致 |
| --- | --- | --- | --- | --- | --- | --- |
| R3 | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 60 | 0 | 否 |
| R3 | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 60 | 0 | 否 |
| R3 | v2_continuous_overload | ratio_0 vs hrrn | 5 | 100 | 0 | 否 |
| R3 | v2_continuous_overload | ratio_inf vs shortest | 5 | 100 | 0 | 否 |
| R3b | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 60 | 0 | 否 |
| R3b | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 60 | 0 | 否 |
| R3b | v2_continuous_overload | ratio_0 vs hrrn | 5 | 100 | 0 | 否 |
| R3b | v2_continuous_overload | ratio_inf vs shortest | 5 | 100 | 0 | 否 |
| R3c-post | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 60 | 0 | 否 |
| R3c-post | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 60 | 0 | 否 |
| R3c-post | v2_continuous_overload | ratio_0 vs hrrn | 5 | 100 | 0 | 否 |
| R3c-post | v2_continuous_overload | ratio_inf vs shortest | 5 | 100 | 0 | 否 |

- **H-K1 成立**（判据：共有条目逐条相同；包含变体只是增加条目）。

## 三、H-K2：单调性（`_monotone`）

共有条目 42 条，两种口径下逐条不一致的条目数：**0**。

| 变体 | 口径 | 条目数 | 方向一致 | 全部严格 | reverse 合计 | ties 合计 |
| --- | --- | --- | --- | --- | --- | --- |
| R0 | 排除 | 14 | 7 | 7 | 17 | 1 |
| R1 | 排除 | 14 | 7 | 7 | 17 | 1 |
| R2 | 排除 | 14 | 6 | 6 | 15 | 1 |
| R0 | 包含 | 14 | 7 | 7 | 17 | 1 |
| R1 | 包含 | 14 | 7 | 7 | 17 | 1 |
| R2 | 包含 | 14 | 6 | 6 | 15 | 1 |
| R3 | 包含 | 14 | 7 | 7 | 13 | 6 |
| R3b | 包含 | 14 | 7 | 7 | 14 | 4 |
| R3c-post | 包含 | 14 | 7 | 7 | 10 | 6 |

- **H-K2 成立**（判据：共有条目逐条相同；包含变体只是增加条目）。

## 四、H-K3：保真自检剩余四项

| 检查 | 口径 (a) 排除 | 口径 (b) 包含 |
| --- | --- | --- |
| `delivered_violations` | 0 | 0 |
| `peak_concurrency_violations` | 0 | 0 |
| `notify_violations` | 0 | 0 |
| `branch_mismatch_runs` | 0 | 0 |
| 口径 R `fifo_overtake_violations`（已作废，仅记录） | 0 | 24 |

- **H-K3 成立**（判据：剔除三列后剩余四项在两种口径下都是 0 违反）。

## 五、判据结论

- H-K1：成立；H-K2：成立；H-K3：成立。
- 三个假设全部成立：恒等性、单调性与剩余四项保真检查都不受「排除三个变体」这一处置影响；两种口径的数字都已在上文给出，不得只报有利的一侧。
- 无论成立与否，报告 5.21 与附录 B / C 中「本报告不使用它们的任何指标」的处置必须改写：其触发条件（H3c-8 ① 未通过）已由补充诊断 J 判定为口径 R 伪影。
- `aging-replay/` 的既有文件未修改；口径 R 的三列在本归档中一律作废。

