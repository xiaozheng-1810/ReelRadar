$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) {
    throw '未找到 .venv。请先运行 scripts\setup_dev.ps1'
}
Set-Location -LiteralPath $projectRoot
Write-Host '== 后端测试 ==' -ForegroundColor Cyan
& $venvPython -m pytest backend\tests -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$frontend = Join-Path $projectRoot 'frontend'
if ((Test-Path -LiteralPath (Join-Path $frontend 'package.json')) -and (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Host '== 前端构建 ==' -ForegroundColor Cyan
    Push-Location -LiteralPath $frontend
    try {
        if (-not (Test-Path -LiteralPath (Join-Path $frontend 'node_modules'))) { npm ci }
        npm run build
    } finally { Pop-Location }
} else {
    Write-Host '前端尚未创建，已跳过后端以外的构建检查。' -ForegroundColor Yellow
}
