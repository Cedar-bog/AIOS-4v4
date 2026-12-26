# benchmark

AIOS 调度对比实验的测量环境。用假 LLM 后端替换最底层的一次模型调用，调度器、队列、线程池、syscall 通知都走真实代码，用来观察不同调度策略下的排队、执行、通知和响应时间。

## 目录

```
benchmark/
  query.py          BenchLLMQuery，给请求挂实验字段
  scenario.py       场景生成，算好每个请求的到达时间和服务时间
  mock_backend.py   假 LLM 后端，按场景睡眠
  tracer.py         事件写入 JSONL
  workload.py       按场景发请求，支持多步任务
  runner.py         实验入口
  metrics.py        指标汇总
  compare.py        按请求配对比较两轮实验
  ab.py             交替运行两个 worktree
  selftest.py       环境自检
  predictors.py     耗时估计器（constant / global_mean / sliding / calibrated / noisy / oracle）
  experiments_v2.py / experiments_info.py / experiments_aging.py   合成实验矩阵
  aggregate_v2.py   多种子聚合与预设胜出标准判定
  info_ceiling.py   准入信息量上界（离线求积）
  trace_replay.py   公开 Azure trace 的纯离散事件重放
  experiments_trace_tier.py   E14：trace 上的档位信息（只改 max_new_tokens，含 flat 回归校验）
  experiments_trace_tier_ceiling.py   E15：信息上界与估计器实现损失的分解（含 E14 逐位复现校验与带计数的预测器）
  experiments_estimator_sweep.py   E18：估计器超参数（token_bucket × window）与离线校准先验扫描（19 配置 × 80 场景，含 E14/E15 逐位校验）
  experiments_trace_coarse.py   E16：trace 上的粗档位（输出三分位 caps）与 b1024 去碎片化臂（含 E14/E18 逐位复现与档位无关性校验）
  experiments_trace_coarse_posthoc.py   E16b：E16 的事后探索对照 coarse3_shuffle（破坏划分而非标签；含与 E16 归档的逐位一致校验）
  experiments_sigma_sweep.py   E17：服务时间噪声 σ 敏感性（σ 参数化场景与解析上界臂）
  real_backend.py / real_v2.py / real_v3.py / real_v7.py           真实 API 运行
  real_replay.py / real_replay_mask.py / real_estimator_check.py   真实 API 离线重放与消融
  real_v3_report.py / real_v7_report.py                            真实 API 报告与假设检验
  real_v3_service_check.py   服务时间可交换性 / 时间漂移 / 过载放大（L7 + L9）
  real_rho_sweep.py          利用率扫描 E10 / E10b（离线，复用真实服务时间向量）
  clock_audit.py    打点时钟分辨率与量化伪影审计
  hires.py / experiments_hires.py / experiments_isolation.py / paired_clock.py   双时钟高分辨率量测（E8 / E8b / E8c）
  plot.py / plot_v2.py / report_tables_v2.py / report_latex.py / report_docx.py   图表与报告
  configs/          场景配置
```

## 快速开始

先跑环境自检：

```bash
python -m benchmark.selftest
```

跑一个冒烟实验：

```bash
python -m benchmark.runner --config benchmark/configs/smoke.yaml --out results/smoke
```

跑长短混合负载，重复三次：

```bash
python -m benchmark.runner --config benchmark/configs/mixed.yaml --out results/mixed --repeats 3
```

覆盖批次间隔：

```bash
python -m benchmark.runner --config benchmark/configs/mixed.yaml --out results/mixed_b01 --batch-interval 0.1
```

## v2 核心实验（连续长尾、标准指标、多种子与公开 trace）

v2 不再以趋零的内部瞬态分量（`batch_wait_ms` / `notify_lag_ms`）作主结论，改用标准指标体系：
有效吞吐 `goodput_rps`、响应时间均值与 `p50/p90/p95/p99/max`、排队时间 `queue_wait_ms`、
成功率 `success_rate` / `rate_429`、完成时间 `total_completion_ms`、公平性 `jain_slowdown` /
`jain_response` 以及长请求 `long_p99_queue_wait_ms`、`long_max_queue_wait_ms`。内部诊断指标保留在明细里。

连续长尾合成负载配置位于 `benchmark/configs/v2_continuous_*.yaml`：

- 输入/输出分别按对数正态连续抽样，`cap_mode: resample` 避免输出在 `max_tokens` 截断点堆积；
- `max_tokens_tiers` 给调度器提供有限可预测线索（部分相关），档位比例只作敏感性因子；
- `arrival.utilization` 以 `rho = lambda * E[S] / C` 反推到达率；
- `v2_continuous_steady`（rho=0.85）、`v2_continuous_overload`（rho=1.5）、
  `short_heavy` / `long_heavy`（rho=1.2 的组成敏感性）与 `multi_step`（2~4 步任务）。

重跑机制消融（`original` / `notify` / `batched` / `bounded`）、策略对比
（`fifo` / `shortest` / `hrrn` / `aging_shortest` / `mlfq` / `oracle_shortest`）、
组成敏感性与多步任务，并汇总多种子均值与 95% 置信区间：

```bash
python -m benchmark.experiments_v2 --experiments mech,policies,sensitivity,multi
python -m benchmark.aggregate_v2
python -m benchmark.plot_v2
python -m benchmark.report_tables_v2
python -m benchmark.report_latex docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md docs-4v4/面向混合负载的AIOS请求调度优化（长版）.tex
python -m benchmark.report_docx docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md docs-4v4/最终报告.docx
```

`plot_v2` 与 `report_docx` 需要系统 Python 的 matplotlib / python-docx（`.venv` 中未安装）。
`report_latex` 生成可由 XeLaTeX 编译的 `ctexart` 源码，编译前需安装 TeX Live / TinyTeX（含 `ctex`、`xeCJK`、`fancyvrb`、`booktabs`、`tabularx` 等宏包）：

```bash
cd docs-4v4 && xelatex -interaction=nonstopmode 面向混合负载的AIOS请求调度优化（长版）.tex && xelatex -interaction=nonstopmode 面向混合负载的AIOS请求调度优化（长版）.tex
```

当前冻结的成果为 `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.pdf`（23 页，TinyTeX 2026.12、XeLaTeX 三遍编译，0 Overfull、0 Missing character）及其源码 `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.tex`。

单个条件也可以直接用 `runner` 指定调度器类型与种子：

```bash
python -m benchmark.runner --config benchmark/configs/v2_continuous_overload.yaml \
  --out results/v2_overload_hrrn --scheduler bounded --selection-policy hrrn --seed 0
```

公开 Azure LLM 推理 trace（出处、SHA-256 与许可见 `benchmark/data/PROVENANCE.md`）用离散事件重放：

```bash
python -m benchmark.trace_replay --trace benchmark/data/azure_code.csv \
  --out docs-4v4/results-v2/trace_code.csv --requests 500 --seeds 10 --capacity 4
python -m benchmark.trace_replay --trace benchmark/data/azure_conv.csv \
  --out docs-4v4/results-v2/trace_conv.csv --requests 500 --seeds 10 --capacity 4
```

`aggregate_v2` 会写出 `mock_aggregate.csv`、`mock_paired.csv`、`mock_winners.csv` 以及
`trace_aggregate.csv`、`trace_paired.csv`、`trace_winners.csv`；胜出判定阈值写在
`benchmark/aggregate_v2.py` 顶部常量中（均值响应改善≥5%、P95 不劣于 5%、
长请求 P99 排队不劣于 20%、Jain 不低于参照 0.05）。

真实 API 复跑配置为 `benchmark/configs/v2_real_continuous.yaml` 与 `v2_real_overload.yaml`，
脚本为 `python -m benchmark.real_v2`（Ant MaaS 端点的 DeepSeek Flash 1214；密钥从 `.env` 的
`DEEPSEEK_API_KEY` 读取；`real_backend.load_env_file` 会加载项目根目录 `.env` 但不打印内容；
无密钥时不发起网络调用并返回 2）。该端点**标称** 30 RPM，但实测约 15 次/分钟就会触发
`rpm_limit_exceeded`（0.25 req/s 仍偶发 429），因此配置采用均匀到达 0.15 req/s（9 RPM，
jitter 0.15）留出余量；长请求占比提高到 0.75（约 1800 字，实测 1110~1174 completion tokens、
服务时间 8~12 s），稳态 C=3（实测 ρ≈0.41、峰值并发 2）、过载 C=1（实测 ρ≈1.20），
每条件 40 个请求、条件间冷却 65 s。五个冻结条件的实测 429 率均为 0、成功率均为 1.0。

## 多轮对照

两个分支的代码放在不同 worktree，用 `benchmark.ab` 交替运行。必须串行，两个进程同时跑会互相抢 CPU。

```bash
git worktree add ../aios-baseline exp/baseline
git worktree add ../aios-optimized exp/notify

.venv/bin/python -m benchmark.ab \
  --baseline-dir ../aios-baseline \
  --opt-dir ../aios-optimized \
  --config benchmark/configs/mixed.yaml \
  --rounds 3 \
  --out results/ab-mixed
```

每一轮的运行顺序交替，第 1 轮先基线后优化，第 2 轮反过来，用来抵消机器状态随时间的漂移。所有轮次使用同一份场景，场景哈希不一致会直接报错。

`aios/config/config.yaml` 被 `.gitignore` 忽略，新建的 worktree 里没有这个文件，第一次运行前需要从主仓库复制一份：

```bash
cp AIOS-4v4/aios/config/config.yaml aios-baseline/aios/config/config.yaml
cp AIOS-4v4/aios/config/config.yaml aios-optimized/aios/config/config.yaml
```

噪声基准是把同一个目录传给两边，跑两次独立采集：

```bash
.venv/bin/python -m benchmark.ab \
  --baseline-dir ../aios-baseline \
  --opt-dir ../aios-baseline \
  --config benchmark/configs/mixed.yaml \
  --rounds 3 \
  --out results/ab-noise
```

## 配对比较

同一个场景在每个分支上生成的请求序列和服务时间相同，因此按 `(run, request_id)` 配对，比较每个请求的差值。

```bash
.venv/bin/python -m benchmark.compare --base results/ab-mixed/baseline --opt results/ab-mixed/optimized
```

输出按分组给出基线中位数、优化中位数、差值中位数和差值 P90。分组包括整体、长短请求、首步和后续步骤。差值要明显大于噪声基准才算有效。

## 输出

```
results/mixed/
  scenario.jsonl        场景，一次生成，所有重复共用
  experiment.json       配置和每次运行的概况
  run_00/
    events.jsonl        原始事件
    run_meta.json       本次运行的概况
  requests.csv          每个请求的指标
  summary.csv           按分组的统计表
  summary.json          完整统计结果
```

## 时间点

每个请求会记录七个时间点，单位是 `time.monotonic()`。

| 事件 | 含义 |
| --- | --- |
| arrive | 生成器准备发起请求 |
| enqueue | 请求进入 LLM 队列 |
| batch | 调度器把请求取出，准备成批执行 |
| exec_start | 后端工作线程真正开始执行 |
| backend_done | 假后端结束睡眠 |
| notify | 结果写回，调用方被唤醒 |
| return | 调用方拿到结果 |

由此得到的指标：

| 指标 | 计算方式 |
| --- | --- |
| enqueue_gap_ms | enqueue - arrive |
| queue_wait_ms | exec_start - enqueue，总排队等待 |
| batch_wait_ms | batch - enqueue，等待被调度器取走（v2 仅作诊断） |
| sched_wait_ms | exec_start - batch，从取走到真正执行（v2 仅作诊断） |
| service_ms | backend_done - exec_start，后端实际耗时 |
| notify_lag_ms | notify - backend_done，结果写回延迟（v2 仅作诊断） |
| response_ms | return - arrive，调用方看到的总时长 |
| slowdown | response_ms / service_ms |

原版里 `batch_wait_ms` 来自批次边界、`notify_lag_ms` 来自同组统一返回；持续补位和及时通知后这两个瞬态分量会趋近 0，因此 v2 改用上表的 `queue_wait_ms`、`response_ms` 等标准指标作主结论。

## 配置字段

```yaml
name: mixed            # 实验名
seed: 42               # 随机种子，决定到达序列和服务时间
num_tasks: 200         # 任务数
batch_interval: 0.1    # 调度器批次间隔，秒

steps:                 # 每个任务的步数
  min: 1
  max: 1
  gap_ms: 200          # 多步任务中上一步返回后等待多久再发下一步

arrival:
  pattern: poisson     # uniform、poisson、burst、all_at_once
  rate_per_sec: 40     # uniform 和 poisson 使用
  jitter: 0.5          # uniform 的间隔抖动比例

burst:                 # pattern 为 burst 时使用
  size: 50
  gap_ms: 300

prompt:                # 输入 token 范围
  tokens_min: 50
  tokens_max: 1500

output:                # 输出 token 分布，对数正态
  median_tokens: 80
  sigma: 1.0
  min_tokens: 1

max_tokens: 512        # 输出上限

model:                 # 服务时间模型
  base_ms: 20
  prefill_ms_per_token: 0.02
  decode_ms_per_token: 5.0
  jitter_sigma: 0.15

faults:
  error_rate: 0.0      # 返回错误的比例
  timeout_rate: 0.0    # 返回超时的比例
  slow_rate: 0.0       # 额外延时的比例
  slow_extra_ms: 3000
```

服务时间在场景生成阶段算好并写盘：

```
service_ms = base_ms
           + prefill_ms_per_token * prompt_tokens
           + decode_ms_per_token * output_tokens
           + 对数正态抖动
```

不同策略跑同一份场景时，每个请求的耗时完全一致。

## 有界并发

`exp/bounded` 分支用 `aios/scheduler/bounded_scheduler.py` 替换原版批次调度。并发上限由配置项 `max_concurrency` 控制，默认 4，也可以用 `--max-concurrency` 覆盖。

等待列表和在途集合由调度器维护。任何一个请求结束就补下一个，新请求有空位时直接开始执行。`batch_wait_ms` 在这个分支里表示从入队到被调度器准入的等待，`sched_wait_ms` 表示准入到工作线程真正开始执行。

上限要结合到达率和服务时间选择。上限除以平均服务时间得到的服务能力低于到达率时，系统进入饱和，响应时间主要由排队决定，和调度细节关系不大。对照实验必须注明 C 值。

## 耗时估计和选择策略

`exp/hrrn` 分支在准入环节加入选择规则，配置项 `selection_policy` 取 `fifo`、`shortest` 或 `hrrn`。

- `fifo`：按到达顺序，等价于只有并发上限。
- `shortest`：选择预计耗时最短的请求。
- `hrrn`：选择响应比最高的请求，响应比等于 1 加等待时长除以预计耗时。

耗时估计器 `aios/scheduler/duration.py` 按模型、输入长度分桶和输出上限分组，用已完成请求的滑动均值。输入长度用字符数除以 4 粗估。估计器只读取请求本身，不读取场景文件里的真实服务时间。冷启动值由 `cold_start_ms` 指定，窗口大小由 `predictor_window` 指定。

每个请求在准入时记录一次预测值，指标里的 `pred_error_ms` 是预测减真实服务时间，`pred_abs_error_ms` 是绝对偏差。

当前混合负载里输出长度与输入长度、输出上限基本无关，估计器只能学到分组均值，偏差较大。这本身是实验结果的一部分，用于说明估计质量对选择效果的影响。


## 多步任务的到达时间

单步负载的到达序列可以完全预生成，不同策略复用同一份序列。

多步负载做不到这一点。第 k+1 步的到达时间取决于第 k 步什么时候返回，而返回时间本身受调度策略影响。场景文件只保证每个任务的启动时间和每个请求的服务时间一致，步骤之间的间隔从配置读取。报告里比较多步负载时需要注意这个差别。

## 新增一种调度策略

1. 在 `aios/scheduler/` 下实现新的调度器，接口参考 `FIFOScheduler`。
2. 在 `benchmark/runner.py` 的 `build_scheduler` 里加一个分支，或者加一个 `--policy` 参数。
3. 其余部分不用改，事件、负载和指标都是通用的。

## 注意事项

- 实验运行时会把日志级别降到 WARNING，并把调度器日志设为 silent，避免同步 I/O 污染时间戳。
- 原版没有并发上限，`peak_concurrency` 会等于同时在跑的请求数。加并发上限之后，这个指标用来看上限是否生效。
- `results/` 目录不建议提交到仓库。
- 假后端用 `time.sleep` 模拟阻塞调用，适合比较调度行为，不代表真实模型的耗时分布。真实 API 验证见下一节和 `docs-4v4/真实API补充实验.md`。

## 打点时钟与可测性

所有时间戳取自 `time.monotonic()`（`aios/utils/probe.py`）。在 Windows 上它是 `GetTickCount64()`：按 15.625 ms 的系统节拍前进并只返回整数毫秒，所以每个实测时长都是节拍的整数倍（外加整数毫秒取整的残差）。两条直接后果：

- 低于一个节拍的开销一律记为 0。实测 `response − service` 在合成 E2 里 29.47% 的请求恰好为 0，入队开销在真实 API 的 200 个请求上全部为 0；因此"某段开销为 0"只能读作"低于 15.625 ms"。
- `slowdown ≥ 1` 由取整的单调性保证，不是测量证据，自检里对应的断言永远不会失败。

时钟分辨率、误差模型、对各判定指标的影响（蒙特卡洛）与逐条判定的阈值余量都可以复算：

```bash
python -m benchmark.clock_audit \
  --requests docs-4v4/results-v2/info/requests.csv \
  --events docs-4v4/results-v2/real-v3/seed0/fifo/events.jsonl \
  --runs docs-4v4/results-v2/raw/mock_runs.csv \
  --winners docs-4v4/results-v2/mock_winners.csv \
  --aggregate docs-4v4/results-v2/mock_aggregate.csv \
  --draws 200 --out docs-4v4/results-v2/clock_audit.md --csv docs-4v4/results-v2/clock_audit.csv
```

结论与处置见 `docs-4v4/results-v2/AUDIT_v2.md` §J。`trace_replay.py` 是纯离散事件仿真，不使用该时钟，不受影响。

### 双时钟高分辨率量测（E8）

`benchmark/hires.py` 的 `HighResSink` 包住 `JsonlSink`，在每条事件写入前补一个
`ts_hr = time.perf_counter()`（QueryPerformanceCounter，1e-07 s）。**不改动 `aios/utils/probe.py`**，
开关是环境变量 `BENCH_HIRES=1`，默认关闭，所以已归档结果与在跑的真实 API 运行逐位不变。

两个时钟**纪元不同**：`ts_hr − ts` 的最小值实测 20.1219 ms 是纪元差，不是仪器延迟；段的差值
两端带同一个偏移，因此无偏，只有 `ts_hr − ts` 的**宽度**才反映节拍相位与仪器抖动。

```bash
python -m benchmark.experiments_hires        # E8 ：5 变体 × 5 种子，每次独立子进程
python -m benchmark.experiments_isolation    # E8b：进程隔离 + 同种子 3 次重复（60 次运行）
python -m benchmark.experiments_isolation --aggregate-only  # 只重算汇总（含 E8b_post_hoc）
python -m benchmark.paired_clock --repeats 10  # E8c：成对读钟分布补测（需安静窗口，不与其他实验并行）
BENCH_HIRES=1 python -m benchmark.hires --variant bounded_fifo --seed 0 --out docs-4v4/results-v2/hires-smoke
```

E8 的实测值（合成稳态、900 请求/变体）：入队 0.085–0.106 ms、通知 0.127–0.147 ms、
线程唤醒 0.11–0.24 ms、有界持续补位分发 0.88–0.94 ms、固定分批分发 1.96 ms（P95 16.3 ms），
`original` 的组屏障等待 719.3 ms；被 ms 口径掩盖的"入队+通知+唤醒"合计中位 0.34–0.39 ms。
这些量比策略效应小两个数量级，只能用于"开销量级"与"测量口径"两类陈述。

E8b（60 次运行、0 次失败、关闭 `BENCH_HIRES`）测的是**可复现性**：把每格的 4 次运行
（E8b 3 次 + E1 1 次）合并后，极差占均值的比例在有上限的 `batched` / `bounded_fifo` 上最大
6.4% / 2.5%，在无上限的 `original` / `notify` 上达 48.0% / 44.1%。仪器偏差（H8.12 ≤4.09%）、
进程状态累积与后端变慢（`service_ms_mean` 偏差 ≤0.9%）三种解释均被排除，因此凡以无上限
变体为分母的百分比都带 ±5–18 pp 的不确定性。E8b 的数据**不得**用于改写 E1/E2/E3 的策略比较
（预注册规则，未因结果调整）。

E8c（10 次 × 2.0 s、51,039,566 次成对读钟）给出格点模型的实测形状：`(b − a) − min` 的
P50 8.60–8.95、P95 15.59–15.80、P99 16.42–16.62、极差 17.40–17.94 ms，比纯单节拍均匀分布
一致偏高 0.8–1.0 ms，所以"一个节拍"应读作"一个节拍 + 约 0.9 ms 系统分量 + 尾部到约 2.3 ms"。
假设、判据与失败项见 `PREREG_v2.md` §E8/§E8b/§E8c 与 `AUDIT_v2.md` §K。

## 真实后端

`--backend real` 把最底层的一次模型调用换成真实 API，其余路径不变。密钥只从环境变量读，不要写进配置文件。

```bash
export PYTHONUTF8=1 ZHIPUAI_API_KEY=<key>   # 变量名由配置的 llm.api_key_env 指定
python -m benchmark.runner --config benchmark/configs/real_mixed.yaml --out results/real_mixed
```

配置文件的 `llm:` 块（或命令行 `--llm-model / --llm-backend / --api-base / --api-key-env / --llm-timeout / --temperature / --thinking`）指定模型和端点。命令行优先于配置，配置优先于默认值。不传 `--backend` 且配置里没有 `llm:` 时仍是假后端，行为与以前一致。

与假后端的差别：

- `backend_done` 事件附带 `prompt_tokens`、`completion_tokens`、`finish_reason`；出错时附带 `error`。`requests.csv` 末尾有对应的列。
- 关闭重试（`max_retries=0`）。litellm 底层客户端默认重试 2 次，会把 429 藏起来；实验要观察限流本身。
- 场景的 `service_ms` 不再有意义，只供假后端使用。`pred_error_measured_ms` 是对实测服务时间的预测误差，原来的 `pred_error_ms` 仍是对计划值的。
- 长短请求用 `classes` 配置块声明（`prompt_class`），`compare.py` 据此分组；配对差值的置信区间见 `comparison.json` 的 `delta_median_ci95`。
- 并发上限要先探测供应商的限制再定，给周边调用留一个余量。
- Windows 上 `time.monotonic()` 是 15.625 ms 节拍时钟，毫秒级指标有量化噪声，低于一个节拍的开销记为 0（见上一节）。

### 真实 API 的离线配对重放与可交换性检查

真实 API 每次调用独立决定服务时长，两个条件的**现场比值**用的是两份不同的服务时间实现，不配对时不可解释（v3 实测：同一场景 4 份实现的重放响应均值极差 42.1%）。因此结论必须用"同一份实测服务时间上比较两种策略"的离线配对重放：

```bash
# 1) 现场运行（会真实调用 API）
python -m benchmark.real_v3

# 2) 配对重放（确定性：同一命令重跑后 5 个 CSV 逐字节一致）
python -m benchmark.real_replay --root docs-4v4/results-v2/real-v3 \
  --runs seed0/fifo seed0/hrrn_sliding seed0/hrrn_calibrated seed0/shortest_calibrated \
         seed1/fifo seed1/hrrn_sliding seed1/hrrn_calibrated seed1/shortest_calibrated \
  --calibration-mode frozen --calibration-root docs-4v4/results-v2/real \
  --out docs-4v4/results-v2/real-replay-v3

# 3) 现场报告（含"现场 vs 配对"并列表）
python -m benchmark.real_v3_report

# 4) 服务时间可交换性 / 时间漂移 / 过载放大（L7 + L9；判定标准见 AUDIT_v2.md §L7）
python -m benchmark.real_v3_service_check

# 5) 利用率扫描 E10 / E10b（纯离线、确定性、不发起网络调用）
python -m benchmark.real_rho_sweep
```

第 4 步输出 `docs-4v4/results-v2/real-v3/service_check.md` / `service_check.json`：按 `prompt_class` 对各运行的 `service_ms` 做单因素方差分析（H-L1，"p < 0.01 且组均值 max/min > 1.15"记为与条件相关）、整体中位数对执行序号的 Spearman 相关（H-L2，"ρ ≤ −0.6 且 p < 0.05"记为系统性漂移），并用每份实现自己的到达时刻与 `service_ms` 独立按 FIFO（C=1）重算响应均值，与 `replay_runs.csv` 交叉核对（实测最大相对差 0.017%），同时给出过载放大量级（`S_total` 极差 → 响应均值极差、OLS 斜率、相对放大倍数）。

第 5 步（E10 / E10b）复用 `real-v3` 的 8 份**真实**服务时间向量，只把到达时间轴按 `k = S̄_total / (ρ* × span)` 缩放（同一块内 4 份实现共用同一个 k，到达时刻逐位相同，配对性质保持），在 ρ* ∈ {0.50 … 1.20} 上测放大倍数、策略配对均值比与严格胜出数。输出 `docs-4v4/results-v2/real-v3-rho/`：`rho_sweep_runs.csv`（逐策略指标）、`rho_sweep_amplification.csv`（放大倍数与朴素公式预测）、`rho_sweep_mechanism.csv`（按忙期截断的一阶敏感度 `c_i = (下一个排空点 − i) / n` 诊断）、`rho_sweep.json`、`rho_sweep.md`。假设与判定标准见 `PREREG_v2.md` 的 E10 / E10b 节，审计记录见 `AUDIT_v2.md` §M。**注意口径**：它测量的是"固定服务时间分布下利用率的作用"，不是真实 API 在 ρ < 1 稳态下的端到端表现（限流使后者无法直接获得）。

`--calibration-mode frozen` 用 `--calibration-root` 指定的那批观测拟合一次系数后固定，用于跨总体检验；`--calibration-mode loocv` 每次留出一个条件重拟合，用于同总体跨实现比较。两者在 v3/v7 上逐位相同（因为运行名与条件目录不同），但口径不同，引用时必须写明。

