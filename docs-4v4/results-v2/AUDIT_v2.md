# v2 实验与文档审计记录

审计对象：冻结基线 `af028a1`（tag `core-v2-baseline-20261222`）所包含的代码、配置、结果与文档。
审计方式：只读复核代码路径 + 对已归档结果重新计算关键指标；审计期间未修改任何基线产物。
本文件是基线之后新增的审计记录，所有"处置"列的修改都在基线之后的新提交中完成。

## A. 口径与实现问题

| 编号 | 问题 | 证据 | 影响 | 处置 |
| --- | --- | --- | --- | --- |
| A1 | 预测误差的汇总口径只覆盖"计划服务时间" | `benchmark/metrics.py` 的 `METRIC_NAMES` 不含 `pred_error_measured_ms` / `pred_abs_error_measured_ms`，`summary.json` 中两者恒为 `None`；逐请求值只在 `requests.csv` 里 | 真实 API 场景下汇总里的预测误差没有现实含义 | 把两个实测口径加入 `METRIC_NAMES`，并在报告中统一改用实测口径 |
| A2 | `real_v2.py` 的 `compact.json` 记录的是计划口径误差 | `compact["pred_abs_error_ms"]` 取自 `summary["combined"]["groups"]["all"]["metrics"]["pred_abs_error_ms"]`，即 `predicted − planned_service_ms` | 真实 API 的 `planned_service_ms` 来自合成模型，得到的 8.2~8.5 s "误差"不可解释 | 改为记录实测口径，并在文档中标注旧值仅作审计留档 |
| A3 | `experiments_v2.py` 中名为 `pred_measured_*` 的列实际仍与计划值比较 | `_extract()` 用 `record["planned_service_ms"]` 计算 `measured_signed/measured_abs`；`docs-4v4/results-v2/raw/mock_runs.csv` 中 195 条同时有值的两列完全相同（差值 < 1e-6） | 报告"对计划与对实测的 MAE 几乎相同"这一结论没有证据支撑 | 修正为使用 `service_ms`；旧 `mock_runs.csv` 不改写，标注为计划口径并在重跑后替换 |
| A4 | 真实运行的 `run_meta.json` 把模型名写成 `mock-model` | `run_once` 直接写入 `model_name` 形参（默认 `"mock-model"`），而 `llm.describe()` 正确记录 `deepseek-v4.1-flash-1214` | 元数据自相矛盾，容易被误读为假后端 | 真实后端时写实际模型名，假后端保留 `mock-model` |
| A5 | `scenario_stats.json` 的两个真实配置已过期 | 其中 `v2_real_continuous` / `v2_real_overload` 记为 60 请求、`max_concurrency=4`、档位 32/128/512；实际配置为 40 请求、C=3/C=1、类别 short/medium/long | 报告"逐配置统计冻结在该文件"与实际不符 | 按最终配置重新生成真实部分 |
| A6 | 预测器训练标签与评估口径不同 | 训练标签是 `release − admit`（`bounded_scheduler._run_worker` 的 `elapsed_ms`），评估口径是 `service_ms = backend_done − exec_start` | 理论上会引入系统性偏差 | 已量化：真实 API 五个条件中标签比 `service_ms` 平均高 2.3~3.5 ms、最大 31 ms，相对 8 s 量级服务时间可忽略；记录为已知差异，不改实现 |

补充：`scenario_stats.json` 重新生成后，两个真实配置的服务时间统计（如均值 365.9 ms）仍然来自合成服务模型，只描述场景文件里的计划值，不代表真实 API 观测；真实观测见 `docs-4v4/results-v2/real/`。该文件的分位数用线性插值，`benchmark/metrics.py` 用最近秩，两者不可混用。

## B. 证据强度问题

| 编号 | 问题 | 证据 | 影响 |
| --- | --- | --- | --- |
| B1 | 真实 API 策略对比是单次 40 请求、类别样本极少 | 三个过载条件各类别样本均为 short 3 / medium 5 / long 32；无重复、无种子 | 短/中类别的响应差异由 3~5 个样本决定，不足以支撑策略结论 |
| B2 | 真实 API 上估计器质量远差于报告结论 | 对实测服务时间重算：MAE 2080~2485 ms、偏差 +425~+884 ms、绝对误差 P95 约 7.8~8.0 s、Spearman 0.186~0.522、MAE/服务均值 0.256~0.310；medium 类偏差 +5400~+6152 ms、short 类 +2326~+2588 ms | 报告"真实 API 估计误差约 10%、HRRN 因此获益"来自 2026-12-06 的 GLM 实验，不能外推到 DeepSeek 条件；当前策略对比不能解释为"估计驱动" |
| B3 | 估计器在真实条件下存在结构性冷启动缺陷 | `DurationPredictor` 在分组无样本时回退到全局均值；长请求占 0.75 使全局均值约 8 s，导致早期 short/medium 被预测为 7.5~9.9 s（实测 0.65~1.3 s），每个条件只有 1~2 个请求用到 500 ms 冷启动值 | 早期短请求被系统性高估，策略的排序行为在前若干请求上与设计意图相反 |
| B4 | 公开 trace 是半合成重放 | `benchmark/trace_replay.py` 使用真实 `(ContextTokens, GeneratedTokens)`，但服务时间按 `(20 + 0.02*context + 5*output)/1000 * lognormal(0,0.15)` 合成，到达按目标利用率泊松生成；`PROVENANCE.md` 已说明 trace 不含服务秒数与时间戳 | 只能表述为"真实请求长度联合分布下的调度行为"，不能表述为真实生产调度复现 |
| B5 | 合成实验的逐请求数据未归档 | `experiments_v2.py` 的临时目录 `.v2_tmp_runs` 已删除，仅剩 `raw/mock_runs.csv` 汇总 | 计划口径与实测口径的差异无法从归档数据复核；A3 的修正必须通过重跑验证 |
| B6 | oracle 差距中的"可达部分"未量化 | 合成与 trace 的服务时间主要由输出长度决定，而输出长度在准入时不可观测（`max_tokens` 只给上界，trace 中恒为 1024） | "预测质量决定收益上限"只被叙述，没有区分可学习的部分与不可约的部分 |
| B7 | 老化阈值与队列尺度不匹配且缺少敏感性 | 报告称固定 5 s 阈值在合成负载下几乎不触发、在 trace 高负载下恒触发 | 该策略在两端都退化为别的策略，结论对阈值极度敏感却未做扫描 |

## C. 真实 API 估计器实测质量（重算自 `requests.csv`）

| 条件 | n | MAE (ms) | 偏差 (ms) | 绝对误差 P95 (ms) | Spearman | MAE/服务均值 |
| --- | --- | --- | --- | --- | --- | --- |
| steady / bounded_fifo | 40 | 2080.4 | +424.6 | 7864.0 | 0.522 | 0.256 |
| overload / bounded_fifo | 40 | 2484.5 | +673.0 | 7761.2 | 0.332 | 0.310 |
| overload / bounded_hrrn | 40 | 2448.6 | +670.4 | 7875.0 | 0.186 | 0.305 |
| overload / bounded_aging_shortest | 40 | 2216.6 | +883.9 | 7954.5 | 0.509 | 0.277 |

`steady / batched` 不产生 `predict` 事件，无预测误差。

## D. 审计中确认仍然成立的结论

- 冻结基线的真实 API 运行是干净的：五个条件均 40/40 HTTP 200、`rate_429=0`、无超时重试、每个请求一次 `backend_start`/`backend_done`、通知次数为 1。
- 真实 API 稳态机制对比方向与合成/trace 一致：`batched` 响应均值 12746.2 ms、排队均值 4567.2 ms；`bounded_fifo` 响应均值 8144.5 ms、排队均值 1.5 ms。
  两者峰值并发同为 2，`batched` 共 31 批、平均批大小 1.29、最大 2，说明差异来自批次屏障而非并发上限；这一点需要在后续实验中用更高负载复核。
- 有界持续补位相对固定分批的结论在三类负载上方向一致，未发现反例。

## E. 需要在后续实验中回答的问题

1. 在不泄露答案的前提下，可达到的预测误差下限是多少（只使用 prompt 长度与 `max_tokens` 档位）？
2. 用更好的估计器后，`shortest`/`hrrn` 能兑现多少 oracle 收益，是否出现满足预设标准的干净胜出？
3. 老化阈值取什么范围时，策略既不退化为 `shortest` 也不退化为 FIFO？
4. 真实 API 上策略对比在重复运行、类别样本更均衡时是否稳定？
