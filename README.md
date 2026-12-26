# AIOS: AI Agent Operating System

<a href='https://arxiv.org/abs/2403.16971'><img src='https://img.shields.io/badge/Paper-PDF-red'></a>
<a href='https://arxiv.org/abs/2312.03815'><img src='https://img.shields.io/badge/Paper-PDF-blue'></a>
<a href='https://docs.aios.foundation/'><img src='https://img.shields.io/badge/Documentation-AIOS-green'></a>
<a href='https://discord.gg/B2HFxEgTJX'><img src='https://img.shields.io/badge/Community-Discord-8A2BE2'></a>
[![Gurubase](https://img.shields.io/badge/Gurubase-Ask%20AIOS%20Guru-006BFF)](https://gurubase.io/g/aios)

<a href="https://trendshift.io/repositories/8908" target="_blank"><img src="https://trendshift.io/api/badge/repositories/8908" alt="agiresearch%2FAIOS | Trendshift" style="width: 250px; height: 55px;" width="250" height="55"/></a>
<a href="https://give.rutgersfoundation.org/aios-project/23717.html" target="_blank"><img src="docs/assets/sponsor.png" alt="Sponsor" style="width: 250px; height: 55px;" width="250" height="55"/></a>

AIOS is the AI Agent Operating System, which embeds large language model (LLM) into the operating system and facilitates the development and deployment of LLM-based AI Agents. AIOS is designed to address problems (e.g., scheduling, context switch, memory management, storage management, tool management, Agent SDK management, etc.) during the development and deployment of LLM-based agents, towards a better AIOS-Agent ecosystem for agent developers and agent users. AIOS includes the AIOS Kernel (this [AIOS](https://github.com/agiresearch/AIOS) repository) and the AIOS SDK (the [Cerebrum](https://github.com/agiresearch/Cerebrum) repository). AIOS supports both Web UI and Terminal UI.

## 📄 本仓库的课程项目：AIOS 调度优化（2026 秋季《操作系统》）

本仓库在 AIOS 内核的 LLM 请求路径上实现并评估了一组调度与耗时预测改进（及时返回、有界持续补位、HRRN / 最短优先 / 老化 / 比例阈值等选择策略、滑动与标定预测器），配套合成负载、公开 Azure trace 重放与真实 API 三类实验，全部实验脚本在 `benchmark/`。

| 文档 | 内容 |
| --- | --- |
| `docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md` | 最终报告正文；`面向混合负载的AIOS请求调度优化（长版）.tex` 是由 `benchmark/report_latex.py` 生成的 XeLaTeX 源码；随附的 `面向混合负载的AIOS请求调度优化（长版）.pdf` 由离线 Markdown→PDF 转换器（office-pdf）生成正文（当前环境未安装 TeX 发行版），**不是** XeLaTeX 编译产物；该转换器会丢弃 Markdown 图片，因此 5 张图由 `benchmark/report_pdf_figures.py` 生成整页图版页并按图题所在页插入（PDF 共 133 页） |
| 报告 附录 A | 全部实验的复现命令 |
| 报告 附录 B | 结果与图表清单 |
| 报告 附录 C | 结论变更总表（加强 / 削弱 / 重新界定）与未通过、null、不判定假设清单 |
| `docs-4v4/真实API补充实验.md` | 真实 API 补充实验记录（含历史 GLM 数据不可与 DeepSeek 数据混用的说明） |
| `docs-4v4/results-v2/AUDIT_v2.md` | 审计记录：核验、失败尝试、敏感性分析与负面结果 |
| `docs-4v4/results-v2/PREREG_v2.md` | 预注册：每个实验的假设、判定标准与运行时机 |
| `docs-4v4/results-v2/dispatch-reconstruction/` | 补充诊断 F：重建派发时刻口径（口径 R）与真实事件时间戳（口径 T）的逐运行对比 |
| `docs-4v4/results-v2/aging-replay-noise/` | E3d：在 E3c 的确定性模型里注入 E3b-3 实测的服务时间与估计器输入偏差（576 次重放）；另有补充诊断 L 的只读产物 `posthoc_granularity_uncertainty.*` 与第一次运行的审计留档 `attempt1_superseded/`；运行日志 `aging_replay_noise_run.log` / `diagnostics_e3d_posthoc_run.log` 由 `AUDIT_v2.md` §Y12 的复现核验补录 |
| `docs-4v4/results-v2/aging-arrival/` | E3f：实盘到达保真与槽位空闲实测（96 次墙钟运行、17280 条逐请求记录；mock 后端，不调用真实 API）；运行日志 `aging_arrival_run.log` |
| `docs-4v4/results-v2/aging-arrival-posthoc/` | E3f-post：归档执行顺序、槽位利用率与重锚（事后探索、只读） |
| `docs-4v4/results-v2/fidelity-compare/` | E3f-post2：E3b-3 与 E3f 的保真通道对比（事后探索、只读） |
| `docs-4v4/results-v2/aging-replay-noise-e3f/` | E3g：用 E3f 的保真数据重新标定噪声并重放（576 次确定性重放）；`raw_runs.csv` 的 md5 在三次独立进程重跑之间恒为 `431c73299ec417614b8dd1940b50f396` |

> **已作废 / 需更正的指标列。** `results-v2/aging/`（E3）、`results-v2/aging-repeat/`（E3b）与
> `results-v2/aging-replay/`（E3c）归档中的
> `overtake_pairs` / `overtaken_requests` / `max_overtaken` 三列由有缺陷的派发时刻重建产生，已整体作废；
> `real-replay*/replay_fidelity.csv` 的 `measured_overtake_pairs` 只有 `real/steady_mechanism/batched`
> 一行需要更正（归档 3 → 口径 T 下 0）。其余指标与保真度结论不受影响，详见报告 5.22 / 5.23。
> 引用过这三列的聚合已按剔除后口径重算（补充诊断 A / G / H）：`aging-repeat/identity_noise_no_overtake.*`、
> `aging-repeat/rejudge_no_overtake.*` 与 `aging/identity_diff_no_overtake.*`；原归档保留未改，
> 计数与判定一律以剔除后为准（判定类别均未变化），详见报告 5.24 与 `AUDIT_v2.md` §Y8。
> 全归档含这三列的 70 个文件已按产生脚本逐个清点（补充诊断 I）：
> `dispatch-reconstruction/overtake_contamination_sweep.*`，详见报告 5.25 与 `AUDIT_v2.md` §Y9。
> E3c 的保真自检 ①（`fifo` 的 `overtake_pairs == 0`，原记录 24 处违反）用的正是这三列，
> 按口径 T 确定性重放复核为 0 / 73（补充诊断 J）：`aging-replay/overtake_fidelity_check.*`；
> 排除 / 包含三个时间戳量化变体的敏感性复核（补充诊断 K）：`aging-replay/variant_sensitivity.*`。
> 因此 **R3 / R3b 恢复为预注册变体**（R3c-post 仍为事后变体，只作探索性证据），详见报告 5.26
> 与 `AUDIT_v2.md` §Y10。

> **E3d 的判据通过，但读法必须收缩。** `results-v2/aging-replay-noise/`（E3d，预注册）把 E3b-3
> 实测的服务时间与估计器输入偏差注入 E3c 的确定性模型，四条验证性假设 H-N1~H-N4 全部通过；
> 但 `summary.md` 第六节「E3c 系统性低于实盘源于缺失服务时间噪声」这一处置句**不得单独引用**——
> 补充诊断 L（`posthoc_granularity_uncertainty.*`，事后、只读、未预注册）显示：分场景方向相反
> （overload 改善、long_heavy 恶化），按种子配对后 long_heavy 的 Δ|比值−1| 区间不含 0 且方向为
> N1 更差，24 个 (场景, 条件) 单元里 N0 与 N1 的条件均值全部落在 E3 均值的 95% 区间内。
> 详见报告 5.27 与 `AUDIT_v2.md` §Y11。

> **参照系的影响大于被检验的效应；E3 归档的 overload seed0 批次不可复现。**
> `results-v2/aging-arrival/`（E3f，预注册）把 E3 的 96 个单元整轮重跑：到达保真 H-A1 边际成立
> （|偏差| 中位 4.941 ms ≤ 5.0、漂移 −0.806 ms / 100 请求）、**槽位空闲 H-A2 不成立**
> （`idle_ratio` 中位 0.0032、最大 0.0142）、与 E3 归档的可复现性 H-A3 **只在中位口径下成立**
> （96 单元中位 1.6%，但 overload p95 44.9%、最大 65.7%）。事后探索（`aging-arrival-posthoc/`、
> `fidelity-compare/`）显示：偏差集中在归档内 seed0 的 12 个单元（带符号中位 −0.4053，其余四个种子
> 在 ±2% 内），且 E3d 的噪声标定（E3b-3）尾部明显重于本轮会话（匹配子集 `service_error_ms`
> p95 55.3 ms 对 11.3 ms、最大 616.1 对 17.7 ms）。只把参照系从 E3 归档换成本轮实盘，
> overload 上零噪声 `N0` 的平均 |比值−1| 就从 0.2094 掉到 0.0277（18.2 pp），
> 而 E3d 报告的注入效应是 8.7 pp。
> `results-v2/aging-replay-noise-e3f/`（E3g，预注册）用 E3f 重新标定后，注入噪声在
> **两个场景、两个参照系上**都改善（本轮参照 overload 0.0277 → 0.0177、long_heavy 0.0333 → 0.0166），
> 但**标定与参照同源、部分循环**，不得读作「模型更接近真实系统」。
> 详见报告 5.28–5.31 与 `AUDIT_v2.md` §Y13–§Y16。

真实 API 实验从环境变量 `DEEPSEEK_API_KEY`（或仓库根目录的 `.env`）读取密钥；`.env` 已被 `.gitignore` 排除，仓库中不含任何凭据。

## 🏠 Architecture of AIOS
### Overview
<p align="center">
<img src="docs/assets/aios-figs/architecture.jpg">
</p>

The AIOS system is comprised of two key components: the AIOS kernel and the AIOS SDK.
The AIOS kernel acts as an abstraction layer over the operating system kernel, managing various resources that agents require, such as LLM, memory, storage and tool. 
The AIOS SDK is designed for agent users and developers, enabling them to build and run agent applications by interacting with the AIOS kernel.
AIOS kernel is the current repository and AIOS SDK can be found at [here](https://github.com/agiresearch/Cerebrum)

### Modules and Connections
Below shows how agents utilize AIOS SDK to interact with AIOS kernel and how AIOS kernel receives agent queries and leverage the chain of syscalls that are scheduled and dispatched to run in different modules. 
<p align="center">
<img src="docs/assets/aios-figs/details.png">
</p>

### Computer-use Specialized Architecture
For computer-use agent, the architecture extends the AIOS Kernel with significant enhancements focused on computer contextualization. While preserving essential components like LLM Core(s), Context Manager, and Memory Manager, the Tool Manager module has been fundamentally redesigned to incorporate a VM (Virtual Machine) Controller and MCP Server.
This redesign creates a sandboxed environment that allows agents to safely interact with computer systems while
maintaining a consistent semantic mapping between agent intentions and computer operations. 

<p align="center">
<img src="docs/assets/litecua-figs/architecture.png">
</p>

## 📰 News
- **[2025-07-08]** 🎉 The foundational paper [AIOS: LLM Agent Operating System](https://arxiv.org/abs/2403.16971) has been accepted by the Conference on Language Modeling (COLM 2025). Congratulations to the team!
- **[2025-07-02]** 🎉 AIOS has been selected as the finalist for AgentX – LLM Agents MOOC Competition, hosted by Berkeley RDI in conjunction with the Advanced LLM Agents MOOC. Congratulations to the team!
- **[2025-05-24]** 📋 Check out our paper on computer-use agent: [LiteCUA: Computer as MCP Server for Computer-Use Agent on AIOS](https://arxiv.org/pdf/2505.18829) and the corresponding [codebase](https://github.com/agiresearch/LiteCUA). 
- **[2025-03-13]** 📋 Paper [Cerebrum (AIOS SDK): A Platform for Agent Development, Deployment, Distribution, and Discovery](https://arxiv.org/abs/2503.11444) has been accepted by NAACL 2025! Features has been integrated into [Cerebrum](https://github.com/agiresearch/Cerebrum).
- **[2025-03-12]** 🔥 A major refactor of the codebase packed with powerful new features have been integrated into the main repo. Please check out the AIOS v0.2.2 release.
- **[2025-03-10]** 📋 Check out our paper on agentic memory [A-MEM: Agentic Memory for LLM Agents](https://arxiv.org/abs/2502.12110) and the corresponding [codebase](https://github.com/agiresearch/A-mem). 
- **[2025-02-07]** 📋 Our paper [From Commands to Prompts: LLM-based Semantic File System for AIOS](https://arxiv.org/abs/2410.11843) has been accepted by ICLR2025! The features of this paper has been integrated into AIOS as the **Terminal UI**. 
- **[2025-01-27]** 🔥 Deepseek-r1 (1.5b, 7b, 8b, 14b, 32b, 70b, 671b) has already been supported in AIOS, both open-sourced versions and deepseek apis (deepseek-chat and deepseek-reasoner) are available. 
- **[2024-11-30]** 🔥 AIOS v0.2: Disentangled AIOS Kernel (this [AIOS](https://github.com/agiresearch/AIOS) repository) and AIOS SDK (The [Cerebrum](https://github.com/agiresearch/Cerebrum) repository), Remote Kernel for agent users. 
- **[2024-09-01]** 🔥 AIOS supports multiple agent creation frameworks (e.g., ReAct, Reflexion, OpenAGI, AutoGen, Open Interpreter, MetaGPT). Agents created by these frameworks can onboard AIOS. Onboarding guidelines can be found at the [Doc](https://docs.aios.foundation/aios-docs/aios-agent/how-to-develop-agents).
- **[2024-07-10]** 📖 AIOS documentation is up, which can be found at [Website](https://docs.aios.foundation/).
- **[2024-06-20]** 🔥 Function calling for open-sourced LLMs (native huggingface, vLLM, ollama) is supported.
- **[2024-05-20]** 🚀 More agents with ChatGPT-based tool calling are added (i.e., MathAgent, RecAgent, TravelAgent, AcademicAgent and CreationAgent), their profiles and workflows can be found in [OpenAGI](https://github.com/agiresearch/OpenAGI).
- **[2024-05-13]** 🛠️ Local models (diffusion models) as tools from HuggingFace are integrated.
- **[2024-05-01]** 🛠️ The agent creation in AIOS is refactored, which can be found in our [OpenAGI](https://github.com/agiresearch/OpenAGI) package.
- **[2024-04-05]** 🛠️ AIOS currently supports external tool callings (google search, wolframalpha, rapid API, etc).
- **[2024-04-02]** 🤝 AIOS [Discord Community](https://discord.gg/B2HFxEgTJX) is up. Welcome to join the community for discussions, brainstorming, development, or just random chats! For how to contribute to AIOS, please see [CONTRIBUTE](https://github.com/agiresearch/AIOS/blob/main/docs/CONTRIBUTE.md).
- **[2024-03-25]** ✈️ Our paper [AIOS: LLM Agent Operating System](https://arxiv.org/abs/2403.16971) is released!
- **[2023-12-06]** 📋 After several months of working, our perspective paper [LLM as OS, Agents as Apps: Envisioning AIOS, Agents and the AIOS-Agent Ecosystem](https://arxiv.org/abs/2312.03815) is officially released.

## Different deployment modes of AIOS
Here are some key notations that are required to know before introducing the different modes of AIOS. 
- **AHM (Agent Hub Machine)**: Central server that hosts the agent marketplace/repository where users can publish, download, and share agents. Acts as the distribution center for all agent-related resources.
- **AUM (Agent UI Machine)**: Client machine that provides user interface for interacting with agents. Can be any device from mobile phones to desktops that supports agent visualization and control.
- **ADM (Agent Development Machine)**: Development environment where agent developers write, debug and test their agents. Requires proper development tools and libraries.
- **ARM (Agent Running Machine)**: Execution environment where agents actually run and perform tasks. Needs adequate computational resources for agent operations.

The following parts introduce different modes of deploying AIOS. **Currently, AIOS already supports Mode 1 and Mode 2, other modes with new features are still ongoing.**

### Mode 1 (Local Kernel Mode)

<p align="center">
<img src="docs/assets/aios-figs/stage1.png" width=300>
</p>

- Features:
  - For agent users: They can download agents from agent hub from Machine B and run agents on Machine A. 
  - For agent developers: They can develop and test agents in Machine A and can upload agents to agent hub on Machine B.

### Mode 2 (Remote Kernel Mode)

<p align="center">
<img src="docs/assets/aios-figs/stage2.png" width=300>
</p>

- Features: 
  - Remote use of agents: Agent users / developers can use agents on Machine B, which is different from the development and running machine (Machine A).  
  - Benefit users who would like to use agents on resource-restricted machine (e.g., mobile device or edge device)

### Mode 2.5 (Remote Kernel Dev Mode)

<p align="center">
<img src="docs/assets/aios-figs/stage2.5.png" width=300>
</p>

- Features:
  - Remote development of agents: Agent developers can develop their agents on Machine B while running and testing their agents in Machine A. Benefit developers who would like to develop agents on resource-restricted machine (e.g., mobile device or edge device)
- Critical technique:
  - Packaging and agent transmission on different machines for distributed agent development and testing

### Mode 3 (Personal Remote Kernel Mode)

<p align="center">
<img src="docs/assets/aios-figs/stage3.png" width=800>
</p>

- Ongoing Features:
  - Each user/developer can have their personal AIOS with long-term persistent data as long as they have registered account in the AIOS ecosystem
  - Their personal data can be synced to different machines with the same account

- Critical techniques:
  - User account registration and verification mechanism
  - Persistent personal data storage for each user's AIOS
  - Synchronization for different AIOS instances on different devices within the same account
  - Data privacy mechanism

### Mode 4 (Personal Remote Virtual Kernel Mode)

<p align="center">
<img src="docs/assets/aios-figs/stage4.png" width=800>
</p>

- Ongoing Features:
  - Different user/developer's personal AIOS kernels can co-exist in the same physical machine through virtualization
- Critical techniques:
  - Virtualization of different AIOS kernel instances in the same machine
  - Scheduling and resource allocation mechanism for different virtual machines located in the same machine


## ✈️ Getting Started
Please see our ongoing [documentation](https://docs.aios.foundation/) for more information.
- [Installation](https://docs.aios.foundation/aios-docs/getting-started/installation)
- [Quickstart](https://docs.aios.foundation/aios-docs/getting-started/quickstart)
- [WebUI Quickstart](https://docs.aios.foundation/aios-docs/getting-started/webui-quickstart)

### Installation
#### Requirements
##### Python
- Supported versions: **Python 3.10 - 3.11**

#### Installation from source

##### Step 1: Install AIOS Kernel
Git clone AIOS kernel
```bash
git clone https://github.com/agiresearch/AIOS.git
```
Create venv environment
```bash
python3.x -m venv venv # Only support for Python 3.10 and 3.11
source venv/bin/activate
```
or create conda environment
```bash
conda create -n venv python=3.x  # Only support for Python 3.10 and 3.11
conda activate venv
```

> [!TIP]
> We strongly recommend using [uv](https://github.com/astral-sh/uv) for faster and more reliable package installation.
> To install uv: 
> ```bash pip install uv```

**For GPU environments:**
```bash
uv pip install -r requirements-cuda.txt
```

**For CPU-only environments:**
```bash
uv pip install -r requirements.txt
```

Alternatively, if you prefer using pip:

**For GPU environments:**
```bash
pip install -r requirements-cuda.txt
```

**For CPU-only environments:**
```bash
pip install -r requirements.txt
```

##### Step 2: Install AIOS SDK (Cerebrum)
1. Clone the Cerebrum repository:
   ```bash
   git clone https://github.com/agiresearch/Cerebrum.git
   ```
  
2. Install using uv (recommended):
   ```bash
   cd Cerebrum && uv pip install -e .
   ```
   
   Or using pip:
   ```bash
   cd Cerebrum && pip install -e .
   ```

##### Step 3: Install Virtualized Environment (Optional)
To use the mcp for computer-use agent, we strongly recommend you install a virtualized environment equipped with GUI. Instructions can be found in [here](https://github.com/xlang-ai/OSWorld). 

**Note**: The machine where the AIOS kernel (AIOS) is installed must also have the AIOS SDK (Cerebrum) installed. Installing AIOS kernel will install the AIOS SDK automatically by default. If you are using the Local Kernel mode, i.e., you are running AIOS and agents on the same machine, then simply install both AIOS and Cerebrum on that machine. If you are using Remote Kernel mode, i.e., running AIOS on Machine 1 and running agents on Machine 2 and the agents remotely interact with the kernel, then you need to install both AIOS kernel and AIOS SDK on Machine 1, and install the AIOS SDK alone on Machine 2. Please follow the guidelines at [Cerebrum](https://github.com/agiresearch/Cerebrum) regarding how to install the SDK.

### Quickstart
Before launching AIOS, it is required to set up configurations. AIOS provides two ways of setting up configurations, one is to set up by directly modifying the configuration file, another is to set up interactively. 

#### Set up configuration file directly (Recommended)
You need API keys for services like OpenAI, Anthropic, Groq and HuggingFace. The simplest way to configure them is to edit the `aios/config/config.yaml`.

> [!TIP]
> It is important to mention that, we strongly recommend using the `aios/config/config.yaml` file to set up your API keys. This method is straightforward and helps avoid potential sychronization issues with environment variables. 

A simple example to set up your API keys in `aios/config/config.yaml` is shown below:
```yaml
api_keys:
  openai: "your-openai-key"    
  gemini: "your-gemini-key"    
  groq: "your-groq-key"      
  anthropic: "your-anthropic-key" 
  huggingface:
    auth_token: "your-huggingface-token-for-authorized-models"  
    cache_dir: "your-cache-dir-for-saving-models"
  novita: "your-novita-api-key"
```

To obtain these API keys:
1. Deepseek API: Visit https://api-docs.deepseek.com/
2. OpenAI API: Visit https://platform.openai.com/api-keys
3. Google Gemini API: Visit https://makersuite.google.com/app/apikey
4. Groq API: Visit https://console.groq.com/keys
5. HuggingFace Token: Visit https://huggingface.co/settings/tokens
6. Anthropic API: Visit https://console.anthropic.com/keys
7. Novita AI API: Visit https://novita.ai/api-keys

#### Configure LLM Models
You can configure which LLM models to use in the same `aios/config/config.yaml` file. Here's an example configuration:

```yaml
llms:
  models:
    # Ollama Models
    - name: "qwen2.5:7b"
      backend: "ollama"
      hostname: "http://localhost:11434"  # Make sure to run ollama server

    # vLLM Models
    - name: "meta-llama/Llama-3.1-8B-Instruct"
      backend: "vllm"
      hostname: "http://localhost:8091/v1"  # Make sure to run vllm server
```

**Using Ollama Models:** 
1. First, download ollama from https://ollama.com/
2. Start the ollama server in a separate terminal:
```bash
ollama serve
```
3. Pull your desired models from https://ollama.com/library:
```bash
ollama pull qwen2.5:7b  # example model
```

> [!TIP]
> Ollama supports both CPU-only and GPU environments. For more details about ollama usage, visit [ollama documentation](https://github.com/ollama/ollama)

**Using vLLM Models:**
1. Install vLLM following their [installation guide](https://docs.vllm.ai/en/latest/getting_started/installation.html)
2. Start the vLLM server in a separate terminal:
```bash
vllm serve meta-llama/Llama-3.1-8B-Instruct --port 8091
```

> [!NOTE]
> vLLM currently only supports Linux and GPU-enabled environments. If you don't have a compatible environment, please choose other backend options.
> To enable the tool calling feature of vllm, refer to https://docs.vllm.ai/en/latest/features/tool_calling.html

**Using HuggingFace Models:** 
You can configure HuggingFace models with specific GPU memory allocation:
```yaml
- name: "meta-llama/Llama-3.1-8B-Instruct"
  backend: "huggingface"
  max_gpu_memory: {0: "24GB", 1: "24GB"}  # GPU memory allocation
  eval_device: "cuda:0"  # Device for model evaluation
```

#### Set up interactively

Alternatively, you can set up aios configurations interactively by using the following command. 

- `aios env list`: Show current environment variables, or show available API keys if no variables are set
- `aios env set`: Show current environment variables, or show available API keys if no variables are set
- `aios refresh`: Refresh AIOS configuration.
  Reloads the configuration from aios/config/config.yaml.
  Reinitializes all components without restarting the server.
  The server must be running.

When no environment variables are set, the following API keys will be shown:
- `DEEPSEEK_API_KEY`: Deepseek API key for accessing Deepseek services
- `OPENAI_API_KEY`: OpenAI API key for accessing OpenAI services
- `GEMINI_API_KEY`: Google Gemini API key for accessing Google's Gemini services
- `GROQ_API_KEY`: Groq API key for accessing Groq services
- `HF_AUTH_TOKEN`: HuggingFace authentication token for accessing models
- `HF_HOME`: Optional path to store HuggingFace models
- `NOVITA_API_KEY`: Novita AI API key for accessing Novita AI services

#### Launch AIOS
After you setup your keys or environment parameters, then you can follow the instructions below to start.

Run:

```
bash runtime/launch_kernel.sh
```

Or if you need to explicity set the Python version by running `python3.10`, `python3.11`, `python3`, etc. run the command below:

```
python3.x -m uvicorn runtime.launch:app --host 0.0.0.0 --port 8000 # replace the port with your own port
```

You also need to set up the host and port in the configuration of Cerebrum (AIOS SDK) to make sure it is consistent with the configurations of AIOS. 

You can also force the kernel to run in the background with:
```
python3.x -m uvicorn runtime.launch:app --host 0.0.0.0 > uvicorn.log 2>&1 &
```

And you can run it even after the shell closes by typing `nohup` before the entire command.

Command to launch the kernel in the background so it continues running even after the active shell is closed, while also logging information to the specified log file (recommended):

```
nohup python3 -m uvicorn runtime.launch:app --host 0.0.0.0 --port 8000 > uvicorn.log 2>&1 &
```

#### Interact with AIOS terminal

To interact with the AIOS terminal (LLM-based semantic file system), you can run the following command to start the AIOS terminal.

```
python scripts/run_terminal.py
```

Then you can start interacting with the AIOS terminal by typing natural language commands. 

If you successfully start the AIOS terminal, it will be shown as below: 

<p align="center">
<img src="docs/assets/terminal-figs/example.png" width=800>
</p>

Detailed instructions of how to use the AIOS terminal can be found at [here](https://github.com/agiresearch/AIOS-LSFS)

> [!WARNING]
> The rollback feature of the AIOS terminal requires the connection to the redis server. Make sure you have the redis server running if you would like to use the rollback feature.

#### Run computer-use Agent
Make sure you have installed a virtualized environment with GUI, then you can refer to [Cerebrum](https://github.com/agiresearch/Cerebrum) for how to run the computer-use agent. 

### Supported Agent Frameworks
- [OpenAGI](https://github.com/agiresearch/openagi)
- [AutoGen](https://github.com/microsoft/autogen)
- [Open-Interpreter](https://github.com/OpenInterpreter/open-interpreter)
- [MetaGPT](https://github.com/geekan/MetaGPT?tab=readme-ov-file)

### Supported LLM Cores
| Provider 🏢 | Model Name 🤖 | Open Source 🔓 | Model String ⌨️ | Backend ⚙️ | Required API Key |
|:------------|:-------------|:---------------|:---------------|:---------------|:----------------|
| Anthropic | [All Models](https://makersuite.google.com/app/apikey) | ❌ | model-name | anthropic | ANTHROPIC_API_KEY |
| OpenAI | [All Models](https://platform.openai.com/docs/models) | ✅ | model-name | openai | OPENAI_API_KEY |
| Deepseek | [All Models](https://api-docs.deepseek.com/) | ✅ | model-name | deepseek | DEEPSEEK_API_KEY |
| Google | [All Models](https://makersuite.google.com/app/apikey) | ❌ | model-name | gemini| GEMINI_API_KEY |
| Groq | [All Models](https://console.groq.com/keys) | ✅ | model-name | groq | GROQ_API_KEY |
| HuggingFace | [All Models](https://huggingface.co/models/) | ✅ | model-name |huggingface| HF_HOME |
| ollama | [All Models](https://ollama.com/search) | ✅ | model-name | ollama | - |
| vLLM | [All Models](https://docs.vllm.ai/en/latest/) | ✅ | model-name | vllm | - |
| Novita | [All Models](https://novita.ai/models/llm) | ✅ | model-name | novita | NOVITA_API_KEY |

## 🔧 Experimental Rust Rewrite (aios-rs)
An early experimental Rust scaffold lives in `aios-rs/` providing trait definitions and minimal placeholder implementations (context, memory, storage, tool, scheduler, llm). This is NOT feature-parity yet; it's a foundation for incremental porting and performance-focused components.

### Try It
```bash
cd aios-rs
cargo build
cargo test
```

### Example (Echo LLM + Noop Scheduler)
```rust
use aios_rs::prelude::*;

fn main() -> anyhow::Result<()> {
  let llm = std::sync::Arc::new(EchoLLM);
  let memory = std::sync::Arc::new(std::sync::Mutex::new(InMemoryMemoryManager::new()));
  let storage = std::sync::Arc::new(FsStorageManager::new("/tmp/aios_store"));
  let tool = std::sync::Arc::new(NoopToolManager);
  let mut scheduler = NoopScheduler::new(llm, memory, storage, tool);
  scheduler.start()?;
  scheduler.stop()?;
  Ok(())
}
```

## Reference
```
@article{mei2025aios,
  title={AIOS: LLM Agent Operating System},
  author={Mei, Kai and Zhu, Xi and Xu, Wujiang and Hua, Wenyue and Jin, Mingyu and Li, Zelong and Xu, Shuyuan and Ye, Ruosong and Ge, Yingqiang and Zhang, Yongfeng}
  journal={In Proceedings of the 2nd Conference on Language Modeling (COLM 2025)},
  year={2025}
}
@article{mei2025litecua,
  title={LiteCUA: Computer as MCP Server for Computer-Use Agent on AIOS},
  author={Mei, Kai and Zhu, Xi and Gao, Hang and Lin, Shuhang and Zhang, Yongfeng},
  journal={arXiv preprint arXiv:2505.18829},
  year={2025}
}
@article{xu2025mem,
  title={A-Mem: Agentic Memory for LLM Agents},
  author={Xu, Wujiang and Liang, Zujie and Mei, Kai and Gao, Hang and Tan, Juntao and Zhang, Yongfeng},
  journal={arXiv:2502.12110},
  year={2025}
}
@inproceedings{rama2025cerebrum,
  title={Cerebrum (AIOS SDK): A Platform for Agent Development, Deployment, Distribution, and Discovery}, 
  author={Balaji Rama and Kai Mei and Yongfeng Zhang},
  booktitle={2025 Annual Conference of the Nations of the Americas Chapter of the Association for Computational Linguistics},
  year={2025}
}
@inproceedings{shi2025from,
  title={From Commands to Prompts: {LLM}-based Semantic File System for AIOS},
  author={Zeru Shi and Kai Mei and Mingyu Jin and Yongye Su and Chaoji Zuo and Wenyue Hua and Wujiang Xu and Yujie Ren and Zirui Liu and Mengnan Du and Dong Deng and Yongfeng Zhang},
  booktitle={The Thirteenth International Conference on Learning Representations},
  year={2025},
  url={https://openreview.net/forum?id=2G021ZqUEZ}
}
@article{ge2023llm,
  title={LLM as OS, Agents as Apps: Envisioning AIOS, Agents and the AIOS-Agent Ecosystem},
  author={Ge, Yingqiang and Ren, Yujie and Hua, Wenyue and Xu, Shuyuan and Tan, Juntao and Zhang, Yongfeng},
  journal={arXiv:2312.03815},
  year={2023}
}
```

## 🚀 Contributions
For how to contribute, see [CONTRIBUTE](https://github.com/agiresearch/AIOS/blob/main/docs/CONTRIBUTE.md). If you would like to contribute to the codebase, [issues](https://github.com/agiresearch/AIOS/issues) or [pull requests](https://github.com/agiresearch/AIOS/pulls) are always welcome!

## 🌍 AIOS Contributors
[![AIOS contributors](https://contrib.rocks/image?repo=agiresearch/AIOS&max=300)](https://github.com/agiresearch/AIOS/graphs/contributors)

## Acknowledgement
We learned the design and reused code from the following projects: [LiteLLM](https://docs.litellm.ai/docs/), [OSWorld](https://os-world.github.io/).

## 🤝 Discord Channel
If you would like to join the community, ask questions, chat with fellows, learn about or propose new features, and participate in future developments, join our [Discord Community](https://discord.gg/B2HFxEgTJX)!
