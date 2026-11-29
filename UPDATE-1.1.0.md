**1.1.0版本已发布！本次是Windows端的首次Studio化更新：**

🌟从TUI走向AI Studio！新增Windows Studio：Material 3界面 + PySide6 WebEngine桌面壳 + Python标准库HTTP/SSE后端，模型 / 对话 / 集群 / API / 模型市场 / 终端 / 设置七个页面，深浅色与主色跟随Windows强调色，界面语言简体中文 / English / 繁體中文。
🌟统一新TUI！三端（Android / Windows / Linux）共用同一套`examples/diskui`：模型选择 → 设置页 → 运行页，另加同进程`/v1` API；`disktui.exe`仍是一个静态单文件exe。
🌟极限小arena！arena小于最大张量时自动进入tiny分块模式，按行分块 / 行窗口读取，下限压到8 MiB；配合Prefill批量与常驻/峰值RAM预估，小内存机器也能把大模型跑起来。
🌟MoE专家级快速路径！`MUL_MAT_ID`只读取router选中的专家切片，不再整张`ffn_*_exps`换入；开启时自动禁用预读线程。
🌟跨平台集群！Windows与Android可任意主从搭配：UDP 3249自动发现、TCP 3249控制面、TCP 3250数据面，完整模型走`HORNFILE2`、按层分片走`HORNSHARD2`，均带SHA-256校验；主设备保留最后3层与采样，其余按内存 / 核心 / 负载加权拆分。
🌟内嵌New API网关！可选开关，v0.9.10，渠道（OpenAI / Anthropic / Azure / Gemini / Ollama / 自定义）、Token额度与白名单、限流与自用模式，`/v1`由本地引擎与上游渠道统一反代；不暴露New API自带的网页控制台。
🌟模型市场！ModelScope / HuggingFace / HF镜像三源搜索，量化标签筛选，断点续传与SHA校验，下载直接落到当前模型目录。
🌟源码同步到llama.cpp master `16f090f`（CMake `1.1.0-dev`）；本轮只发布Windows包，`linux/`源码保留但**不提供Linux发布产物**。
