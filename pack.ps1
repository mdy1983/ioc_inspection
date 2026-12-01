# 将 ioc_inspection 工程打包为可传输到 Linux 构建机的 zip
# 用法: powershell -ExecutionPolicy Bypass -File pack.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path   # ioc_inspection 根目录
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$out = Join-Path $root "..\ioc_inspection_buildkit.zip"

# Staging：拷贝需要的文件（排除构建产物/状态/日志）
$stage = Join-Path $env:TEMP "ioc_buildkit_stage"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Path $stage | Out-Null

robocopy $root $stage /E /XD BAK build dist logs report __pycache__ .venv venv .git `
  /XF *.pyc *.pyd *_state.json *.tar *.tar.gz /NFL /NDL /NJH /NP | Out-Null

# 统一 build.sh 为 LF 行尾（Linux bash 要求）
$sh = Join-Path $stage "deploy\ioc_inspection\build.sh"
if (Test-Path $sh) {
  $content = [IO.File]::ReadAllText($sh) -replace "`r`n", "`n"
  [IO.File]::WriteAllText($sh, $content, (New-Object System.Text.UTF8Encoding($false)))
}

# 压缩
if (Test-Path $out) { Remove-Item $out -Force }
Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $out
Remove-Item $stage -Recurse -Force

Write-Host ""
Write-Host "打包完成: $((Resolve-Path $out).Path)"
Write-Host "大小: $([math]::Round((Get-Item $out).Length / 1MB, 2)) MB"
