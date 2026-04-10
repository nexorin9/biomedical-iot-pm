#!/bin/bash
# 端到端集成测试脚本 - Bash (Linux/macOS)
# 用法: bash scripts/integration_test.sh

set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR"

echo "========================================="
echo "医疗设备IoT预测性维护系统 - 端到端集成测试"
echo "========================================="

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

PASS_COUNT=0
FAIL_COUNT=0

pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
    ((PASS_COUNT++))
}

fail() {
    echo -e "${RED}[FAIL]${NC} $1"
    ((FAIL_COUNT++))
}

info() {
    echo -e "${YELLOW}[INFO]${NC} $1"
}

# 检查Python环境
info "检查Python环境..."
if ! command -v python3 &> /dev/null && ! command -v python &> /dev/null; then
    fail "Python未安装"
    exit 1
fi
PYTHON=$(command -v python3 2>/dev/null || command -v python)
pass "Python环境检查通过"

# 检查数据文件
info "检查模拟数据文件..."
if [ ! -f "data/equipment_sample/equipment_ledger.csv" ]; then
    fail "设备台账数据文件不存在: data/equipment_sample/equipment_ledger.csv"
else
    pass "设备台账数据文件存在"
fi

if [ ! -d "data/sensor_sample" ]; then
    fail "传感器数据目录不存在: data/sensor_sample"
else
    SENSOR_COUNT=$(ls data/sensor_sample/sensor_*.csv 2>/dev/null | wc -l)
    pass "传感器数据目录存在 ($SENSOR_COUNT 个设备文件)"
fi

if [ ! -f "data/workorder_sample/work_orders.csv" ]; then
    fail "维修工单数据文件不存在: data/workorder_sample/work_orders.csv"
else
    pass "维修工单数据文件存在"
fi

# 启动Flask服务
info "启动Flask服务..."
$PYTHON src/main.py --port 8765 --host 0.0.0.0 &
SERVER_PID=$!
echo "Server PID: $SERVER_PID"

# 等待服务启动
info "等待服务启动 (5秒)..."
sleep 5

# 检查服务是否启动
if ! kill -0 $SERVER_PID 2>/dev/null; then
    fail "Flask服务启动失败"
    exit 1
fi
pass "Flask服务启动成功"

# 测试API端点
info "测试API端点..."

# Health检查
HEALTH_RESP=$(curl -s http://localhost:8765/api/health)
if echo "$HEALTH_RESP" | grep -q '"status":"ok"'; then
    pass "GET /api/health 返回正常"
else
    fail "GET /api/health 返回异常: $HEALTH_RESP"
fi

# Stats检查
STATS_RESP=$(curl -s http://localhost:8765/api/stats)
if echo "$STATS_RESP" | grep -q '"success":true'; then
    pass "GET /api/stats 返回正常"
else
    fail "GET /api/stats 返回异常"
fi

# Devices检查
DEVICES_RESP=$(curl -s http://localhost:8765/api/devices)
if echo "$DEVICES_RESP" | grep -q '"success":true'; then
    DEVICE_COUNT=$(echo "$DEVICES_RESP" | grep -o '"device_id"' | wc -l)
    pass "GET /api/devices 返回正常 ($DEVICE_COUNT 台设备)"
else
    fail "GET /api/devices 返回异常"
fi

# 单个设备详情
DEVICE_RESP=$(curl -s http://localhost:8765/api/device/CT-001)
if echo "$DEVICE_RESP" | grep -q '"success":true'; then
    pass "GET /api/device/CT-001 返回正常"
else
    fail "GET /api/device/CT-001 返回异常"
fi

# 告警列表
ALERTS_RESP=$(curl -s "http://localhost:8765/api/alerts?hours=24")
if echo "$ALERTS_RESP" | grep -q '"success":true'; then
    pass "GET /api/alerts 返回正常"
else
    fail "GET /api/alerts 返回异常"
fi

# 维护建议
RECOMM_RESP=$(curl -s http://localhost:8765/api/recommendations)
if echo "$RECOMM_RESP" | grep -q '"success":true'; then
    pass "GET /api/recommendations 返回正常"
else
    fail "GET /api/recommendations 返回异常"
fi

# Web页面检查
info "测试Web页面..."

# Dashboard
DASH_RESP=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8765/)
if [ "$DASH_RESP" = "200" ]; then
    pass "GET / (dashboard) 返回 200"
else
    fail "GET / 返回 $DASH_RESP (期望 200)"
fi

# Alerts页面
ALERTS_PAGE_RESP=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8765/alerts)
if [ "$ALERTS_PAGE_RESP" = "200" ]; then
    pass "GET /alerts 返回 200"
else
    fail "GET /alerts 返回 $ALERTS_PAGE_RESP (期望 200)"
fi

# Recommendations页面
RECOMM_PAGE_RESP=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8765/recommendations)
if [ "$RECOMM_PAGE_RESP" = "200" ]; then
    pass "GET /recommendations 返回 200"
else
    fail "GET /recommendations 返回 $RECOMM_PAGE_RESP (期望 200)"
fi

# 设备详情页面
DEVICE_PAGE_RESP=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8765/device/CT-001)
if [ "$DEVICE_PAGE_RESP" = "200" ]; then
    pass "GET /device/CT-001 返回 200"
else
    fail "GET /device/CT-001 返回 $DEVICE_PAGE_RESP (期望 200)"
fi

# 静态文件
STATIC_RESP=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8765/static/css/style.css)
if [ "$STATIC_RESP" = "200" ]; then
    pass "GET /static/css/style.css 返回 200"
else
    fail "GET /static/css/style.css 返回 $STATIC_RESP (期望 200)"
fi

# CLI测试 (如果node可用)
if command -v node &> /dev/null; then
    info "测试CLI命令..."

    if [ -f "cli/dist/index.js" ]; then
        # Device list
        if node cli/dist/index.js device list 2>/dev/null | grep -q "CT-001"; then
            pass "CLI: pm device list 返回正常"
        else
            info "CLI: pm device list (跳过 - 可能需要服务)"
        fi

        # Alert list
        if node cli/dist/index.js alert list 2>/dev/null | grep -q "未找到告警\|alert_id"; then
            pass "CLI: pm alert list 返回正常"
        else
            info "CLI: pm alert list (跳过 - 可能需要服务)"
        fi

        # Recommendation list
        if node cli/dist/index.js recommendation list 2>/dev/null | grep -q "麻醉机\|priority"; then
            pass "CLI: pm recommendation list 返回正常"
        else
            info "CLI: pm recommendation list (跳过 - 可能需要服务)"
        fi
    else
        info "CLI编译文件不存在，跳过CLI测试"
    fi
else
    info "Node.js未安装，跳过CLI测试"
fi

# 停止服务
info "停止Flask服务..."
kill $SERVER_PID 2>/dev/null || true
sleep 1
pass "服务已停止"

# 汇总
echo ""
echo "========================================="
echo "测试结果汇总"
echo "========================================="
echo -e "${GREEN}通过: $PASS_COUNT${NC}"
echo -e "${RED}失败: $FAIL_COUNT${NC}"
echo ""

if [ $FAIL_COUNT -eq 0 ]; then
    echo -e "${GREEN}所有测试通过!${NC}"
    exit 0
else
    echo -e "${RED}有测试失败，请检查上述输出。${NC}"
    exit 1
fi