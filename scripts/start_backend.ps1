$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    throw '未找到 .venv。请先运行: powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1'
}
Set-Location -LiteralPath $projectRoot
Write-Host '启动后端 http://127.0.0.1:8765/ ...' -ForegroundColor Cyan
& $venvPython (Join-Path $projectRoot 'backend\run_server.py')
