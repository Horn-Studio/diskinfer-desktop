# 远程连接（Windows 桌面端 → Android 局域网 Range 流式加载）

本文档描述 diskinfer Windows 桌面端新增的「远程连接」能力：把 PC 上的 GGUF
模型（含 llama.cpp 多分片 GGUF）通过局域网 HTTP Range 流式提供给 Android App，
替代原先 Android 端“网络流式下载模型 / 远程挂载”的逻辑。

桌面端实现位于 `F:\Diskinfer\windows-app`，未修改 Android 仓库。
协议只依赖 Python 标准库，没有新增第三方依赖。

![远程连接页](windows-remote.png)

![分片 URL 与传输入口](windows-remote-shards.png)

---

## 1. 改动文件

| 文件 | 说明 |
|---|---|
| `app/remote.py`（新增） | 远程共享管理器、0.0.0.0 Range HTTP 服务、清单/鉴权/Range/二维码、拆片任务 |
| `app/gguf_split.py`（新增） | 单文件 GGUF → llama.cpp split GGUF 安全拆分器（`split.no` / `split.count` / `split.tensors.count`） |
| `app/qrcodegen.py`（新增，vendored） | 纯 Python 二维码生成（Project Nayuki, MIT，原样保留许可头） |
| `app/server.py` | 注册 `/api/remote/*` 控制面与 manifest/Range 本地路由；`App.state()` 增加 `remote` 快照；退出时停止远程服务 |
| `app/config.py`、`config.example.json` | 新增默认配置 `remote_share` / `remote_port` / `remote_token` |
| `launcher.py` | 退出（窗口关闭 / `--no-window` / 浏览器模式）时停止远程 Range 服务 |
| `web/index.html` | 侧栏新增「远程连接」页面与入口 |
| `web/app.js` | 远程连接页渲染、开始/停止/拆片/选择文件/复制地址/二维码/自动轮询 |
| `web/custom.css` | 远程连接页样式（沿用现有 MD3 组件与变量） |
| `web/lang/en.json`、`web/lang/zh-TW.json` | 新增页面翻译条目 |
| `docs/windows-remote.png`、`docs/windows-remote-shards.png` | 页面截图 |
| `README.md` | 功能表与页面列表更新 |

> 旧逻辑排查：`F:\Diskinfer\windows-app` 里原本**没有**网络流式下载/远程模型的
> 服务端代码（全仓检索不到 `/api/remote` 或旧远程接口）。旧的“网络流式下载模型”
> 只存在于 Android 端（`RemoteModelManager.mount()`：下载 manifest + 稀疏文件 +
> 本机 Range 代理）。本次只新增桌面端能力，Android 端按下面协议替换即可。
> 本仓库没有修改 `H:\Diskinfer-Release-20261128\diskinfer-android`。

---

## 2. 启动与使用

```powershell
cd F:\Diskinfer\windows-app
python launcher.py --no-window --port 8790
# 浏览器打开 http://127.0.0.1:8790 ，左侧点「远程连接」
```

或直接 `start.cmd`（桌面窗口）。页面流程：

1. 「选择 GGUF 文件」——在 **PC 上**弹出服务端 tkinter 文件选择框（可多选）；
   也可以「手动输入路径」。选择分片模型时选第一片
   `...-00001-of-000NN.gguf`，同目录其余分片会自动按文件名收齐。
   （浏览器拖拽只能拿到文件名/大小，无法得到本地路径，页面会提示改用文件选择框。）
2. 列表里显示模型名 / 架构 / 大小 / 分片数 / 状态；可「开始」「停止」「拆片」「移除」。
3. 可选填「服务端口」（默认 8765）与「访问 Token」。
4. 开始后右栏显示：
   - `http://<LAN IP>:<port>`（可复制、可选二维码）
   - Manifest 地址
   - 每个分片的 Range URL，可单独/全部复制
   - 手机端操作提示（Android：模型 → 添加模型 → 从 DiscInfer 桌面端获取 → 填 IP 自动扫描）

页面固定提示：

- 手机与 PC 必须连同一 Wi-Fi / 局域网；访客 Wi-Fi 的客户端隔离会阻断。
- 首次启动时 Windows 防火墙会弹窗，请允许「专用网络」，或手动放行实际显示端口（TCP）。
- Android 端在「添加模型 → 从 DiscInfer 桌面端获取」里填 PC 的 IP 后自动扫描。

### 端口规则

- `start` 的 `port` 省略或为 0 时：使用上次端口/配置 `remote_port`（默认 8765）。
- 端口被占用、或与桌面 Web UI 端口相同：自动在 `port..port+19` 内顺延，
  返回实际端口，并带 `port_fallback: true`。**Android 必须使用响应里的 `port` 字段。**
- 远程监听绑定 `0.0.0.0`（仅远程协议），Web UI 仍只绑定 `127.0.0.1`。

---

## 3. HTTP 协议（Android 对接规范，字段名固定）

Base：`http://<PC-LAN-IP>:<实际端口>`。启用 Token 时，除 `GET /health` 外所有接口
都要求 `Authorization: Bearer <token>` 或 `?token=<token>`。

### 3.1 `GET /api/remote/models` — 已加入远程共享的模型

```json
{
  "ok": true,
  "models": [
    {
      "id": "0af6aabd91e34577bafdb7325c6371f3",
      "name": "Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf",
      "display_name": "Qwen3.5-0.8B (split)",
      "arch": "qwen35",
      "size": 10947328,
      "shard_count": 5,
      "shards": [
        {"index": 0, "name": "Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf", "size": 10947328},
        {"index": 1, "name": "Qwen3.5-0.8B-Q4_K_M-00002-of-00005.gguf", "size": 219532032}
      ],
      "state": "serving",
      "token": "demo123"
    }
  ]
}
```

- `name`：第一分片的文件名；`size`：第一分片大小；`token` 仅在启用时出现。
- `state`：`idle` | `serving`（同一时间最多一个模型处于 `serving`）。
- 额外字段 `path` / `total_size` / `missing` 供本机 UI 使用，Android 可忽略。

### 3.2 `POST /api/remote/add` — 加入共享列表

单个：

```json
{"path": "D:\\models\\xxx.gguf"}
```

批量：

```json
{"paths": ["D:\\models\\a.gguf", "D:\\models\\b-00001-of-00003.gguf"]}
```

校验：文件存在、后缀 `.gguf`、文件头 4 字节 `GGUF`、`general.architecture` 存在；
分片文件名匹配 `-00001-of-000NN.gguf` 时自动收齐同目录全部分片（缺片报错）。
重复添加同一模型幂等，返回已有 id。

单个响应：`{"ok": true, "id": "...", "model": {...}}`
批量响应：`{"ok": true, "ids": [...], "models": [...], "added": N, "errors": [{"path": "...", "error": "..."}]}`
全部失败时 HTTP 400 + `{"ok": false, "error": "..."}`。

### 3.3 `POST /api/remote/split` — 可选拆片

```json
{"id": "...", "shard_mb": 2048, "out_dir": "D:\\models\\qwen-split"}
```

- 只接受**单文件** GGUF（已是多分片的模型返回 400，提示无需拆分）。
- 输出目录必须为空或不存在；不修改原文件；`shard_mb` 为每个分片的目标数据大小。
- 生成 llama.cpp 兼容 split GGUF：每个分片都带完整元数据 + `split.no`(u16) /
  `split.count`(u16) / `split.tensors.count`(i32)，张量按原顺序重排、保持源 alignment。
- 写入后会逐分片重新解析校验布局与抽样张量数据；任何失败都会删除残留文件
  （不会留下坏 GGUF）。成功后自动把第一分片加入共享列表。
- 示例响应：

```json
{
  "ok": true,
  "source": "D:\\models\\xxx.gguf",
  "out_dir": "D:\\models\\qwen-split",
  "files": ["D:\\models\\qwen-split\\xxx-00001-of-00005.gguf", "..."],
  "shard_count": 5,
  "tensor_count": 320,
  "total_bytes": 521555200,
  "elapsed": 8.234,
  "id": "0af6aabd91e34577bafdb7325c6371f3",
  "model": {"id": "...", "shard_count": 5, "...": "..."}
}
```

UI 在拆分期间会显示进度（`/api/state` 的 `remote.split.progress`）。
27GB 模型拆到 2GB 分片约需数分钟，页面提示“大模型可能需要数分钟”。

### 3.4 `POST /api/remote/start` — 启动 0.0.0.0 Range 服务

```json
{"id": "...", "port": 8765, "token": "optional"}
```

`port` 与 `token` 均可省略。响应：

```json
{
  "ok": true,
  "port": 8765,
  "requested_port": 8765,
  "port_fallback": false,
  "token": "",
  "lan_ips": ["192.168.1.10", "172.31.16.1"],
  "base_url": "http://192.168.1.10:8765",
  "model_id": "0af6aabd91e34577bafdb7325c6371f3",
  "arch": "qwen35",
  "display_name": "Qwen3.5-0.8B (split)",
  "shard_count": 5,
  "manifest_url": "http://192.168.1.10:8765/api/remote/manifest/<id>"
}
```

- `lan_ips`：默认路由网卡排第一，其余按 192.168 优先；多网卡（WSL/虚拟机）时
  Android 应选与手机同网段的 IP。
- 启动另一个模型会先停止当前服务。

### 3.5 `GET /api/remote/manifest/<id>` — Android 使用的清单

公开接口；若启动时设置了 token，则要求 header 或 `?token=`（否则 401）。

```json
{
  "schema": 1,
  "id": "0af6aabd91e34577bafdb7325c6371f3",
  "model": "Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf",
  "display_name": "Qwen3.5-0.8B (split)",
  "arch": "qwen35",
  "size": 10947328,
  "total_size": 576289920,
  "header_bytes": 10947328,
  "shard_bytes": 33554432,
  "shards": [
    {"index": 0, "name": "Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf", "size": 10947328,
     "url": "http://192.168.1.10:8765/api/remote/model/<id>/0",
     "range_url": "http://192.168.1.10:8765/api/remote/model/<id>/0"}
  ],
  "token_required": false
}
```

字段语义：

- `size`＝第一分片大小（Android 用它作为“主文件”长度）；`total_size`＝全部分片之和。
- `header_bytes`＝`min(32 MiB, 第一分片大小)`：建议每个分片预取的头部窗口大小。
  真实模型第一分片通常远大于 32 MiB，此时固定为 32 MiB。
- `shard_bytes`＝32 MiB，Range 读取分块建议值。
- `url` 与 `range_url` 相同：清单是通过哪个 IP 请求的，就用哪个 `Host` 生成绝对 URL，
  所以多网卡时不会出现“清单能开、分片 URL 指向别的网段”的问题。
- `token_required` 为额外提示字段，Android 可忽略。

未启动共享时返回 409 `{"ok": false, "error": "该模型尚未开始远程共享..."}`。

### 3.6 `GET|HEAD /api/remote/model/<id>/<shardIndex>` — Range 文件流

- 完整读取：`200`，带 `Content-Length` / `Accept-Ranges: bytes` / `ETag` /
  `Last-Modified` / `Content-Disposition`。
- 单段 Range：`206` + `Content-Range: bytes a-b/total`；
  支持 `bytes=START-END`、`bytes=START-`、`bytes=-SUFFIX`。
- 不可满足范围或**多段 Range**：`416` + `Content-Range: bytes */total`。
- 非法/未知单位 Range 头：按 RFC 忽略，返回 `200` 全文件。
- `HEAD` 返回与 GET 相同的头（含 206 时的 Content-Range），无 body。
- 分片索引越界：404；模型未启动：409；token 错误/缺失：401。
- 实现：每个请求独立文件句柄，`pread`（Windows 上用 `lseek+read` 等价实现，因为
  CPython 3.13 的 Windows 版没有 `os.pread`）以 1 MiB 块顺序输出，常数内存、
  支持并发；客户端断开只回收该请求线程。
- 只读；URL 中不含文件路径，分片索引是整数，无法路径穿越。

### 3.7 `POST /api/remote/stop`、`GET /api/remote/status/<id>`

```json
POST /api/remote/stop  {"id": "..."}      → {"ok": true, "stopped": true, "id": "..."}
POST /api/remote/stop  {}                 → 停止当前服务（幂等）
GET  /api/remote/status/<id>              → {"ok": true, "status": {state, port, base_url, token, urls...}}
```

### 3.8 其它接口

| 方法/路径 | 说明 |
|---|---|
| `GET /health`（LAN，公开） | `{"ok":true,"service":"diskinfer-desktop-remote","http_range":true,"serving":true,"model_id":...,"arch":...,"token_required":...,"manifest_url":...}`；Android 扫描端口可先探测这里 |
| `GET /api/remote/ping`（LAN，公开） | 轻量探测 |
| `GET /api/remote/qr?data=<text>`（本机 UI） | 返回 SVG 二维码（纯 Python 生成，内容上限 512 字符） |
| `POST /api/remote/pick-file`（本机 UI） | 在 PC 上弹出系统文件选择框，返回 `{"ok":true,"paths":[...]}`；取消返回空数组 |
| `POST /api/remote/remove`（本机 UI） | 从共享列表移除（不删文件） |

错误统一返回 `{"ok": false, "error": "..."}`，HTTP 状态码为 400/401/404/409/410/500 等。

---

## 4. 自测记录

测试机：Windows 10 + Python 3.13.15，测试使用隔离配置
`HORN_STUDIO_CONFIG=logs\remote-test\final-config.json`，避免污染正式 `config.json`。

### 4.1 启动

```powershell
cd F:\Diskinfer\windows-app
python launcher.py --no-window --port 8790
```

输出：

```text
================================================================
diskinfer · Windows Web UI
界面地址: http://127.0.0.1:8790/
这个终端窗口用于监控日志；关闭窗口会停止服务。
================================================================
```

### 4.2 测试用 GGUF

用脚本生成 2 个“头部合法 + 若干 MB 随机张量数据”的 GGUF 和一对 `-00001-of-00002`
分片（脚本见 `logs/remote-test/make_fixture.py`，日志目录已 git-ignore）：

```text
tiny-single.gguf                     4,064,544 B（8 个 F32 张量）
tiny-2shard-00001-of-00002.gguf         16,576 B
tiny-2shard-00002-of-00002.gguf         49,440 B
not-gguf.gguf                             4,096 B（负例）
```

真实模型用本机已有 `F:\Diskinfer\models\qwen35-dense\Qwen3.5-0.8B-Q4_K_M.gguf`（532 MB）。

### 4.3 协议自测结果：51/51 通过

覆盖项（全部 `PASS`）：

- 添加：单文件、分片自动收齐、重复添加幂等、路径不存在 400、非 GGUF 400、批量部分失败。
- 启动：返回字段完整、LAN IP 排序、Model id/arch、5 秒内就绪。
- 清单：`schema/id/model/display_name/arch/size/total_size/header_bytes/shard_bytes/shards`、
  URL 绝对且带索引、Host 推导域名。
- Range：200 全文件逐字节一致；`bytes=0-99`、`bytes=100-`、`bytes=-100`、单字节范围
  均 206 + 正确 `Content-Range`/长度；越界 416；多段 416；非法 Range 忽略返回 200；
  HEAD 200/206 无 body；错误分片 404。
- Token：开启后 LAN `/api/remote/models`、manifest、model 无 token 均 401；
  `Authorization: Bearer` 与 `?token=` 均可用。
- 端口：请求 8790（被 Web UI 占用）自动顺延，`port_fallback: true`。
- 拆片：4 分片输出、自动登记、原文件不变、非空输出目录拒绝、拆片模型可继续 start/manifest/Range。
- 真实 532 MB 模型：manifest `header_bytes=33554432`、`total_size=532517120`；首/头部窗口/末尾 Range 均为 206。
- 停止：停止成功、空闲时停止幂等、全部 idle、未知 id start 404。

### 4.4 curl 实测

```powershell
# 1) 加入共享（第一分片路径即可自动收齐 2 个分片）
curl.exe -s -X POST http://127.0.0.1:8790/api/remote/add ^
  -H "Content-Type: application/json" ^
  --data-binary "{\"path\":\"F:\\\\Diskinfer\\\\windows-app\\\\logs\\\\remote-test\\\\tiny-2shard-00001-of-00002.gguf\"}"
# {"ok":true,"id":"ceef4...","model":{...,"shard_count":2,...}}

# 2) 启动 Range 服务（0.0.0.0:8765，带 token）
curl.exe -s -X POST http://127.0.0.1:8790/api/remote/start ^
  -H "Content-Type: application/json" ^
  --data-binary "{\"id\":\"ceef4e9933d6469db5432a9a7da6e436\",\"port\":8765,\"token\":\"demo123\"}"
# {"ok":true,"port":8765,"token":"demo123","lan_ips":["192.168.1.10","172.31.16.1"],
#  "base_url":"http://192.168.1.10:8765","model_id":"ceef4...","arch":"qwen35",...}

# 3) 清单（不带 token → 401；带 ?token= → 200）
curl.exe -s -o NUL -w "HTTP %{http_code}\n" ^
  http://127.0.0.1:8765/api/remote/manifest/ceef4e9933d6469db5432a9a7da6e436
# HTTP 401
curl.exe -s "http://127.0.0.1:8765/api/remote/manifest/ceef4e9933d6469db5432a9a7da6e436?token=demo123"

# 4) Range 206
curl.exe -s -D - -o NUL -H "Range: bytes=0-15" ^
  "http://127.0.0.1:8765/api/remote/model/ceef4e9933d6469db5432a9a7da6e436/0?token=demo123"
# HTTP/1.1 206 Partial Content
# Content-Range: bytes 0-15/16576
# Content-Length: 16
# Accept-Ranges: bytes

# 5) 416
curl.exe -s -D - -o NUL -H "Range: bytes=999999-" ^
  "http://127.0.0.1:8765/api/remote/model/ceef4e9933d6469db5432a9a7da6e436/0?token=demo123"
# HTTP/1.1 416 Range Not Satisfiable
# Content-Range: bytes */16576

# 6) HEAD
curl.exe -s -I -H "Authorization: Bearer demo123" ^
  http://127.0.0.1:8765/api/remote/model/ceef4e9933d6469db5432a9a7da6e436/1
# HTTP/1.1 200 OK / Content-Length: 49440 / Accept-Ranges: bytes

# 7) 停止
curl.exe -s -X POST http://127.0.0.1:8790/api/remote/stop ^
  -H "Content-Type: application/json" --data-binary "{}"
# {"ok":true,"stopped":true,"id":"ceef4..."}
```

### 4.5 并发与完整性

- 8 个线程并发对 49,440 B 分片各取 1/8 段（`bytes=a-b`），拼接结果
  SHA-256 与本地文件一致；8 个并发完整 GET 全部 200 且长度一致。
- 532,517,120 B 真实模型通过远程 URL 完整下载：
  `sha256(src) == sha256(downloaded)`，下载 532,517,120 B；
  期间服务进程 WorkingSet 采样 13 次，最低 32.5 MB / 最高 34.6 MB（常数内存）。

### 4.6 拆片正确性（真实引擎验证）

把 532 MB 的 `Qwen3.5-0.8B-Q4_K_M.gguf` 用 `/api/remote/split`
（`shard_mb=128`）拆成 5 片（每片都是完整 GGUF）：

```json
{"ok": true, "shard_count": 5, "tensor_count": 320,
 "total_bytes": 521555200, "elapsed": 8.234,
 "files": ["...-00001-of-00005.gguf", "...-00005-of-00005.gguf"]}
```

用本机 diskinfer 引擎直接加载第一片（它会自动按文件名找到其余 4 片）：

```powershell
F:\Diskinfer\windows-app\engine\disktui.exe --api-only ^
  -m "...\Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf" ^
  -c 512 -ub 64 -t 4 --host 127.0.0.1 --port 18124
```

```text
[load] 加载 ...\Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf
[load] 模型就绪，用时 0.9s：qwen35 0.8B Q4_K - Medium
[load] 训练上下文 262144  层数 24  词表 248320  内存池 2.00 GiB ...
GET /health → {"busy":false,"model":"Qwen3.5-0.8B-Q4_K_M-00001-of-00005.gguf","port":18124,"status":"ok"}
```

即：拆片输出被 llama.cpp / diskinfer 原生加载器接受，不是“坏 GGUF”。

### 4.7 其它验证

- 二维码：页面二维码截图用 zxing-cpp 解码，结果为 `http://192.168.1.10:8765`。
- 非 ASCII 文件名：`中文 模型-00001-of-00001.gguf` 的 206 响应头正常输出
  `Content-Disposition: attachment; filename="?? ..."; filename*=UTF-8''...`，未崩溃。
- 前端：Qt WebEngine 加载页面无 JS console 报错；脚本点击「开始」后
  `/api/state.remote.active` 出现、停止按钮出现，点击「停止」后 active 为空；
  脚本点击「拆片」（prompt 自动填 1 MB/默认目录）后生成 4 分片并自动登记。

---

## 5. 已知限制 / 注意事项

1. **一次只共享一个模型**：`start` 新模型会停止旧模型；Android 端扫描到的是当前服务。
2. **端口**：默认 8765；若与 Web UI 端口或其它程序冲突会自动顺延，Android 必须
   以 `start` 响应/`/health` 返回的端口为准，不要写死 8765。
3. **拆片是“单文件 → 多分片”**：已经是多分片的 GGUF 无需也不能再拆；拆片会复制
   一份数据（约等于模型大小），需要目标磁盘有足够空间；27GB 模型建议 `shard_mb`
   取 2048（约 14 片）或更大，耗时数分钟。
4. **分片头部体积**：拆片器在**每个**分片里保留完整 GGUF 元数据（便于 Android
   对每个分片预取 header），因此 `total_size` 会略大于原文件（本例 550 MiB vs 508 MiB）。
   如果不希望重复元数据，可用官方 `llama-gguf-split` 预拆分后直接添加第一片。
5. **平台差异**：Windows 的 CPython 没有 `os.pread`，代码自动退化为“每请求独立
   文件句柄 + lseek/read”，语义与常数内存特性相同。
6. **防火墙**：远程服务监听 `0.0.0.0`，首次需要放行防火墙；本测试机从本机经
   `192.168.1.10:8765` 访问通过，但“跨真机手机访问”需在实际局域网放行后验证。
7. **Android 端尚未对接**：桌面端协议已按需求实现并实测；Android 仓库未修改，
   需要按第 3 节协议替换旧的 `RemoteModelManager.mount` 流程。清单/分片 URL
   字段名与示例一致，额外字段仅为兼容提示，可忽略。
8. **Token 明文传输**：局域网 HTTP 无 TLS，Token 仅用于防止误连，不提供加密；
   不要把端口暴露到公网。
9. **文件生命周期**：共享期间移动/删除模型文件会导致对应请求 410/失败；
   页面会标记“文件不可用”。
10. **拆片自动登记失败**时（极少数权限/路径问题），拆分文件本身仍然有效，
    响应会返回 `model: null` + `warnings`，可手动把第一片加入列表。
