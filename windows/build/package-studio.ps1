#requires -Version 5.1
<#
Builds the Windows Studio release package. This package intentionally contains
no Linux artifacts.

Layout:
  studio/                 Web UI + Python backend + engine + embedded New API
  bin/disktui.exe         native diskinfer CLI/TUI convenience copy
  src/llama.cpp-fork/     shared native source
  README.md               project README (provided by the release owner)
  LICENSE                 llama.cpp license
  VERSION.txt             package identity
  SHA256SUMS.txt          per-file checksums
#>
[CmdletBinding()]
param(
    [string]$Version = '1.1.0',
    [string]$Root = '',
    [string]$DistDir = '',
    [switch]$NoZip,
    [switch]$KeepStage
)

$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
if (-not $Root) {
    $windowsRoot = Split-Path -Parent $here
    if (Test-Path -LiteralPath (Join-Path $windowsRoot 'studio')) {
        $Root = Split-Path -Parent $windowsRoot
    } else {
        $Root = $windowsRoot
    }
}
if (-not $DistDir) { $DistDir = Join-Path $Root 'dist' }
$studio = Join-Path $Root 'windows\studio'
$srcTree = Join-Path $Root 'src\llama.cpp-fork'
$pkgName = "diskinfer-windows-$Version-win-x64"
$stage = Join-Path $Root 'build\pkg-stage-studio'
$distStage = Join-Path $DistDir $pkgName

function Fail([string]$Message) { Write-Host "ERROR: $Message" -ForegroundColor Red; exit 1 }
function Copy-Tree([string]$Source, [string]$Dest, [string[]]$ExcludeDirs, [string[]]$ExcludeFiles) {
    if (-not (Test-Path -LiteralPath $Source)) { Fail "missing source directory: $Source" }
    $args = @($Source, $Dest, '/E', '/NFL', '/NDL', '/NJH', '/NJS', '/NP', '/R:1', '/W:1')
    if ($ExcludeDirs.Count) { $args += '/XD'; $args += $ExcludeDirs }
    if ($ExcludeFiles.Count) { $args += '/XF'; $args += $ExcludeFiles }
    & robocopy @args | Out-Null
    if ($LASTEXITCODE -ge 8) { Fail "robocopy failed: $Source -> $Dest" }
}

foreach ($path in @(
    (Join-Path $studio 'launcher.py'),
    (Join-Path $studio 'web\index.html'),
    (Join-Path $studio 'engine\disktui.exe'),
    (Join-Path $studio 'gateway\new-api.zip'),
    (Join-Path $srcTree 'src\llama-disk.cpp'),
    (Join-Path $Root 'README.md')
)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { Fail "missing required file: $path" }
}

New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path $stage | Out-Null

Copy-Tree $studio (Join-Path $stage 'studio') @('logs', 'engine-build', '__pycache__', 'gateway\data', 'gateway\parts', 'gateway\winget') @('config.json', 'admin.json', '*.pyc', '*.pyo', '*.log', '*.tmp')
$gatewayExtract = Join-Path $stage 'gateway-extract'
Expand-Archive -LiteralPath (Join-Path $studio 'gateway\new-api.zip') -DestinationPath $gatewayExtract -Force
Copy-Item -LiteralPath (Join-Path $gatewayExtract 'new-api.exe') -Destination (Join-Path $stage 'studio\gateway\new-api.exe') -Force
Remove-Item -LiteralPath $gatewayExtract -Recurse -Force
Copy-Tree $srcTree (Join-Path $stage 'src\llama.cpp-fork') @('.git', '__pycache__') @('*.pyc', '*.pyo')
if (Test-Path -LiteralPath (Join-Path $Root 'docs')) {
    Copy-Tree (Join-Path $Root 'docs') (Join-Path $stage 'docs') @() @()
}
New-Item -ItemType Directory -Force -Path (Join-Path $stage 'bin') | Out-Null
Copy-Item -LiteralPath (Join-Path $studio 'engine\disktui.exe') -Destination (Join-Path $stage 'bin\disktui.exe') -Force
Copy-Item -LiteralPath (Join-Path $Root 'README.md') -Destination (Join-Path $stage 'README.md') -Force
$updateDoc = Join-Path $Root ("UPDATE-$Version.md")
if (Test-Path -LiteralPath $updateDoc) {
    Copy-Item -LiteralPath $updateDoc -Destination (Join-Path $stage ("UPDATE-$Version.md")) -Force
}
$license = Join-Path $srcTree 'LICENSE'
if (-not (Test-Path -LiteralPath $license)) { $license = Join-Path $Root 'LICENSE' }
if (-not (Test-Path -LiteralPath $license)) { Fail 'LICENSE not found' }
Copy-Item -LiteralPath $license -Destination (Join-Path $stage 'LICENSE') -Force

$versionText = @(
    "diskinfer-windows $Version-win-x64",
    'platform: Windows x64 only; no Linux artifacts',
    'llama.cpp: upstream master 16f090f + diskinfer disk-streaming / cluster patches',
    'studio: Python stdlib HTTP/SSE + PySide6 WebEngine + Material 3 web UI',
    'gateway: embedded New API v0.9.10',
    ("packaged: " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
) -join "`r`n"
[System.IO.File]::WriteAllText((Join-Path $stage 'VERSION.txt'), $versionText + "`r`n", (New-Object System.Text.UTF8Encoding($false)))

$stageLen = (Resolve-Path -LiteralPath $stage).Path.TrimEnd('\').Length + 1
$files = Get-ChildItem -LiteralPath $stage -Recurse -File | Where-Object { $_.Name -ne 'SHA256SUMS.txt' } | Sort-Object FullName
$lines = New-Object System.Collections.Generic.List[string]
foreach ($f in $files) {
    $rel = $f.FullName.Substring($stageLen).Replace('\', '/')
    $hash = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToUpperInvariant()
    $lines.Add(("{0}  {1}" -f $hash, $rel))
}
[System.IO.File]::WriteAllText((Join-Path $stage 'SHA256SUMS.txt'), (($lines -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))

if (-not $KeepStage) {
    if (Test-Path -LiteralPath $distStage) { Remove-Item -LiteralPath $distStage -Recurse -Force }
    Move-Item -LiteralPath $stage -Destination $distStage -Force
}
if ($NoZip) { Write-Host "package tree: $(if ($KeepStage) { $stage } else { $distStage })"; exit 0 }

$zipPath = Join-Path $DistDir "$pkgName.zip"
if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::CreateFromDirectory($(if ($KeepStage) { $stage } else { $distStage }), $zipPath, [System.IO.Compression.CompressionLevel]::Optimal, $false)
$hash = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToUpperInvariant()
[System.IO.File]::WriteAllText((Join-Path $DistDir 'SHA256SUMS.txt'), ("{0}  {1}`n" -f $hash, (Split-Path -Leaf $zipPath)), (New-Object System.Text.UTF8Encoding($false)))
Write-Host "zip: $zipPath"
Write-Host "sha256: $hash"
