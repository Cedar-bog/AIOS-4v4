# 数据来源说明

本目录的 `azure_code.csv` 与 `azure_conv.csv` 来自公开数据集 **Azure LLM inference trace 2023**（`Azure/AzurePublicDataset` 仓库）。

## 来源与对应关系

| 本地文件 | 上游文件名 | 下载地址 |
| --- | --- | --- |
| `azure_code.csv` | `AzureLLMInferenceTrace_code.csv` | https://raw.githubusercontent.com/Azure/AzurePublicDataset/master/data/AzureLLMInferenceTrace_code.csv |
| `azure_conv.csv` | `AzureLLMInferenceTrace_conv.csv` | https://raw.githubusercontent.com/Azure/AzurePublicDataset/master/data/AzureLLMInferenceTrace_conv.csv |

- 数据集说明：https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md
- 字段：`TIMESTAMP`（调用时间）、`ContextTokens`（输入上下文 token 数）、`GeneratedTokens`（生成 token 数）
- 采集时间：2023-11-11（据上游文档）；本地样本的 `TIMESTAMP` 覆盖 2023-11-16 18:15–19:14
- 请求条数（不含表头）：`azure_code.csv` 8818 条，`azure_conv.csv` 19365 条

## 校验（2026-12-22 核实）

从上游 raw 地址重新下载并比对 SHA-256，与本地文件完全一致：

| 文件 | 字节数 | SHA-256 |
| --- | --- | --- |
| `azure_code.csv` | 320117 | `54e9a6d2a4bd06ba1e060304b900abbc74cbea53de96506e60fe5bb4f2277fb6` |
| `azure_conv.csv` | 719188 | `2f1e5b666d4e3055fdbba98598ce2ec307767b9064e03e2fa46676dbcc7d0bf8` |

## 许可与引用

- 许可：CC BY 4.0（Attribution 4.0 International），见上游仓库 `LICENSE`。
- 引用：Pratyush Patel, Esha Choukse, Chaojie Zhang, Aashaka Shah, Íñigo Goiri, Saeed Maleki, Ricardo Bianchini. "Splitwise: Efficient generative LLM inference using phase splitting", ISCA 2024.

## 使用说明

上游说明该数据是 Azure 生产推理服务的样本，出于隐私不包含提示词内容，只提供输入/输出 token 数。本项目仅使用 `(ContextTokens, GeneratedTokens)` 对作为负载长度分布、用于驱动模拟后端或离线重放，不涉及任何提示词内容。

上游另提供 2024 版（DynamoLLM, HPCA 2025，含 code/conv 一周规模文件）；本项目当前使用 2023 版。
