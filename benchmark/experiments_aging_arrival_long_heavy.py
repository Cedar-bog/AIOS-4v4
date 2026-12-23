"""E3i：long_heavy 在 10 个种子（0–9）下的条件排序可分辨性（预注册见 PREREG_v2.md §E3i）。

**mock 后端的实盘框架重跑，不调用任何真实 API。**
本脚本**不修改** `experiments_aging_arrival.py`：它只 import 该模块、覆盖模块级的 `SEEDS`
（long_heavy 由 0–2 扩到 0–9），再以 `--scenarios v2_continuous_long_heavy` 调用其 `main`。
运行配置、`_run_job` 路径、执行顺序（种子 → 条件）与 E3f / E3h 逐字节相同。

产物：`docs-4v4/results-v2/aging-arrival-3/{arrival.csv,runs.csv,summary.json,summary.md}`。
`summary.md` 由未修改的 E3f 脚本生成，标题与假设编号沿用 E3f，
结论一律以 `benchmark/diagnostics_e3i_long_heavy_seeds.py` 的产物为准。
"""

from __future__ import annotations

from typing import Optional, Sequence

from . import experiments_aging_arrival as _arrival

SCENARIO = "v2_continuous_long_heavy"
SEEDS = tuple(range(0, 10))
OUT_ROOT = "docs-4v4/results-v2/aging-arrival-3"
TMP_ROOT = ".v3_tmp_aging_arrival_3"


def main(argv: Optional[Sequence[str]] = None) -> int:
    _arrival.SEEDS = {SCENARIO: SEEDS}
    return _arrival.main([
        "--scenarios", SCENARIO,
        "--out", OUT_ROOT,
        "--tmp", TMP_ROOT,
    ])


if __name__ == "__main__":
    raise SystemExit(main())
