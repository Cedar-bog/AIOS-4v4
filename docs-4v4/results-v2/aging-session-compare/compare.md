# E3h：两次独立会话的逐单元对比（预注册）

口径与判据见 `PREREG_v2.md` §E3h（写于运行之前）；脚本 `benchmark/experiments_aging_session_compare.py`。
**只读对比：S1 = E3f 归档 `aging-arrival/`，S2 = 本轮 `aging-arrival-2/`；不修改任何既有归档，不调用真实 API。**

## 零、自检门

- **G-0**：S2 行数 `96`、`anomalies` `0` 条、`delivered == requests` 全部成立、`e3_response_mean` 与 S1 不一致 `0` 处 → 通过 = **是**。
- **G-1（代码漂移门）**：核对结果 = **通过**（由仓库外的只读 git 命令核对后传入，脚本不调用 git）。`git diff --name-status --diff-filter=MD 29fcbc8..HEAD` 的结果只有 `README.md`、`docs-4v4/results-v2/AUDIT_v2.md`、`docs-4v4/results-v2/PREREG_v2.md`、`docs-4v4/面向混合负载的AIOS请求调度优化（长版）.{md,tex,pdf}`；**没有任何 .py / .yaml 被修改或删除**。E3f/E3h 脚本从 `experiments_aging.py`（未修改）导入 `CALIBRATION_SEED_OFFSET`、`CONDITIONS`、`CONFIG_DIR`，并使用未修改的 `runner` / `metrics` / `predictors` / `scenario`。

## 一、逐单元相对偏差

`d(S2,S1)` 以 S1 为分母；`d(S2,E3)` 以 E3 归档为分母；`d(S1,E3)` 即 E3f 的 `rel_dev_vs_e3`。

| 量 | n | 均值 | 中位 | p05 | p95 | 最小 | 最大 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| d(S2,S1) 全集 | 96 | 0.0183 | 0.0064 | 0.0005 | 0.0537 | 0.0000 | 0.3795 |
| d(S2,E3) 全集 | 96 | 0.1089 | 0.0162 | 0.0007 | 0.4136 | 0.0001 | 0.6598 |
| d(S1,E3) 全集 | 96 | 0.1137 | 0.0163 | 0.0008 | 0.4283 | 0.0003 | 0.6569 |

## 二、分场景

| 场景 | n | d(S2,S1) 均值 | d(S2,S1) 中位 | d(S2,E3) 均值 | d(S2,E3) 中位 |
| --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | 60 | 0.0226 | 0.0046 | 0.1518 | 0.0235 |
| v2_continuous_long_heavy | 36 | 0.0111 | 0.0079 | 0.0374 | 0.0071 |

## 三、分种子（探索性上下文，用于读 H-H3）

| 场景 | 种子 | n | d(S2,S1) 中位 | d(S2,E3) 中位 | d(S2,S1) 均值 | d(S2,E3) 均值 |
| --- | --- | --- | --- | --- | --- | --- |
| v2_continuous_overload | 0 | 12 | 0.0048 | 0.4043 | 0.0314 | 0.3786 |
| v2_continuous_overload | 1 | 12 | 0.0048 | 0.0228 | 0.0062 | 0.1208 |
| v2_continuous_overload | 2 | 12 | 0.0026 | 0.0059 | 0.0045 | 0.0318 |
| v2_continuous_overload | 3 | 12 | 0.0079 | 0.0181 | 0.0638 | 0.1349 |
| v2_continuous_overload | 4 | 12 | 0.0045 | 0.0186 | 0.0073 | 0.0929 |
| v2_continuous_long_heavy | 0 | 12 | 0.0079 | 0.0090 | 0.0123 | 0.0352 |
| v2_continuous_long_heavy | 1 | 12 | 0.0104 | 0.0162 | 0.0111 | 0.0695 |
| v2_continuous_long_heavy | 2 | 12 | 0.0057 | 0.0058 | 0.0099 | 0.0075 |

## 四、判据

- **H-H1（验证性）**：96 单元 `d(S2,S1)` 中位 `0.0064` ≤ 0.05 → **成立**。
- **H-H2（验证性，overload）**：均值 `0.0226` vs `0.1518` → **成立**。
- **H-H2b（验证性，long_heavy）**：均值 `0.0111` vs `0.0374` → **成立**。
- **H-H3（验证性，条件于 G-1）**：overload 种子 0 的 `12` 个单元，`median d(S2,S1)` = `0.0048`（阈值 ≤ 0.1）、`median d(S2,E3)` = `0.4043`（阈值 ≥ 0.2） → **归档侧异常得到支持**。
- H-H1 / H-H2 / H-H2b / H-H3 共用同一份 S2 数据、不独立；未做多重比较校正，各假设分别报告。

## 五、H-H4（探索性）：long_heavy 的 ratio_4

条件均值：S1 `1132.634` ms、S2 `1132.280` ms、E3 归档 `1054.670` ms。**只记录，不判定。**

| 种子 | S1 ms | S2 ms | E3 ms | d(S2,S1) | d(S2,E3) |
| --- | --- | --- | --- | --- | --- |
| 0 | 1187.206 | 1195.078 | 1273.344 | 0.0066 | 0.0615 |
| 1 | 1215.528 | 1254.639 | 949.228 | 0.0322 | 0.3217 |
| 2 | 995.167 | 947.122 | 941.439 | 0.0483 | 0.0060 |

## 六、H-H5（探索性）：结构通道的会话间差异

| 量 | S1 n | S1 中位 | S1 p95 | S2 n | S2 中位 | S2 p95 | 中位差 | p95 差 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| arrival_dev_ms | 17280 | 0.8986 | 11.6460 | 17280 | 0.8179 | 11.5841 | -0.0807 | -0.0619 |
| service_error_ms | 17280 | 0.9630 | 11.3550 | 17280 | 1.0190 | 11.3860 | 0.0560 | 0.0310 |
| idle_ratio | 96 | 0.0026 | 0.0120 | 96 | 0.0027 | 0.0088 | 0.0001 | -0.0032 |

**只记录，不判定。**

## 七、复现命令

```bash
PYTHONUTF8=1 python -m benchmark.experiments_aging_arrival \
  --out docs-4v4/results-v2/aging-arrival-2 \
  --tmp .v3_tmp_aging_arrival_2 2>&1 | \
  tee docs-4v4/results-v2/aging_arrival_session2_run.log
PYTHONUTF8=1 python -m benchmark.experiments_aging_session_compare \
  --g1-result 通过 2>&1 | \
  tee docs-4v4/results-v2/aging_session_compare_run.log
```

`--g1-result` 传入前必须先执行 `git diff --name-status --diff-filter=MD 29fcbc8..HEAD` 并逐个判定改动是否处在运行路径上。

## 八、局限

- 两次会话都在同一台机器、同一份代码上运行，因此本轮只能度量**同机不同会话**的变异，不能度量跨机器或跨环境的变异。
- `aging-arrival-2/summary.md` 由未修改的 E3f 脚本生成，标题与假设编号沿用 E3f；本轮结论一律以本文件为准。
- S1 与 S2 都各是一次会话；`d(S2,S1)` 的抽样自由度只有 2 个会话，无法给出会话间变异的置信区间。

