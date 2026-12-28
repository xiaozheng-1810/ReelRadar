[CmdletBinding()]
param(
    [switch]$CheckOnly,
    [switch]$SkipFrontend
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $projectRoot '.venv\Scripts\python.exe'
$entry = Join-Path $projectRoot 'backend\run_server.py'
$spec = Join-Path $projectRoot 'desktop.spec'
$distIndex = Join-Path $projectRoot 'frontend\dist\index.html'

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw '未找到 .venv。请先运行: powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1'
}
foreach ($file in @($entry, $spec)) {
    if (-not (Test-Path -LiteralPath $file)) {
        throw "缺少构建所需文件：$file"
    }
}
if (-not $SkipFrontend -and -not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    throw '未找到 npm.cmd。请安装 Node.js 或使用 -SkipFrontend（需已存在 frontend/dist）。'
}
if ($SkipFrontend -and -not (Test-Path -LiteralPath $distIndex)) {
    throw "frontend/dist 不存在，无法跳过前端构建。请先运行 frontend 的 npm run build。"
}

if ($CheckOnly) {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    & $venvPython -c "import PyInstaller, playwright; print('PyInstaller + Playwright 可用')"
    if ($LASTEXITCODE -ne 0) { throw '打包依赖检查失败。' }
    Write-Host "打包检查通过：$spec" -ForegroundColor Green
    return
}

Set-Location -LiteralPath $projectRoot
if (-not $SkipFrontend) {
    Write-Host '构建前端 frontend/dist ...' -ForegroundColor Cyan
    Push-Location -LiteralPath (Join-Path $projectRoot 'frontend')
    try {
        & npm.cmd run build
        if ($LASTEXITCODE -ne 0) { throw "前端构建失败（退出码 $LASTEXITCODE）。" }
    }
    finally {
        Pop-Location
    }
}
if (-not (Test-Path -LiteralPath $distIndex)) {
    throw "缺少 $distIndex，无法继续打包。"
}

Write-Host '执行 PyInstaller onedir 打包 ...' -ForegroundColor Cyan
& $venvPython -m PyInstaller --noconfirm --clean $spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 构建失败（退出码 $LASTEXITCODE）。" }

$target = Join-Path $projectRoot 'dist\ChanmamaLiveManager\ChanmamaLiveManager.exe'
if (-not (Test-Path -LiteralPath $target)) {
    throw "构建完成但未找到产物：$target"
}
Write-Host "构建完成：$target" -ForegroundColor Green
