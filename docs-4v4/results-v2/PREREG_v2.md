# v2 深化实验预注册（基线 `af028a1` 之后）

每组实验在运行前写明假设、判定标准与排除规则；运行后只允许按本文口径分析，
不允许为了得到满意数字重跑、挑种子或删除异常点。所有实验都在相同场景、相同种子、
相同统计口径下重跑全部必要对照。

预设胜出标准沿用 v2（`benchmark/aggregate_v2.py`）：
均值 ≤ 0.95×、P95 ≤ 1.05×、长请求 P99 ≤ 1.20×、Jain ≥ 参考 − 0.05 记为
`strict_win_over_fifo`；仅均值达标记为 `mean_oriented_conditional_win`。

## E1 预测误差的信息上限（离线分析，探索性）

问题：合成 v2 负载中，预测误差有多少来自估计器本身，有多少来自准入时不可观测的
输出长度随机性。

方法：对每个合成配置生成场景，计算三种估计器的 MAE：
常数（全体均值）、滑动均值（按到达顺序 predict→observe）、特征上限
（`E[service | prompt_tokens, max_tokens]`，用生成器参数与各档位输出均值解析计算）。

假设：
- H1.1 滑动均值的 MAE 与常数估计器相差不超过 10%。
- H1.2 特征上限的 MAE 比滑动均值低不超过 20%，且不低于 0.4×平均服务时间。

## E2 策略 × 信息质量矩阵（合成负载，验证性）

问题：选择策略的收益是否受准入时信息上限约束。

设计：场景 `v2_continuous_steady` 与 `v2_continuous_overload`，10 个种子；
策略 `fifo`（只跑一次，作为参考）、`shortest`、`hrrn`；估计器
`constant`、`sliding`、`calibrated`（在另一份 held-out 种子上离线标定的
"档位截距 + prompt 斜率"线性模型，在线按先验强度收缩更新）、
`noisy_output`（σ ∈ {0.3, 0.6, 1.0}，用带噪声的输出长度计算服务时间，
σ 越大信息越少）、`oracle`。同一场景与种子下所有组合共用同一份 scenario。

假设：
- H2.1 `calibrated` 的 MAE 低于 `sliding`，但仍高于 0.4×平均服务时间。
- H2.2 相对 FIFO 的平均响应改善随信息质量单调上升：
  `constant ≤ sliding ≈ calibrated ≤ noisy_output(σ=1.0) ≤ noisy_output(σ=0.3) ≤ oracle`。
- H2.3 信息质量达到特征上限时，`shortest`/`hrrn` 的平均响应改善仍显著小于 `oracle`。
- H2.4 任何估计器（含 `noisy_output(σ=0.3)`）下都没有策略满足 `strict_win_over_fifo`。

判定：H2.2 用各信息水平下相对 FIFO 的配对差均值与 95% CI 判定单调性；
H2.3/H2.4 用胜出标准计数判定。若 H2.4 被推翻，必须给出满足标准的具体组合与代价。

排除规则：仅当某次运行出现实现错误（事件缺失、通知次数异常）时重跑该次运行，
并在结果中记录重跑原因；不允许因结果不利而重跑。

## E3 老化阈值与越位限制扫描（合成 + 公开 trace，验证性）

待 E2 结束后补充设计与假设。

## E4 真实 API 估计器可用性（先离线判定，再决定是否发真实请求）

问题：真实 API 上估计器失败是估计器结构问题（全局均值回退）还是信息本身不可得。

第一步（离线，不发起网络调用）：用冻结基线 5 个条件共 200 条真实观测做
留一条件交叉验证，比较 `sliding` 与 `calibrated`（在其余 4 个条件上标定）的
MAE、偏差与 Spearman。

假设与判定：
- H4.1 若 `calibrated` 的 MAE 比 `sliding` 低 30% 以上，则估计器结构是主要问题，
  值得发起真实 API 策略实验。
- H4.2 若 H4.1 不成立，则不发起真实 API 策略实验，结论改为"真实 API 上准入时信息
  不足以支撑耗时感知策略"，并如实报告。

第二步（仅在 H4.1 成立时执行，真实网络调用）：类别更均衡的过载场景，
`fifo` / `hrrn+sliding` / `hrrn+calibrated`，每个条件至少 2 个种子，
条件间 65 s 冷却；判定标准同 v2，并额外报告短/中/长三类各自的响应与排队。

假设：
- H4.3 `hrrn+calibrated` 相对 `fifo` 降低短/中类别响应，且长请求 P99 排队不超过
  FIFO 的 1.20×；若同时满足均值 ≤ 0.95×，记为条件性胜出。

### E4 第一步结果（离线，已完成）

`benchmark/real_estimator_check.py` 留一条件交叉验证，写入
`docs-4v4/results-v2/real/estimator_check.json`：

| 留出条件 | sliding MAE | calibrated(online) MAE | 比值 | Spearman |
| --- | --- | --- | --- | --- |
| steady_mechanism/batched | — | 1186.6 | — | — |
| steady_mechanism/bounded_fifo | 2080.4 | 708.2 | 0.340 | 0.526 → 0.666 |
| overload_policies/bounded_fifo | 2484.5 | 1250.1 | 0.503 | 0.330 → 0.515 |
| overload_policies/bounded_hrrn | 2448.6 | 1163.7 | 0.475 | 0.188 → 0.428 |
| overload_policies/bounded_aging_shortest | 2216.6 | 916.8 | 0.414 | 0.509 → 0.698 |

四个有滑动均值预测的条件平均比值 0.4331，**H4.1 成立**（阈值 0.70），
按预注册执行第二步。

### E4 第二步设计（运行前固定，真实网络调用）

- 场景 `benchmark/configs/v3_real_policy.yaml`：与 `v2_real_overload` 同一端点、
  同一到达率 0.15 req/s、C=1、timeout 25 s、仅超时重试 2 次；只改两处：
  类别比例 short/medium/long = 0.15/0.15/0.70（v2 的 0.10/0.15/0.75 在 40 条里
  只留 3 条短、5 条中），请求数 40 → 80。按冻结基线实测服务时间
  （short ≈ 0.79 s、medium ≈ 1.09 s、long ≈ 9.85 s）估算 E[S] ≈ 7.2 s，rho ≈ 1.08，
  队列在 80 条内持续增长。
- 条件：`fifo`（`global_mean` 零信息基线）、`hrrn+sliding`（v2 口径对照）、
  `hrrn+calibrated`（处理组）；另加 **`shortest+calibrated` 作为探索性条件**，
  用于观察纯最短优先在真实 API 上的长尾代价，不参与 H4.3 判定。
- 标定：只用冻结基线五个条件的 200 条真实观测离线拟合（斜率 −1.618 ms/token，
  档位截距 32→1396 ms、128→1893 ms、2048→10506 ms），不含本次运行的任何观测。
- 种子 0、1；条件之间冷却 65 s；共 8 次运行，约 80 分钟。
- 判定：沿用 v2 胜出标准，另报短/中/长三类各自的响应均值、P95 与排队。
- 排除规则：仅当出现实现错误（事件缺失、通知次数异常、429/超时导致未送达）
  时重跑该条件并记录原因；429、408、超时重试一律如实报告，不做任何删除。
- 运行顺序上不与 E2 合成实验并行，避免两个计时敏感实验互相干扰；
  E2 中断后可按 `key` 断点续跑。

