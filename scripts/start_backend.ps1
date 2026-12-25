[CmdletBinding()]
param(
    [switch]$NoBrowser,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$entry = Join-Path $projectRoot 'backend\run_server.py'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw '未找到 .venv。请先运行: powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1'
}
if (-not (Test-Path -LiteralPath $entry)) {
    throw "未找到后端入口文件：$entry"
}

if ($CheckOnly) {
    Write-Host "后端启动检查通过：$entry" -ForegroundColor Green
    return
}

Set-Location -LiteralPath $projectRoot
$previousNoBrowser = $env:CMM_NO_BROWSER
if ($NoBrowser) {
    $env:CMM_NO_BROWSER = '1'
}

$exitCode = 0
try {
    Write-Host '启动后端 http://127.0.0.1:8765/ ...' -ForegroundColor Cyan
    & $venvPython $entry
    if ($null -ne $LASTEXITCODE) {
        $exitCode = $LASTEXITCODE
    }
}
finally {
    if ($null -eq $previousNoBrowser) {
        Remove-Item Env:CMM_NO_BROWSER -ErrorAction SilentlyContinue
    } else {
        $env:CMM_NO_BROWSER = $previousNoBrowser
    }
}

if ($exitCode -ne 0) {
    throw "后端进程异常退出（退出码 $exitCode）。请查看上方错误信息后重试。"
}
