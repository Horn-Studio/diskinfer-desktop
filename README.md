# diskinfer-desktop - 在Windows设备上运行超大参数GGUF语言模型

<div align="center">
  <img src="docs/screenshots/windows-models.png" width="32%" alt="模型页" />
  <img src="docs/screenshots/windows-chat.png" width="32%" alt="对话页" />
  <img src="docs/screenshots/windows-api.png" width="32%" alt="API / New API 页" />
</div>


diskinfer由llama.cpp修改，通过使用arena对磁盘权重进行交换来计算，使模型流式加载，从而在低RAM设备上运行比自身RAM大得多的模型。diskinfer 推理模型时，权重全程留在硬盘，不依靠系统的 swap 和 mmap，推理时按计算图节点把张量读进一块固定大小的内存 arena，用完即按 LRU 换出。代价是每个 token 都要把模型读一遍，运行速度基本正比于磁盘读速度。正因如此，设备可运行的最大模型取决于该模型的最大单张量/层大小，而不是整机内存总量。

**模型与发布包下载**：ModelScope 仓库 [HornStudio/diskinfer-engine](https://www.modelscope.cn/models/HornStudio/diskinfer-engine)（含模型、Windows/Linux 发布包与组件包）。

---
**1.1.0版本已发布！本次是Windows端的首次Studio化更新**：

🌟从TUI走向AI Studio！新增Windows Studio：Material 3界面 + PySide6 WebEngine桌面壳 + Python标准库HTTP/SSE后端，模型 / 对话 / 集群 / API / 模型市场 / 终端 / 设置七个页面，深浅色与主色跟随Windows强调色，界面语言简体中文 / English / 繁體中文。

🌟统一新TUI！三端（Android / Windows / Linux）共用同一套`examples/diskui`：模型选择 → 设置页 → 运行页，另加同进程`/v1` API；`disktui.exe`仍是一个静态单文件exe。

🌟极限小arena！arena小于最大张量时自动进入tiny分块模式，按行分块 / 行窗口读取，下限压到8 MiB；配合Prefill批量与常驻/峰值RAM预估，小内存机器也能把大模型跑起来。

🌟MoE专家级快速路径！`MUL_MAT_ID`只读取router选中的专家切片，不再整张`ffn_*_exps`换入；开启时自动禁用预读线程。

🌟跨平台集群！Windows与Android可任意主从搭配：UDP 3249自动发现、TCP 3249控制面、TCP 3250数据面，完整模型走`HORNFILE2`、按层分片走`HORNSHARD2`，均带SHA-256校验；主设备保留最后3层与采样，其余按内存 / 核心 / 负载加权拆分。

🌟内嵌New API网关！可选开关，v0.9.10，渠道（OpenAI / Anthropic / Azure / Gemini / Ollama / 自定义）、Token额度与白名单、限流与自用模式，`/v1`由本地引擎与上游渠道统一反代；不暴露New API自带的网页控制台。

🌟模型市场！ModelScope / HuggingFace / HF镜像三源搜索，量化标签筛选，断点续传与SHA校验，下载直接落到当前模型目录。

🌟源码同步到llama.cpp master `16f090f`（CMake `1.1.0-dev`）；本轮只发布Windows包，`linux/`源码保留但**不提供Linux发布产物**。

## 支持的设备

- `Windows 10/11 x64`
- 发布包解压即用；Studio需要系统Python `3.10+`（Web服务、桌面壳、集群与网关管理都跑在Python里）
- `PySide6`可选：没装也能用`studio\start-browser.cmd`走浏览器
- 源码构建需要 Visual Studio 2022「使用C++的桌面开发」工作负载 + CMake `3.20+`
- Linux：`linux/`源码保留，本轮不提供发布包，自行构建

## 关于后端

Windows发布包内置两个组件：

1. **diskinfer**：磁盘流式fork，支持arena、tiny分块、MoE快速路径、层进度与集群参数。
2. **New API v0.9.10**：可选网关，AGPL-3.0，随仓库以压缩包分发（`windows/studio/gateway/new-api.zip`），首次启动解压为`new-api.exe`。

原版llama.cpp `llama-server`不随包分发；需要内存内推理时可用`src/llama.cpp-fork`自行构建`llama-completion`。

## 主要功能

- 本地GGUF模型导入、扫描、搜索、下载，显示架构、层数、参数量与大小
- Windows风格对话：Markdown、代码块、思考过程折叠、token / 速度 / 首token指标、会话历史、重新生成与停止
- Windows集群：UDP自动发现、主/从切换、完整模型与分片分发、加权分层链路、worker监视器、手工层区间
- OpenAI / Anthropic兼容API中继与API Key管理，内嵌New API渠道 / Token / 自用模式
- 模型市场：ModelScope / HuggingFace / HF镜像，量化筛选、断点续传、SHA校验
- 终端只读事件流：引擎 / 集群 / API日志与系统指标
- 外置JSON语言包：简体中文、English、繁體中文
- Material 3设计的Windows AI Studio

## 上游同步

- 基线：`ggml-org/llama.cpp` master `16f090f92c0e2ac6dfddcaf93589a9b158c598c7`
- CMake版本：`1.1.0-dev`；ggml `1.1.1`
- fork补丁：`patch/disk-stream-master-16f090f.patch`（406,359 B，SHA256 `C2CAA01F2A6C52E24A35EC599C1B98A91EC63090609E02A9E0E2FD8BD05BD59A`）
- `src/llama.cpp-fork`已含补丁，日常构建不需要再重放

## 构建Studio包

需要 Visual Studio 2022「使用C++的桌面开发」+ CMake `3.20+`，以及可用的系统Python 3.10+。

```powershell
pwsh -File windows\build\build-windows.ps1
pwsh -File windows\build\package-studio.ps1 -Version 1.1.0
```

输出：

```text
dist\diskinfer-windows-1.1.0-win-x64.zip
dist\SHA256SUMS.txt
```

发布包结构：

```text
studio\                 Windows Studio（Web UI + 后端 + 引擎 + 内嵌 New API）
bin\disktui.exe         TUI / API 单文件引擎
docs\screenshots\       README 截图
src\llama.cpp-fork\     三端共用 fork 源码
README.md  LICENSE  VERSION.txt  SHA256SUMS.txt
```

解压后运行`studio\start.cmd`，默认打开`http://127.0.0.1:8765`。只开浏览器用`studio\start-browser.cmd`，只起服务用`python studio\launcher.py --no-window`。

## 构建引擎

`windows\build\build-windows.ps1`从`src\llama.cpp-fork`构建静态单文件exe：

```text
build\out\win-x64\disktui.exe            # 新 TUI（模型选择 → 设置页 → 运行页 + /v1 API）
build\out\win-x64\diskrun.exe            # 最小驱动（贪心 token id 对比）
build\out\win-x64\diskc.exe              # 常驻 JSON 行协议引擎
build\out\win-x64\llama-completion.exe   # 标准 llama.cpp 工具
```

常用参数：`-Clean`、`-Jobs N`、`-BuildDir`、`-OutDir`、`-Targets`、`-SharedLibs`。编译日志在`build\*.log`。

```powershell
build\out\win-x64\disktui.exe -m model.gguf
build\out\win-x64\disktui.exe -m model.gguf --api-only --port 4000
```

`disktui.exe`需要真实终端；无头场景用`--api-only`。`/v1` API默认端口4000、无鉴权、同时只跑一个推理，忙时返回`HTTP 429`。

## 引擎与Studio包

- 引擎与Studio分开构建、分开打包：`build-windows.ps1`产出exe，`package-studio.ps1`组装发布包并生成`SHA256SUMS.txt`。
- Studio不内嵌推理代码，把`disktui.exe`当子进程管理（`--api-only -m -c -ub -t --host --port`），对话框走SSE。
- 集群参数由Studio启动引擎时自动附加：`--cluster-master` / `--cluster-worker` / `--cluster-split` / `--cluster-start` / `--cluster-end` / `--cluster-next`。
- 打包会排除`config.json`、`gateway/admin.json`、`gateway/data/`、日志与`__pycache__`。

## Native TUI / 命令行工具链

仓库原有内容全部保留：

- `src/llama.cpp-fork`
- `src/PATCHES.md`
- `src/UPSTREAM.txt`
- `windows/device/`
- `windows/gui/`
- `windows/build/build-windows.ps1`
- `windows/test/`

它们仍可独立构建`disktui`、`diskrun`、`diskc`、`llama-completion`和命令行启动包。本轮交付以Windows Studio与引擎包为主，旧TUI启动器与PySide6工作台不再是主入口。

## License

仓库原生代码沿用[LICENSE](LICENSE)。llama.cpp / ggml为MIT；New API为AGPL-3.0，对应源码与许可说明见`windows/studio/gateway/SOURCE-OFFER.md`；外部模块与模型权重分别遵循其上游许可。
