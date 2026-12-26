# E7 独立核验（不信任运行器自报的 verification 块）

由 `python -m benchmark.real_v7_verify` 生成。从 `events.jsonl` 的原始时间戳独立重建每个
请求的队列等待、服务时间、通知延迟与响应时间，与 `requests.csv`、`summary.json`、
`compact.json` 三处逐一比对；并核验场景文件相对 v3 只改了 `max_tokens`。不重跑任何请求。

- 运行数 6，检查项 108，未通过 0。
- 总体：**全部通过**。

| 运行 | 检查项 | 结果 | 关键细节 |
| --- | --- | --- | --- |
| seed0/fifo | files_present | 通过 |  |
| seed0/fifo | request_count | 通过 | csv_rows=80; event_request_ids=80; expected=80 |
| seed0/fifo | event_chain_uniform | 通过 |  |
| seed0/fifo | event_ts_monotonic | 通过 |  |
| seed0/fifo | notify_exactly_once | 通过 |  |
| seed0/fifo | tail_after_notify | 通过 |  |
| seed0/fifo | status_all_200 | 通过 | csv=['200']; events=['200'] |
| seed0/fifo | no_request_errors | 通过 |  |
| seed0/fifo | no_timeout_retries | 通过 | backend_done_attempts=[1]; note=attempts>1 表示发生过超时重试 |
| seed0/fifo | durations_match_events | 通过 | max_abs_delta_ms={'enqueue_gap_ms': 0.0, 'queue_wait_ms': 0.0, 'sched_wait_ms': 0.0, 'service_ms': 0.0, 'notify_lag_ms': 0.0, 'response_ms': 0.0}; n_requests_re |
| seed0/fifo | response_equals_segment_sum | 通过 | tolerance_ms=0.01; segments=enqueue_gap + queue_wait + service + notify_lag + return_lag |
| seed0/fifo | concurrency_le_1 | 通过 | swept_peak=1; reported_peak=1; max_in_flight=1 |
| seed0/fifo | reported_peak_matches | 通过 | reported_peak=1; swept_peak=1 |
| seed0/fifo | summary_stats_match | 通过 | tolerance_ms=0.002 |
| seed0/fifo | verification_block_matches | 通过 | reported_clean=True |
| seed0/fifo | flat_tier_and_predictor | 通过 | tier_override=1600; predictor_mode=global_mean; policy=fifo |
| seed0/fifo | all_max_tokens_flat | 通过 | csv_max_tokens=[1600] |
| seed0/fifo | scenario_diff_only_max_tokens | 通过 | n_rows=80; differing_fields={'max_tokens': 21}; v3_max_tokens=[32, 128, 1600]; v7_max_tokens=[1600] |
| seed0/hrrn_sliding | files_present | 通过 |  |
| seed0/hrrn_sliding | request_count | 通过 | csv_rows=80; event_request_ids=80; expected=80 |
| seed0/hrrn_sliding | event_chain_uniform | 通过 |  |
| seed0/hrrn_sliding | event_ts_monotonic | 通过 |  |
| seed0/hrrn_sliding | notify_exactly_once | 通过 |  |
| seed0/hrrn_sliding | tail_after_notify | 通过 | n_release_before_return=1; release_before_return=['t00008-s0'] |
| seed0/hrrn_sliding | status_all_200 | 通过 | csv=['200']; events=['200'] |
| seed0/hrrn_sliding | no_request_errors | 通过 |  |
| seed0/hrrn_sliding | no_timeout_retries | 通过 | backend_done_attempts=[1]; note=attempts>1 表示发生过超时重试 |
| seed0/hrrn_sliding | durations_match_events | 通过 | max_abs_delta_ms={'enqueue_gap_ms': 0.0, 'queue_wait_ms': 0.0, 'sched_wait_ms': 0.0, 'service_ms': 0.0, 'notify_lag_ms': 0.0, 'response_ms': 0.0}; n_requests_re |
| seed0/hrrn_sliding | response_equals_segment_sum | 通过 | tolerance_ms=0.01; segments=enqueue_gap + queue_wait + service + notify_lag + return_lag |
| seed0/hrrn_sliding | concurrency_le_1 | 通过 | swept_peak=1; reported_peak=1; max_in_flight=1 |
| seed0/hrrn_sliding | reported_peak_matches | 通过 | reported_peak=1; swept_peak=1 |
| seed0/hrrn_sliding | summary_stats_match | 通过 | tolerance_ms=0.002 |
| seed0/hrrn_sliding | verification_block_matches | 通过 | reported_clean=True |
| seed0/hrrn_sliding | flat_tier_and_predictor | 通过 | tier_override=1600; predictor_mode=sliding; policy=hrrn |
| seed0/hrrn_sliding | all_max_tokens_flat | 通过 | csv_max_tokens=[1600] |
| seed0/hrrn_sliding | scenario_diff_only_max_tokens | 通过 | n_rows=80; differing_fields={'max_tokens': 21}; v3_max_tokens=[32, 128, 1600]; v7_max_tokens=[1600] |
| seed0/hrrn_calibrated | files_present | 通过 |  |
| seed0/hrrn_calibrated | request_count | 通过 | csv_rows=80; event_request_ids=80; expected=80 |
| seed0/hrrn_calibrated | event_chain_uniform | 通过 |  |
| seed0/hrrn_calibrated | event_ts_monotonic | 通过 |  |
| seed0/hrrn_calibrated | notify_exactly_once | 通过 |  |
| seed0/hrrn_calibrated | tail_after_notify | 通过 |  |
| seed0/hrrn_calibrated | status_all_200 | 通过 | csv=['200']; events=['200'] |
| seed0/hrrn_calibrated | no_request_errors | 通过 |  |
| seed0/hrrn_calibrated | no_timeout_retries | 通过 | backend_done_attempts=[1]; note=attempts>1 表示发生过超时重试 |
| seed0/hrrn_calibrated | durations_match_events | 通过 | max_abs_delta_ms={'enqueue_gap_ms': 0.0, 'queue_wait_ms': 0.0, 'sched_wait_ms': 0.0, 'service_ms': 0.0, 'notify_lag_ms': 0.0, 'response_ms': 0.0}; n_requests_re |
| seed0/hrrn_calibrated | response_equals_segment_sum | 通过 | tolerance_ms=0.01; segments=enqueue_gap + queue_wait + service + notify_lag + return_lag |
| seed0/hrrn_calibrated | concurrency_le_1 | 通过 | swept_peak=1; reported_peak=1; max_in_flight=1 |
| seed0/hrrn_calibrated | reported_peak_matches | 通过 | reported_peak=1; swept_peak=1 |
| seed0/hrrn_calibrated | summary_stats_match | 通过 | tolerance_ms=0.002 |
| seed0/hrrn_calibrated | verification_block_matches | 通过 | reported_clean=True |
| seed0/hrrn_calibrated | flat_tier_and_predictor | 通过 | tier_override=1600; predictor_mode=calibrated; policy=hrrn |
| seed0/hrrn_calibrated | all_max_tokens_flat | 通过 | csv_max_tokens=[1600] |
| seed0/hrrn_calibrated | scenario_diff_only_max_tokens | 通过 | n_rows=80; differing_fields={'max_tokens': 21}; v3_max_tokens=[32, 128, 1600]; v7_max_tokens=[1600] |
| seed1/fifo | files_present | 通过 |  |
| seed1/fifo | request_count | 通过 | csv_rows=80; event_request_ids=80; expected=80 |
| seed1/fifo | event_chain_uniform | 通过 |  |
| seed1/fifo | event_ts_monotonic | 通过 |  |
| seed1/fifo | notify_exactly_once | 通过 |  |
| seed1/fifo | tail_after_notify | 通过 | n_release_before_return=1; release_before_return=['t00016-s0'] |
| seed1/fifo | status_all_200 | 通过 | csv=['200']; events=['200'] |
| seed1/fifo | no_request_errors | 通过 |  |
| seed1/fifo | no_timeout_retries | 通过 | backend_done_attempts=[1]; note=attempts>1 表示发生过超时重试 |
| seed1/fifo | durations_match_events | 通过 | max_abs_delta_ms={'enqueue_gap_ms': 0.0, 'queue_wait_ms': 0.0, 'sched_wait_ms': 0.0, 'service_ms': 0.0, 'notify_lag_ms': 0.0, 'response_ms': 0.0}; n_requests_re |
| seed1/fifo | response_equals_segment_sum | 通过 | tolerance_ms=0.01; segments=enqueue_gap + queue_wait + service + notify_lag + return_lag |
| seed1/fifo | concurrency_le_1 | 通过 | swept_peak=1; reported_peak=1; max_in_flight=1 |
| seed1/fifo | reported_peak_matches | 通过 | reported_peak=1; swept_peak=1 |
| seed1/fifo | summary_stats_match | 通过 | tolerance_ms=0.002 |
| seed1/fifo | verification_block_matches | 通过 | reported_clean=True |
| seed1/fifo | flat_tier_and_predictor | 通过 | tier_override=1600; predictor_mode=global_mean; policy=fifo |
| seed1/fifo | all_max_tokens_flat | 通过 | csv_max_tokens=[1600] |
| seed1/fifo | scenario_diff_only_max_tokens | 通过 | n_rows=80; differing_fields={'max_tokens': 28}; v3_max_tokens=[32, 128, 1600]; v7_max_tokens=[1600] |
| seed1/hrrn_sliding | files_present | 通过 |  |
| seed1/hrrn_sliding | request_count | 通过 | csv_rows=80; event_request_ids=80; expected=80 |
| seed1/hrrn_sliding | event_chain_uniform | 通过 |  |
| seed1/hrrn_sliding | event_ts_monotonic | 通过 |  |
| seed1/hrrn_sliding | notify_exactly_once | 通过 |  |
| seed1/hrrn_sliding | tail_after_notify | 通过 |  |
| seed1/hrrn_sliding | status_all_200 | 通过 | csv=['200']; events=['200'] |
| seed1/hrrn_sliding | no_request_errors | 通过 |  |
| seed1/hrrn_sliding | no_timeout_retries | 通过 | backend_done_attempts=[1]; note=attempts>1 表示发生过超时重试 |
| seed1/hrrn_sliding | durations_match_events | 通过 | max_abs_delta_ms={'enqueue_gap_ms': 0.0, 'queue_wait_ms': 0.0, 'sched_wait_ms': 0.0, 'service_ms': 0.0, 'notify_lag_ms': 0.0, 'response_ms': 0.0}; n_requests_re |
| seed1/hrrn_sliding | response_equals_segment_sum | 通过 | tolerance_ms=0.01; segments=enqueue_gap + queue_wait + service + notify_lag + return_lag |
| seed1/hrrn_sliding | concurrency_le_1 | 通过 | swept_peak=1; reported_peak=1; max_in_flight=1 |
| seed1/hrrn_sliding | reported_peak_matches | 通过 | reported_peak=1; swept_peak=1 |
| seed1/hrrn_sliding | summary_stats_match | 通过 | tolerance_ms=0.002 |
| seed1/hrrn_sliding | verification_block_matches | 通过 | reported_clean=True |
| seed1/hrrn_sliding | flat_tier_and_predictor | 通过 | tier_override=1600; predictor_mode=sliding; policy=hrrn |
| seed1/hrrn_sliding | all_max_tokens_flat | 通过 | csv_max_tokens=[1600] |
| seed1/hrrn_sliding | scenario_diff_only_max_tokens | 通过 | n_rows=80; differing_fields={'max_tokens': 28}; v3_max_tokens=[32, 128, 1600]; v7_max_tokens=[1600] |
| seed1/hrrn_calibrated | files_present | 通过 |  |
| seed1/hrrn_calibrated | request_count | 通过 | csv_rows=80; event_request_ids=80; expected=80 |
| seed1/hrrn_calibrated | event_chain_uniform | 通过 |  |
| seed1/hrrn_calibrated | event_ts_monotonic | 通过 |  |
| seed1/hrrn_calibrated | notify_exactly_once | 通过 |  |
| seed1/hrrn_calibrated | tail_after_notify | 通过 | n_release_before_return=1; release_before_return=['t00031-s0'] |
| seed1/hrrn_calibrated | status_all_200 | 通过 | csv=['200']; events=['200'] |
| seed1/hrrn_calibrated | no_request_errors | 通过 |  |
| seed1/hrrn_calibrated | no_timeout_retries | 通过 | backend_done_attempts=[1]; note=attempts>1 表示发生过超时重试 |
| seed1/hrrn_calibrated | durations_match_events | 通过 | max_abs_delta_ms={'enqueue_gap_ms': 0.0, 'queue_wait_ms': 0.0, 'sched_wait_ms': 0.0, 'service_ms': 0.0, 'notify_lag_ms': 0.0, 'response_ms': 0.0}; n_requests_re |
| seed1/hrrn_calibrated | response_equals_segment_sum | 通过 | tolerance_ms=0.01; segments=enqueue_gap + queue_wait + service + notify_lag + return_lag |
| seed1/hrrn_calibrated | concurrency_le_1 | 通过 | swept_peak=1; reported_peak=1; max_in_flight=1 |
| seed1/hrrn_calibrated | reported_peak_matches | 通过 | reported_peak=1; swept_peak=1 |
| seed1/hrrn_calibrated | summary_stats_match | 通过 | tolerance_ms=0.002 |
| seed1/hrrn_calibrated | verification_block_matches | 通过 | reported_clean=True |
| seed1/hrrn_calibrated | flat_tier_and_predictor | 通过 | tier_override=1600; predictor_mode=calibrated; policy=hrrn |
| seed1/hrrn_calibrated | all_max_tokens_flat | 通过 | csv_max_tokens=[1600] |
| seed1/hrrn_calibrated | scenario_diff_only_max_tokens | 通过 | n_rows=80; differing_fields={'max_tokens': 28}; v3_max_tokens=[32, 128, 1600]; v7_max_tokens=[1600] |

## 已知现象：`release` 与 `return` 的线程竞态

`return` 由调用方线程在被唤醒后写出，`release` 由有界调度器工作线程在 `finally` 里写出，
两者并发，写入先后不固定；两者都晚于 `notify`，名额也只在后端工作结束后才释放，
因此不影响任何时长口径或并发计数。两个事件常落在同一个 15.6ms 刻度上（时间戳相等），
只有写入顺序能区分先后。以下为实际观测到 `release` 先于 `return` 写入的请求：

- `seed0/hrrn_sliding`：1 个请求的 `release` 早于 `return`（t00008-s0）。
- `seed1/fifo`：1 个请求的 `release` 早于 `return`（t00016-s0）。
- `seed1/hrrn_calibrated`：1 个请求的 `release` 早于 `return`（t00031-s0）。

## 运行日志扫描

- 日志存在：True，行数 18。
- 出现 429 0 次、408 0 次、timeout 0 次、retry 0 次。
- `clean=True` 6 次，`clean=False` 0 次。
