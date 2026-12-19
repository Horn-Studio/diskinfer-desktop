# New API gateway

官方 New API（AGPL-3.0）作为本机 API 网关：
<https://github.com/QuantumNous/new-api>

本目录需要名为 `new-api.exe` 的官方 Windows x64 二进制。由于发布包约 57–145 MB，
仓库不直接放入二进制；首次使用可运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\download-newapi.ps1
```

或从 GitHub Releases 下载后放到本目录。`data/` 是 SQLite 与运行数据目录，已被
`.gitignore` 忽略。Horn 的 API 页通过 New API 管理 API 创建渠道和 Token，
不开放 New API 自带网页。
