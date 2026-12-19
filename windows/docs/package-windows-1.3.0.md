# Windows 1.3.0 打包步骤（可重复）

前置：`C:\Users\Horn.Studio\.dotnet\dotnet.exe`（.NET 8 SDK 8.0.428）、Node 无要求、NuGet 网络可用。

```powershell
$dotnet = "C:\Users\Horn.Studio\.dotnet\dotnet.exe"
$app    = "F:\Diskinfer\windows-app"
$stage  = "F:\Diskinfer\releases\winui-1.3.0-stage"
if (Test-Path $stage) { Remove-Item -Recurse -Force $stage }

# 1. WinUI 3 自包含输出（含 .NET 8 + Windows App SDK 1.7）
Set-Location "$app\winui"
& $dotnet publish -c Release -r win-x64 --self-contained true -o $stage

# 2. Python 后端 + Web 资源 + 引擎
Copy-Item "$app\launcher.py","$app\config.example.json" $stage -Force
Copy-Item "$app\app","$app\web","$app\lang" $stage -Recurse -Force
New-Item -ItemType Directory -Force "$stage\engine" | Out-Null
Copy-Item "$app\engine\disktui.exe" "$stage\engine\disktui.exe" -Force

# 3. 内置 Python 3.12 embeddable（约 11 MB）
$pyZip = "$env:TEMP\python-3.12.10-embed-amd64.zip"
if (!(Test-Path $pyZip)) {
  Invoke-WebRequest "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip" -OutFile $pyZip
}
New-Item -ItemType Directory -Force "$stage\runtime\python" | Out-Null
Expand-Archive $pyZip -DestinationPath "$stage\runtime\python" -Force

# 4. 让 embeddable Python 找到后端包：把 stage 根目录加入 ._pth
$pth = Get-ChildItem "$stage\runtime\python" -Filter "*._pth" | Select-Object -First 1
$lines = Get-Content $pth.FullName
if ($lines -notcontains "..\..") { $lines += "..\.."; Set-Content $pth.FullName $lines -Encoding ascii }

# 5. 干净化（不要带本机 config/logs）
Remove-Item "$stage\config.json","$stage\logs" -Force -ErrorAction SilentlyContinue
Get-ChildItem $stage -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# 6. 首次使用说明
@"
Diskinfer 1.3.0 · Windows（WinUI 3）
启动：双击 Diskinfer.exe。自带 Python 与 .NET 运行时，无需安装。
模型：进入「模型」页导入 GGUF，或在「设置」页修改模型目录。
"@ | Set-Content "$stage\使用说明.txt" -Encoding utf8

# 7. 压缩
$zip = "F:\Diskinfer\releases\windows-dist\Diskinfer-Windows-1.3.0.zip"
New-Item -ItemType Directory -Force (Split-Path $zip) | Out-Null
if (Test-Path $zip) { Remove-Item $zip -Force }
& "C:\Program Files\7-Zip\7z.exe" a -tzip -mx=5 $zip "$stage\*"
Get-FileHash $zip -Algorithm SHA256
```

## 产物验证

- 解压到空目录 → 双击 `Diskinfer.exe` → 首页显示“本机信息”，`http://127.0.0.1:8765/api/state` 返回 200。
- 关闭窗口后 `python.exe launcher.py` 子进程应被结束（`BackendHost.StopIfOwned`，kill entire tree）。

## 注意

- 若 8765 被占用（例如旧的 Web 后端正在运行），WinUI 会复用该后端而不是再启动一个。
- `runtime\python\python312._pth` 中的 `..\..` 是让嵌入解释器能找到 stage 根目录下的 `app` 包；漏掉会在启动遮罩显示 `ModuleNotFoundError: No module named 'app'`。
- 防火墙首次询问需允许“专用网络”，否则远程共享/集群无法被手机访问。
