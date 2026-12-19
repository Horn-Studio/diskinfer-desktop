本次发布为 Diskinfer Windows 1.3.0（Windows 桌面端；WinUI 3 + PLE 多设备拆分）。以下列出 GitHub 现有 Windows 1.1.0 之后到 1.3.0 的全部更新条目，包含 1.2.x 期间加入的远程连接能力。

1. Windows UI 改为原生 WinUI 3（Windows App SDK 1.7 / .NET 8，unpackaged 自包含 x64），替代原 PySide6 WebEngine Studio；NavigationView 壳与 8 个页面（首页、聊天、模型、远程共享、集群、日志、后端、设置）、深蓝渐变主题、自定义标题栏。
2. 新 Windows 图标：深蓝方圆形底 + 白色 mark；exe/任务栏图标、窗口图标与标题栏 mark、Assets 统一更新。
3. 免安装 Python：发布包内置 Python 3.12.10 embeddable 运行时与后端源码；`Diskinfer.exe` 启动时自动拉起本地后端（默认 `127.0.0.1:8765`），若端口已有运行中的后端则直接复用；关闭窗口/退出时清理子进程。
4. 发布包自包含 .NET 8 与 Windows App SDK 运行时，无需另装 .NET 或 Python；Windows 10 1809+ / Windows 11 x64 解压即用。
5. 聊天页：SSE 流式输出（正文、思考过程、错误）、消息气泡、停止/清空、温度/Top P/Top K/最大生成/系统提示词、Ctrl+Enter 发送、窗口内历史；修复温度与 Top P 数字显示（0.6999999881→0.70/0.95）。
6. 模型页：列表、搜索、导入 GGUF、扫描、打开目录、设为当前、加载、移除、详情（路径、架构、层数、上下文、tensors）。
7. 远程共享页：添加模型、共享设置、开始/停止共享、拆分 GGUF、移除、Android 连接信息与二维码显示；远程共享监听 0.0.0.0，Web 备用界面仍只监听 127.0.0.1。
8. PC→Android 远程连接能力（1.2.x 期间加入，1.3.0 保留并接入 WinUI）：新增 `app/remote.py`、`app/gguf_split.py`、`app/qrcodegen.py`；提供 200/206/416 Range 服务，支持 `bytes=start-end`、`start-`、`-suffix`、Bearer 与查询参数 Token、模型清单、二维码、可选单文件拆分为 llama.cpp 分片；Android 端可“从 DiscInfer 桌面端获取”并按 Range 边下边跑。
9. 远程传输优化（Android 代理侧配合，桌面端服务支持 HTTP/1.1 keep-alive 空闲 180 s）：Android 按分片维护上游连接池、引擎 socket 复用、大请求 4 路并行；0.8B 远程预填充约 50 s/token→约 4 s/token，Qwen4 35B（27.68 GB）桌面共享从流式加载到引擎就绪约 15 秒内。
10. 集群页：主/副角色、组名、控制端口、主设备 IP/配对码、发现设备、停止组网、在线设备、分层计划、协同推理总层数/分界、PLE 开关、开始/停止、完整模型或按层分片分发、进度与状态。
11. Windows 端新增 PLE 词表多设备拆分：主设备在集群页勾选“PLE 词表拆分到多设备”后，Qwen4 35B 的 10.9 GB PLE（per-layer token embedding）表按行均分到 2–8 台设备；每台本地只保留稀疏 slice，缺失行通过局域网行服务实时读取。
12. PLE 实现：新增 `app/ple_split.py`（GGUF PLE 张量定位、行区间规划、NTFS 稀疏文件 `FSCTL_SET_SPARSE`、环境变量契约）；主设备按设备数等分并在本地创建稀疏 slice，通过现有 HORNSHARD2 通道把 `ple-slice-<i>-of-N.gguf` 推送到副设备，副设备落盘后带 PLE 环境变量启动 worker。
13. PLE 环境变量契约：`LLAMA_DISK_PLE_SPLIT`、`LLAMA_DISK_PLE_SERVE`、`LLAMA_DISK_PLE_SERVERS`、`LLAMA_DISK_PLE_LOCAL_ROWS`、`LLAMA_DISK_EXTRA_SHARDS`、`LLAMA_MODEL_EXPLICIT_SPLITS=1`；各设备 PLE 行服务端口为 `39800 + index`，列表使用本机局域网 IPv4，本机项写 `i@self`。
14. 集群 worker 新增 `enginePort`：副设备加入时上报独立空闲端口，主设备启动 worker 引擎时按 peer 下发该端口并把 `nextPort` 指向下一台；Android 未声明该字段时回退旧行为；同一台 Windows 可同时运行主/副两个引擎进程，避免与控制端口冲突。
15. Windows 引擎 1.3.0：静态 PLE 版 `llama-diskui.exe`（发布包内 `engine\disktui.exe`，5,620,736 B），与 Android 共用同一磁盘流式引擎与集群协议；`src/llama.cpp-fork` 同步到 1.2.0/1.3.0 版本（含 PLE 行服务、Qwen4 35B/qwen4exp、远程模型多文件流式、热专家/固定权重缓存、Windows 引擎适配等 14 个源码文件更新）。
16. 后端管理页（新增）：显示后端健康状态、Python 版本/PID/平台、HTTP/Web 地址、启动时间、进程归属、配置/日志/引擎/端口、引擎与 Worker 状态；支持健康检查、一键重启后端（重建 HTTP 客户端并恢复轮询）、打开配置/日志目录、复制 API 地址、打开 Web 备用界面、查看最近 400 行后端输出。
17. 日志页：轮询、自动滚动、刷新 Worker 日志、清空。
18. 设置页：模型目录、引擎路径、上下文、ubatch、线程、arena、最大生成、引擎 API 端口、系统提示词、Web/远程端口、API 启用、监听局域网、网关开关，保存与重新读取。
19. 首页显示本机系统信息（CPU、内存等）；窗口按显示器工作区约 92% 自适应并居中（修复高 DPI 下两栏过窄）；补齐远程二维码 PNG 接口与后端信息接口；修复 NumberBox 数字格式。
20. Web 备用界面保留：`launcher.py` 不带 `--no-window` 或后端管理页按钮可打开浏览器版；高级 API/网关管理仍在 Web 端，未全部做进 WinUI。
21. 打包：自包含便携 ZIP（WinUI 3 自包含输出、.NET 8/Windows App SDK、Python 3.12.10、app/web/lang/launcher 与静态 PLE 引擎 1.3.0），解压即用；首次运行生成 `config.json` 与 `logs/`；远程共享/集群首次需允许专用网络防火墙；不提供安装器与自动更新。
22. 验证：宿主机内置 PLE 引擎基线 vs 拆分输出逐字节一致；断网/负向请求明确 500 不静默读错；合成 PLE 模型 slice 创建、传输、行字节、环境变量与端口分离通过；主/副双后端进程联调生成证据；打包版 WinUI 完成端到端验证（启动、加载模型、聊天、后端重启等）；真实双机 27 GB Qwen4 PLE 端到端尚未实测。
23. 源码同步：Windows 1.3.0 源码位于本仓库 `windows/`（WinUI 3、Python 后端、引擎、文档），引擎源码位于 `src/llama.cpp-fork/`（与 Android 1.2.0/1.3.0 同源）；Linux 源码与既有发布保持不变，本次未发布新的 Linux 包。
24. 发布文件：`diskinfer-windows-1.3.0-win-x64.zip`（84,698,394 B，SHA256 `06E0A86DCFB906A23B028932CF53B68018772338610617FF53ED6181D35727B5`；与 ModelScope 的 `Diskinfer-Windows-1.3.0.zip` 为同一文件，仅按本仓库命名规范改名）；`SHA256SUMS-1.3.0-desktop.txt`。本次未修改本仓库 README；Android 1.2.1 版本仍在 `Horn-Studio/diskinfer-android` 单独发布。
