# 端到端集成测试脚本 - PowerShell (Windows)
# 用法: .\scripts\integration_test.ps1

$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectDir

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "医疗设备IoT预测性维护系统 - 端到端集成测试" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan

$PassCount = 0
$FailCount = 0

function Test-Success {
    param($Name, $Condition, $Detail = "")
    if ($Condition) {
        Write-Host "[PASS] $Name" -ForegroundColor Green
        $script:PassCount++
    } else {
        Write-Host "[FAIL] $Name" -ForegroundColor Red
        if ($Detail) { Write-Host "       $Detail" -ForegroundColor Yellow }
        $script:FailCount++
    }
}

# 检查Python环境
Write-Host "[INFO] 检查Python环境..." -ForegroundColor Yellow
try {
    $pythonCmd = Get-Command python -ErrorAction Stop
    $python = $pythonCmd.Source
    Write-Host "       Python路径: $python" -ForegroundColor Gray
    Test-Success "Python环境检查通过" $true
} catch {
    Test-Success "Python环境检查通过" $false "Python未安装"
    return
}

# 检查数据文件
Write-Host "[INFO] 检查模拟数据文件..." -ForegroundColor Yellow
if (Test-Path "data/equipment_sample/equipment_ledger.csv") {
    Test-Success "设备台账数据文件存在" $true
} else {
    Test-Success "设备台账数据文件存在" $false "data/equipment_sample/equipment_ledger.csv 不存在"
}

if (Test-Path "data/sensor_sample") {
    $sensorFiles = Get-ChildItem "data/sensor_sample/sensor_*.csv" -ErrorAction SilentlyContinue
    $sensorCount = ($sensorFiles | Measure-Object).Count
    Test-Success "传感器数据目录存在" $true "($sensorCount 个设备文件)"
} else {
    Test-Success "传感器数据目录存在" $false "data/sensor_sample 不存在"
}

if (Test-Path "data/workorder_sample/work_orders.csv") {
    Test-Success "维修工单数据文件存在" $true
} else {
    Test-Success "维修工单数据文件存在" $false "data/workorder_sample/work_orders.csv 不存在"
}

# 启动Flask服务
Write-Host "[INFO] 启动Flask服务..." -ForegroundColor Yellow
$serverJob = Start-Job -ScriptBlock {
    param($dir, $python)
    Set-Location $dir
    & $python src/main.py --port 8765 --host 0.0.0.0
} -ArgumentList $ProjectDir, $python

Write-Host "       服务进程已启动 (Job ID: $($serverJob.Id))" -ForegroundColor Gray

# 等待服务启动
Write-Host "[INFO] 等待服务启动 (8秒)..." -ForegroundColor Yellow
Start-Sleep -Seconds 8

# 检查服务是否启动
try {
    $healthResp = Invoke-WebRequest -Uri "http://localhost:8765/api/health" -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
    $serverRunning = $healthResp.StatusCode -eq 200
} catch {
    $serverRunning = $false
}

Test-Success "Flask服务启动成功" $serverRunning

# 测试API端点
Write-Host "[INFO] 测试API端点..." -ForegroundColor Yellow

# Health检查
try {
    $healthResp = Invoke-RestMethod -Uri "http://localhost:8765/api/health" -UseBasicParsing -TimeoutSec 5
    $healthOk = $healthResp.status -eq "ok"
    Test-Success "GET /api/health 返回正常" $healthOk
} catch {
    Test-Success "GET /api/health 返回正常" $false $_.Exception.Message
}

# Stats检查
try {
    $statsResp = Invoke-RestMethod -Uri "http://localhost:8765/api/stats" -UseBasicParsing -TimeoutSec 5
    $statsOk = $statsResp.success -eq $true
    Test-Success "GET /api/stats 返回正常" $statsOk
} catch {
    Test-Success "GET /api/stats 返回正常" $false $_.Exception.Message
}

# Devices检查
try {
    $devicesResp = Invoke-RestMethod -Uri "http://localhost:8765/api/devices" -UseBasicParsing -TimeoutSec 5
    $devicesOk = $devicesResp.success -eq $true
    $deviceCount = ($devicesResp.data | Measure-Object).Count
    Test-Success "GET /api/devices 返回正常" $devicesOk "($deviceCount 台设备)"
} catch {
    Test-Success "GET /api/devices 返回正常" $false $_.Exception.Message
}

# 单个设备详情
try {
    $deviceResp = Invoke-RestMethod -Uri "http://localhost:8765/api/device/CT-001" -UseBasicParsing -TimeoutSec 5
    $deviceOk = $deviceResp.success -eq $true
    Test-Success "GET /api/device/CT-001 返回正常" $deviceOk
} catch {
    Test-Success "GET /api/device/CT-001 返回正常" $false $_.Exception.Message
}

# 告警列表
try {
    $alertsResp = Invoke-RestMethod -Uri "http://localhost:8765/api/alerts?hours=24" -UseBasicParsing -TimeoutSec 5
    $alertsOk = $alertsResp.success -eq $true
    Test-Success "GET /api/alerts 返回正常" $alertsOk
} catch {
    Test-Success "GET /api/alerts 返回正常" $false $_.Exception.Message
}

# 维护建议
try {
    $recommResp = Invoke-RestMethod -Uri "http://localhost:8765/api/recommendations" -UseBasicParsing -TimeoutSec 5
    $recommOk = $recommResp.success -eq $true
    Test-Success "GET /api/recommendations 返回正常" $recommOk
} catch {
    Test-Success "GET /api/recommendations 返回正常" $false $_.Exception.Message
}

# Web页面检查
Write-Host "[INFO] 测试Web页面..." -ForegroundColor Yellow

function Test-HttpStatus {
    param($Url, $Name, $ExpectedCode = 200)
    try {
        $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop
        $statusOk = $resp.StatusCode -eq $ExpectedCode
        Test-Success "$Name" $statusOk "HTTP $($resp.StatusCode)"
    } catch {
        $statusCode = if ($_.Exception.Response) { $_.Exception.Response.StatusCode } else { "Error" }
        Test-Success "$Name" $false "HTTP $statusCode"
    }
}

Test-HttpStatus "http://localhost:8765/" "GET / (dashboard)"
Test-HttpStatus "http://localhost:8765/alerts" "GET /alerts"
Test-HttpStatus "http://localhost:8765/recommendations" "GET /recommendations"
Test-HttpStatus "http://localhost:8765/device/CT-001" "GET /device/CT-001"
Test-HttpStatus "http://localhost:8765/static/css/style.css" "GET /static/css/style.css"

# CLI测试 (如果node可用)
$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if ($nodeCmd) {
    Write-Host "[INFO] 测试CLI命令..." -ForegroundColor Yellow
    if (Test-Path "cli/dist/index.js") {
        # Test pm device list
        try {
            $cliOutput = & node cli/dist/index.js device list 2>&1 | Out-String
            if ($cliOutput -match "CT-001") {
                Test-Success "CLI: pm device list" $true
            } else {
                Test-Success "CLI: pm device list" $false "输出不包含CT-001"
            }
        } catch {
            Test-Success "CLI: pm device list" $false $_.Exception.Message
        }
    } else {
        Write-Host "       CLI编译文件不存在，跳过CLI测试" -ForegroundColor Gray
    }
} else {
    Write-Host "       Node.js未安装，跳过CLI测试" -ForegroundColor Gray
}

# 停止服务
Write-Host "[INFO] 停止Flask服务..." -ForegroundColor Yellow
Stop-Job -Job $serverJob -ErrorAction SilentlyContinue
Remove-Job -Job $serverJob -Force -ErrorAction SilentlyContinue

# 杀死可能残留的进程
$remainingProcesses = Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess
foreach ($pid in $remainingProcesses) {
    Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
}

Write-Host "       服务已停止" -ForegroundColor Gray
Test-Success "服务已停止" $true

# 汇总
Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "测试结果汇总" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "通过: $PassCount" -ForegroundColor Green
Write-Host "失败: $FailCount" -ForegroundColor Red
Write-Host ""

if ($FailCount -eq 0) {
    Write-Host "所有测试通过!" -ForegroundColor Green
    exit 0
} else {
    Write-Host "有测试失败，请检查上述输出。" -ForegroundColor Red
    exit 1
}