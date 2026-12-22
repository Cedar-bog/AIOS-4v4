# 已被取代（保留作审计留档）

本目录是 v3 的**单种子**（仅 `seed0/*` 4 份服务实现）离线重放结果，生成于两种子重放之前。

- 正式结果：`docs-4v4/results-v2/real-replay-v3/`（2 种子 × 4 条件 = 8 份服务实现）
- 本目录不参与任何结论；其中 `replay_report.md` 的 H5 判定只有 4 份实现，且
  `H5.5_ratio_k_strict_win_all_realizations` 键名在当时的实现里实际是"至少一个实现严格胜出"
  （该缺陷已在 `benchmark/real_replay.py` 修复，见 AUDIT_v2.md §L4）。
- 保留原因：记录"先做单种子、后补第二个种子"的过程，不删除。
