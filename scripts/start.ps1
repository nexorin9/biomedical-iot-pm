# 医疗设备IoT预测性维护系统 - 启动脚本 (Windows PowerShell)
#
# 用法:
#   .\scripts\start.ps1           # 前台启动
#   Start-Process .\scripts\start.ps1  # 后台启动
#   .\scripts\start.ps1 -Help    # 查看帮助

param(
    [int]$Port = 8765,
    [string]$Host = "0.0.0.0",
    [switch]$Help
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectDir = Split-Path -Parent $ScriptDir

function Print-Help {
    Write-Host "医疗设备IoT预测性维护系统 - 启动脚本" -ForegroundColor Green
    Write-Host ""
    Write-Host "用法:"
    Write-Host "  .\scripts\start.ps1 [-Port <端口>] [-Host <地址>]"
    Write-Host ""
    Write-Host "参数:"
    Write-Host "  -Port <端口>    API服务端口 (默认: 8765)"
    Write-Host "  -Host <地址>    API服务地址 (默认: 0.0.0.0)"
    Write-Host "  -Help           显示帮助信息"
    Write-Host ""
    Write-Host "示例:"
    Write-Host "  .\scripts\start.ps1                    # 使用默认配置启动"
    Write-Host "  .\scripts\start.ps1 -Port 8080        # 使用端口8080启动"
}

if ($Help) {
    Print-Help
    exit 0
}

Set-Location $ProjectDir

Write-Host "=======================================" -ForegroundColor Green
Write-Host "  医疗设备IoT预测性维护系统" -ForegroundColor Green
Write-Host "=======================================" -ForegroundColor Green
Write-Host ""

# 检查Python环境
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "错误: 未找到Python" -ForegroundColor Red
    exit 1
}

# 检查数据文件
$equipmentFile = Join-Path $ProjectDir "data\equipment_sample\equipment_ledger.csv"
if (-not (Test-Path $equipmentFile)) {
    Write-Host "警告: 未找到模拟数据" -ForegroundColor Yellow
    Write-Host "  请先运行: python scripts\generate_mock_data.py" -ForegroundColor Yellow
    Write-Host ""
}

# 确定Python路径
$venvPython = Join-Path $ProjectDir "venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $Python = $venvPython
} else {
    $Python = "python"
}

Write-Host "启动服务..." -ForegroundColor Cyan
Write-Host "  地址: http://${Host}:${Port}"
Write-Host "  Web看板: http://${Host}:${Port}/"
Write-Host "  API端点: http://${Host}:${Port}/api/"
Write-Host ""

# 启动服务
& $Python "src\main.py" --port $Port --host $Host
