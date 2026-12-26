# E3d 的第一次运行（已被第二次运行取代，仅作审计留档）

本目录保存 E3d（`benchmark/experiments_aging_replay_noise.py`）**第一次完整运行**的产物。
第一次运行不是失败或被污染的尝试：它完整跑完 576 次重放并通过两道门，只是随后发现
H-N2 的分场景结论在 `summary.json` 里只有一个布尔字段（`per_scenario_agrees`），
无法区分"两场景都更高"与"只有一场景更高"，因此改写为两个字段
（`per_scenario_direction` 与 `per_scenario_reversal`）后重跑。

- `raw_runs.csv`：与现行 `../raw_runs.csv` **逐位相同**
  （md5 均为 `c82f113919baee7323e20b409c7bfdeb`，两个独立进程各写一次）。
- `summary.json`：与现行 `../summary.json` 的**唯一**差异在 `hypotheses/H-N2`：
  第一次为 `per_scenario_agrees: true`；现行为
  `per_scenario_direction: {v2_continuous_overload: higher, v2_continuous_long_heavy: higher}`
  与 `per_scenario_reversal: false`。**没有任何数值字段不同**（逐键递归比对，0 处 DIFF）。

本目录的产物**不参与任何结论**，只用于证明第二次运行没有改动任何数据。
