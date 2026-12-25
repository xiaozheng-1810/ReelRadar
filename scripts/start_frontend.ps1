[CmdletBinding()]
param(
    [int]$Port = 0,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $projectRoot 'frontend'
$packageJson = Join-Path $frontend 'package.json'
$nodeModules = Join-Path $frontend 'node_modules'

if (-not (Test-Path -LiteralPath $packageJson)) {
    throw '未找到 frontend\package.json。请确认项目文件完整后重试。'
}
if ($Port -lt 0 -or $Port -gt 65535) {
    throw '端口必须在 1-65535 之间。'
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    throw '未找到 node，请先安装 Node.js 20+。'
}
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $npmCommand) {
    $npmCommand = Get-Command npm -ErrorAction SilentlyContinue
}
if (-not $npmCommand) {
    throw '未找到 npm，请先安装 Node.js 20+。'
}
if (-not (Test-Path -LiteralPath $nodeModules)) {
    throw '未找到 frontend\node_modules。请先运行: powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1'
}

if ($CheckOnly) {
    Write-Host "前端启动检查通过：$packageJson" -ForegroundColor Green
    return
}

$displayPort = 5173
if ($Port -gt 0) {
    $displayPort = $Port
}
$npmArgs = @('run', 'dev')
if ($Port -gt 0) {
    $npmArgs += @('--', '--host', '127.0.0.1', '--port', $Port.ToString())
}

Set-Location -LiteralPath $frontend
Write-Host "启动 Vue 开发服务器 http://127.0.0.1:$displayPort/ ..." -ForegroundColor Cyan
& $npmCommand.Source @npmArgs
$exitCode = 0
if ($null -ne $LASTEXITCODE) {
    $exitCode = $LASTEXITCODE
}
if ($exitCode -ne 0) {
    throw "前端开发服务器异常退出（退出码 $exitCode）。请查看上方错误信息后重试。"
}
