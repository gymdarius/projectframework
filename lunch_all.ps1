# launch_all_conda.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "   启动集成服务器和客户端系统 (Conda)" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# 获取 Conda 安装路径（自动检测）
$condaPath = $null
$possiblePaths = @(
    "$env:USERPROFILE\anaconda3",
    "$env:USERPROFILE\miniconda3",
    "C:\ProgramData\Anaconda3",
    "C:\ProgramData\Miniconda3",
    "$env:LOCALAPPDATA\anaconda3",
    "$env:LOCALAPPDATA\miniconda3"
)

foreach ($path in $possiblePaths) {
    if (Test-Path "$path\Scripts\activate.bat") {
        $condaPath = $path
        Write-Host "检测到 Conda 路径: $condaPath" -ForegroundColor Green
        break
    }
}

if (-not $condaPath) {
    Write-Host "错误: 未找到 Conda 安装路径！" -ForegroundColor Red
    Write-Host "请手动指定 Conda 路径" -ForegroundColor Yellow
    exit 1
}

# Conda 激活命令
$condaActivate = "& '$condaPath\Scripts\activate.bat' pyark"

# 1. 启动服务器
Write-Host "`n[1/4] 正在启动服务器..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    @"
Set-Location '$PWD'
Write-Host '====== 服务器窗口 ======' -ForegroundColor Green
Write-Host '正在激活 Conda 环境 pyark...' -ForegroundColor Cyan
conda activate pyark
`$env:KMP_DUPLICATE_LIB_OK='TRUE'
Write-Host '环境已激活，启动服务器...' -ForegroundColor Green
python integrated_server.py
"@
)

# 等待服务器启动
Write-Host "等待服务器启动完成（5秒）..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

# 2. 启动客户端1 - blue_1
Write-Host "`n[2/4] 正在启动客户端 blue_1..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    @"
Set-Location '$PWD'
Write-Host '====== 客户端 blue_1 ======' -ForegroundColor Green
Write-Host '正在激活 Conda 环境 pyark...' -ForegroundColor Cyan
conda activate pyark
`$env:KMP_DUPLICATE_LIB_OK='TRUE'
Write-Host '环境已激活，启动客户端...' -ForegroundColor Green
python integrated_client.py --aircraft_id blue_1 --config configs/client_config.yaml
"@
)
Start-Sleep -Seconds 2

# 3. 启动客户端2 - blue_2
Write-Host "`n[3/4] 正在启动客户端 blue_2..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    @"
Set-Location '$PWD'
Write-Host '====== 客户端 blue_2 ======' -ForegroundColor Green
Write-Host '正在激活 Conda 环境 pyark...' -ForegroundColor Cyan
conda activate pyark
`$env:KMP_DUPLICATE_LIB_OK='TRUE'
Write-Host '环境已激活，启动客户端...' -ForegroundColor Green
python integrated_client.py --aircraft_id blue_2 --config configs/client_domestic_config.yaml
"@
)
Start-Sleep -Seconds 2

# 4. 启动客户端3 - blue_3
Write-Host "`n[4/4] 正在启动客户端 blue_3..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    @"
Set-Location '$PWD'
Write-Host '====== 客户端 blue_3 ======' -ForegroundColor Green
Write-Host '正在激活 Conda 环境 pyark...' -ForegroundColor Cyan
conda activate pyark
`$env:KMP_DUPLICATE_LIB_OK='TRUE'
Write-Host '环境已激活，启动客户端...' -ForegroundColor Green
python integrated_client.py --aircraft_id blue_3 --config configs/client_toybrick_config.yaml
"@
)

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "        所有服务已启动完成！" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`n已启动的服务："
Write-Host "  ✓ 服务器: integrated_server.py" -ForegroundColor Green
Write-Host "  ✓ 客户端1: blue_1 (client_config.yaml)" -ForegroundColor Green
Write-Host "  ✓ 客户端2: blue_2 (client_domestic_config.yaml)" -ForegroundColor Green
Write-Host "  ✓ 客户端3: blue_3 (client_toybrick_config.yaml)" -ForegroundColor Green
Write-Host "`n提示: 按任意键关闭此启动窗口..." -ForegroundColor Yellow
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
