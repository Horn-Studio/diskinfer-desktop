$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $dir "new-api.exe"
$tag = "v0.9.10"
$asset = "new-api-v0.9.10.exe"
$url = "https://gh-proxy.com/https://github.com/QuantumNous/new-api/releases/download/$tag/$asset"
Write-Host "Downloading $asset -> $exe"
& curl.exe -L --fail --retry 10 --retry-delay 3 --continue-at - -o $exe $url
if (-not (Test-Path $exe)) { throw "download failed" }
Get-Item $exe | Format-List Name,Length,LastWriteTime
