# E3 补充诊断（修正版）：剔除作废越位列后的逐位相等不一致计数

**事后修正**；口径与判据见 `PREREG_v2.md` 的「补充诊断 H」（在看到任何重算结果之前写定）。
脚本 `benchmark/diagnostics_identity_diff_no_overtake.py`；只读 E3 归档，不发起任何运行，不修改 `verdicts.{json,md}`。

剔除的三列（补充诊断 F 判定作废）：

- `overtake_pairs`（已剔除）
- `overtaken_requests`（已剔除）
- `max_overtaken`（已剔除）

比较列数 26 → **23**（含 `scenario` / `seed` / `predictor` 等标识性数值列，口径与 `identity_diff` 一致）。

## 零、自检

- 用全列重算与 `verdicts.json` 逐位一致：**是**。

## 一、逐（假设, 场景, 比较）

| 假设 | 场景 | 比较 | 种子 | 列数 前→后 | 比较值 前→后 | 不一致 前→后 | 其中作废列 | 剔除后仍不一致 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| H3.1 | v2_continuous_overload | aging_5.0 vs shortest | 5 | 26 → 23 | 130 → 115 | 86 → 72 | 14 / 15 | 是 |
| H3.1 只报告（跨负载） | v2_continuous_long_heavy | aging_5.0 vs shortest | 3 | 26 → 23 | 78 → 69 | 53 → 45 | 8 / 9 | 是 |
| H3.4 | v2_continuous_overload | ratio_0 vs hrrn | 5 | 26 → 23 | 130 → 115 | 90 → 75 | 15 / 15 | 是 |
| H3.4 | v2_continuous_overload | ratio_inf vs shortest | 5 | 26 → 23 | 130 → 115 | 89 → 74 | 15 / 15 | 是 |
| H3.4 | v2_continuous_long_heavy | ratio_0 vs hrrn | 3 | 26 → 23 | 78 → 69 | 51 → 43 | 8 / 9 | 是 |
| H3.4 | v2_continuous_long_heavy | ratio_inf vs shortest | 3 | 26 → 23 | 78 → 69 | 52 → 44 | 8 / 9 | 是 |

## 二、判据结论

- 剔除后「不一致 = 0」的比较 **0 / 6** 个（判据：> 0 则必须在报告附录 C 新增一行并重新审视该假设）。
- 合计不一致处 421 → **353**；其中来自作废列的 68 处。
- 计数以剔除后为准；剔除前数值同时保留，便于对照。

