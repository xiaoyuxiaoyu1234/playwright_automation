param(
    [switch]$DevTools  # 安装开发工具（pytest, black 等）
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$FrontendDir = Join-Path $ProjectRoot "frontend-vue"

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  短剧广告投放自动化工具 - 环境初始化" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# ============================================
# 检查前置条件
# ============================================
Write-Host "[1/6] 检查前置条件..." -ForegroundColor Yellow

# Python
try {
    $pythonVersion = python --version 2>&1
    Write-Host "  √ $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "  × Python 未安装！请安装 Python 3.10+" -ForegroundColor Red
    Write-Host "    下载地址: https://www.python.org/downloads/"
    exit 1
}

# Node.js
try {
    $nodeVersion = node --version 2>&1
    Write-Host "  √ Node.js $nodeVersion" -ForegroundColor Green
} catch {
    Write-Host "  × Node.js 未安装！" -ForegroundColor Red
    Write-Host "    下载地址: https://nodejs.org/"
    exit 1
}

# npm
try {
    $npmVersion = npm --version 2>&1
    Write-Host "  √ npm v$npmVersion" -ForegroundColor Green
} catch {
    Write-Host "  × npm 未安装！" -ForegroundColor Red
    exit 1
}

# Chrome
$chromePaths = @(
    "${env:ProgramFiles}\Google\Chrome\Application\chrome.exe",
    "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
    "${env:LOCALAPPDATA}\Google\Chrome\Application\chrome.exe"
)
$chromeFound = $false
foreach ($path in $chromePaths) {
    if (Test-Path $path) {
        Write-Host "  √ Chrome: $path" -ForegroundColor Green
        $chromeFound = $true
        break
    }
}
if (-not $chromeFound) {
    Write-Host "  × Chrome 未安装！请安装 Google Chrome" -ForegroundColor Red
    Write-Host "    下载地址: https://www.google.com/chrome/"
    exit 1
}

Write-Host ""

# ============================================
# 安装 Python 依赖
# ============================================
Write-Host "[2/6] 安装 Python 依赖..." -ForegroundColor Yellow
$pipArgs = @("install", "-r", (Join-Path $ProjectRoot "requirements.txt"))
if (-not $DevTools) {
    # 排除开发依赖：只安装核心依赖
    # 改用 pip 的排除模式，直接安装主要依赖
    & pip install playwright sqlalchemy pyyaml fastapi uvicorn websockets python-dotenv
} else {
    & pip install -r (Join-Path $ProjectRoot "requirements.txt")
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "  × Python 依赖安装失败！" -ForegroundColor Red
    exit 1
}
Write-Host "  √ Python 依赖安装完成" -ForegroundColor Green
Write-Host ""

# ============================================
# 安装 Playwright 浏览器
# ============================================
Write-Host "[3/6] 安装 Playwright Chromium 浏览器..." -ForegroundColor Yellow
& playwright install chromium
if ($LASTEXITCODE -ne 0) {
    Write-Host "  × Playwright 浏览器安装失败！" -ForegroundColor Red
    exit 1
}
Write-Host "  √ Playwright Chromium 安装完成" -ForegroundColor Green
Write-Host ""

# ============================================
# 安装前端依赖
# ============================================
Write-Host "[4/6] 安装前端依赖 (npm install)..." -ForegroundColor Yellow
Set-Location $FrontendDir
& npm install
if ($LASTEXITCODE -ne 0) {
    Write-Host "  × 前端依赖安装失败！" -ForegroundColor Red
    exit 1
}
Set-Location $ProjectRoot
Write-Host "  √ 前端依赖安装完成" -ForegroundColor Green
Write-Host ""

# ============================================
# 配置文件
# ============================================
Write-Host "[5/6] 配置文件..." -ForegroundColor Yellow
$envFile = Join-Path $ProjectRoot ".env"
$envExample = Join-Path $ProjectRoot ".env.example"

if (-not (Test-Path $envFile)) {
    Copy-Item $envExample $envFile
    Write-Host "  √ 已从 .env.example 创建 .env 文件" -ForegroundColor Green
    Write-Host "    → 如有需要，请编辑 .env 修改 Chrome 路径等配置" -ForegroundColor Gray
} else {
    Write-Host "  √ .env 文件已存在，跳过" -ForegroundColor Green
}

# Chrome 用户数据目录
$chromeUserData = "C:\chrome_profiles\playwright_profile"
if (-not (Test-Path $chromeUserData)) {
    try {
        New-Item -ItemType Directory -Path $chromeUserData -Force | Out-Null
        Write-Host "  √ 已创建 Chrome 用户数据目录: $chromeUserData" -ForegroundColor Green
    } catch {
        Write-Host "  ! Chrome 用户数据目录创建失败: $_" -ForegroundColor Yellow
    }
}

Write-Host ""

# ============================================
# 初始化数据库
# ============================================
Write-Host "[6/6] 初始化数据库..." -ForegroundColor Yellow
& python (Join-Path $ProjectRoot "database\init_db.py") init
if ($LASTEXITCODE -ne 0) {
    Write-Host "  × 数据库初始化失败！" -ForegroundColor Red
    exit 1
}
Write-Host "  √ 数据库初始化完成" -ForegroundColor Green
Write-Host ""

# ============================================
# 完成
# ============================================
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  环境初始化完成！" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "启动方式:" -ForegroundColor White
Write-Host "  1. 确保 Chrome 浏览器已关闭" -ForegroundColor Gray
Write-Host "  2. 双击 start_all.bat 启动" -ForegroundColor Gray
Write-Host "  3. 打开浏览器访问 http://localhost:5173" -ForegroundColor Gray
Write-Host ""
Write-Host "  或者手动启动:" -ForegroundColor Gray
Write-Host "    后端: python -m uvicorn backend.main:app --host 127.0.0.1 --port 8003" -ForegroundColor Gray
Write-Host "    前端: cd frontend-vue && npm run dev" -ForegroundColor Gray
Write-Host ""

# 询问是否启动
$startNow = Read-Host "是否现在启动项目？(Y/N)"
if ($startNow -eq "Y" -or $startNow -eq "y") {
    Write-Host "正在启动..." -ForegroundColor Yellow
    & (Join-Path $ProjectRoot "start_all.bat")
}
