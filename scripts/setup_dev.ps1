param(
    [switch]$SkipFrontend
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot

Write-Host "== 电商素材拉取项目 开发环境安装 ==" -ForegroundColor Cyan
Write-Host "项目目录: $projectRoot"

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw '未找到 python，请先安装 Python 3.11 或更高版本并加入 PATH。'
}
if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Write-Warning '未找到 node。后端仍可安装，但前端依赖安装与构建稍后需要 Node.js 20+。'
}

$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host '[1/3] 创建 Python 虚拟环境 .venv ...'
    python -m venv (Join-Path $projectRoot '.venv')
}
if (-not (Test-Path -LiteralPath $venvPython)) {
    throw '虚拟环境创建失败。'
}

Write-Host '[2/3] 安装后端依赖 ...'
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $projectRoot 'backend\requirements.txt')

if (-not $SkipFrontend) {
    $frontend = Join-Path $projectRoot 'frontend'
    $packageJson = Join-Path $frontend 'package.json'
    if (Test-Path -LiteralPath $packageJson) {
        if (Get-Command npm -ErrorAction SilentlyContinue) {
            Write-Host '[3/3] 安装前端依赖 ...'
            Push-Location -LiteralPath $frontend
            try { npm install } finally { Pop-Location }
        } else {
            Write-Warning '已跳过前端安装：未找到 npm。'
        }
    } else {
        Write-Warning '[3/3] 前端脚手架尚未创建（M5-01）；当前仅完成后端环境。M5-01 完成后重新运行本脚本即可。'
    }
}

if (-not (Test-Path -LiteralPath (Join-Path $projectRoot '.env'))) {
    Copy-Item -LiteralPath (Join-Path $projectRoot '.env.example') -Destination (Join-Path $projectRoot '.env')
    Write-Host '已从 .env.example 创建 .env（未填写任何真实凭据）。' -ForegroundColor Yellow
}

Write-Host '环境准备完成。' -ForegroundColor Green
Write-Host '启动后端: powershell -ExecutionPolicy Bypass -File scripts\start_backend.ps1'
Write-Host '启动前端: powershell -ExecutionPolicy Bypass -File scripts\start_frontend.ps1'
