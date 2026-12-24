$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $projectRoot 'frontend'
if (-not (Test-Path -LiteralPath (Join-Path $frontend 'package.json'))) {
    throw '前端脚手架尚未创建（任务 M5-01 完成后可用）。'
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    throw '未找到 npm，请先安装 Node.js 20+。'
}
Set-Location -LiteralPath $frontend
Write-Host '启动 Vue 开发服务器 ...' -ForegroundColor Cyan
npm run dev
