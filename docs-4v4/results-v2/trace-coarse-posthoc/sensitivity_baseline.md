# E16b 份额基线口径的敏感性重算（不新增仿真）

计划与背景：`docs-4v4/results-v2/AUDIT_v2.md` §X5（写于本次重算之前）。
数据：`docs-4v4/results-v2/trace-coarse-posthoc/runs.csv`（1440 行，已归档）。

## 一、校验

| 校验 | 结果 |
| --- | --- |
| 1 口径 A 逐格复现已归档 `summary.json` 的 share | rows=96 cells=96 max_abs_diff=4.988e-05 passed=True |
| 2 default 臂份额在 A / B 下逐位相同（判据只用 default 臂） | cells=48 max_abs_diff=0.000e+00 passed=True |

## 二、判定对比（判据只用 default 臂，预期完全相同）

| 假设 | A 命中 | B 命中 | 门槛 | A 结论 | B 结论 |
| --- | --- | --- | --- | --- | --- |
| H16b.1 | 16/16 | 16/16 | 12/16 | 通过 | 通过 |
| H16b.2 | 10/16 | 10/16 | 12/16 | 未通过 | 未通过 |
| H16b.3 | 16/16 | 16/16 | 12/16 | 通过 | 通过 |

## 三、b1024 臂（只作一致性报告，不在判据内）的差值符号

`delta = share(coarse3) − share(coarse3_shuffle)`；同臂跨模式差值的符号在两种口径下理论上不变（分子与基线无关），此处实测确认。

| trace | ρ | policy | delta_A | delta_B | A 符号 | B 符号 | 符号一致 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `azure_code.csv` | 0.65 | shortest | 0.7100 | 0.6699 | 正 | 正 | True |
| `azure_code.csv` | 0.65 | hrrn | 0.4624 | 0.4867 | 正 | 正 | True |
| `azure_code.csv` | 0.85 | shortest | 0.8240 | 0.7559 | 正 | 正 | True |
| `azure_code.csv` | 0.85 | hrrn | 0.3603 | 0.3658 | 正 | 正 | True |
| `azure_code.csv` | 1.0 | shortest | 0.6003 | 0.5059 | 正 | 正 | True |
| `azure_code.csv` | 1.0 | hrrn | 0.3256 | 0.3304 | 正 | 正 | True |
| `azure_code.csv` | 1.5 | shortest | 0.6194 | 0.5750 | 正 | 正 | True |
| `azure_code.csv` | 1.5 | hrrn | 0.3839 | 0.3860 | 正 | 正 | True |
| `azure_conv.csv` | 0.65 | shortest | 0.8674 | 1.2600 | 正 | 正 | True |
| `azure_conv.csv` | 0.65 | hrrn | 0.3690 | 0.4442 | 正 | 正 | True |
| `azure_conv.csv` | 0.85 | shortest | 0.7088 | 1.2102 | 正 | 正 | True |
| `azure_conv.csv` | 0.85 | hrrn | 0.4130 | 0.5748 | 正 | 正 | True |
| `azure_conv.csv` | 1.0 | shortest | 0.6313 | 0.9478 | 正 | 正 | True |
| `azure_conv.csv` | 1.0 | hrrn | 0.3825 | 0.5077 | 正 | 正 | True |
| `azure_conv.csv` | 1.5 | shortest | 0.7483 | 1.1835 | 正 | 正 | True |
| `azure_conv.csv` | 1.5 | hrrn | 0.4490 | 0.6410 | 正 | 正 | True |

## 四、局限

- 本节只做口径重算，不新增任何仿真；所有原始行来自已归档的 runs.csv。
- E16b 的三条判据只用 default 臂，其 flat 基线在两种口径下相同，因此判定不变；b1024 臂只作一致性报告。
- 同臂跨模式差值的符号在两种口径下不变（分子与基线无关），幅度按 1/(flat − oracle) 缩放；第三节实测确认符号一致。
- 报告 5.18 中引用的 b1024 差值幅度（−0.326~−0.868）依赖基线，需按第三节改写。
