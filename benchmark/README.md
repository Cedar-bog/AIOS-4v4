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
| batch_wait_ms | batch - enqueue，等待被调度器取走 |
| sched_wait_ms | exec_start - batch，从取走到真正执行 |
| service_ms | backend_done - exec_start，后端实际耗时 |
| notify_lag_ms | notify - backend_done，结果写回延迟 |
| response_ms | return - arrive，调用方看到的总时长 |
| slowdown | response_ms / service_ms |

`batch_wait_ms` 和 `notify_lag_ms` 是这次要优化的两个主要对象。原版里前者来自批次边界，后者来自同组统一返回。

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

## 真实后端

`--backend real` 把最底层的一次模型调用换成真实 API，其余路径不变。密钥只从环境变量读，不要写进配置文件。

```bash
export PYTHONUTF8=1 ZHIPUAI_API_KEY=<key>
python -m benchmark.runner --config benchmark/configs/real_mixed.yaml --out results/real_mixed
```

配置文件的 `llm:` 块（或命令行 `--llm-model / --llm-backend / --api-base / --api-key-env / --llm-timeout / --temperature / --thinking`）指定模型和端点。命令行优先于配置，配置优先于默认值。不传 `--backend` 且配置里没有 `llm:` 时仍是假后端，行为与以前一致。

与假后端的差别：

- `backend_done` 事件附带 `prompt_tokens`、`completion_tokens`、`finish_reason`；出错时附带 `error`。`requests.csv` 末尾有对应的列。
- 关闭重试（`max_retries=0`）。litellm 底层客户端默认重试 2 次，会把 429 藏起来；实验要观察限流本身。
- 场景的 `service_ms` 不再有意义，只供假后端使用。`pred_error_measured_ms` 是对实测服务时间的预测误差，原来的 `pred_error_ms` 仍是对计划值的。
- 长短请求用 `classes` 配置块声明（`prompt_class`），`compare.py` 据此分组；配对差值的置信区间见 `comparison.json` 的 `delta_median_ci95`。
- 并发上限要先探测供应商的限制再定，给周边调用留一个余量。
- Windows 上 `time.monotonic()` 分辨率 15.6 ms，毫秒级指标有量化噪声。
