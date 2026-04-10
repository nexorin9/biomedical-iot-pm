#!/bin/bash
# 医疗设备IoT预测性维护系统 - 启动脚本
#
# 用法:
#   ./scripts/start.sh          # 前台启动
#   ./scripts/start.sh &        # 后台启动
#   ./scripts/start.sh --help  # 查看帮助

set -e

# 获取脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# 默认配置
PORT="${PORT:-8765}"
HOST="${HOST:-0.0.0.0}"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_help() {
    echo "医疗设备IoT预测性维护系统 - 启动脚本"
    echo ""
    echo "用法:"
    echo "  $0 [选项]"
    echo ""
    echo "选项:"
    echo "  -p, --port <端口>    API服务端口 (默认: 8765)"
    echo "  -h, --host <地址>    API服务地址 (默认: 0.0.0.0)"
    echo "  --help               显示帮助信息"
    echo ""
    echo "环境变量:"
    echo "  PORT                 API服务端口"
    echo "  HOST                 API服务地址"
    echo ""
    echo "示例:"
    echo "  $0                    # 使用默认配置启动"
    echo "  PORT=8080 $0          # 使用端口8080启动"
}

# 解析参数
while [[ $# -gt 0 ]]; do
    case $1 in
        -p|--port)
            PORT="$2"
            shift 2
            ;;
        -h|--host)
            HOST="$2"
            shift 2
            ;;
        --help)
            print_help
            exit 0
            ;;
        *)
            echo "未知参数: $1"
            print_help
            exit 1
            ;;
    esac
done

cd "$PROJECT_DIR"

echo -e "${GREEN}=======================================${NC}"
echo -e "${GREEN}  医疗设备IoT预测性维护系统${NC}"
echo -e "${GREEN}=======================================${NC}"
echo ""

# 检查Python环境
if ! command -v python &> /dev/null; then
    echo -e "${RED}错误: 未找到Python${NC}"
    exit 1
fi

# 检查数据文件
if [ ! -f "data/equipment_sample/equipment_ledger.csv" ]; then
    echo -e "${YELLOW}警告: 未找到模拟数据${NC}"
    echo "  请先运行: python scripts/generate_mock_data.py"
    echo ""
fi

# 检查venv
if [ -d "venv" ]; then
    PYTHON="venv/bin/python"
else
    PYTHON="python"
fi

echo -e "启动服务..."
echo -e "  地址: http://${HOST}:${PORT}"
echo -e "  Web看板: http://${HOST}:${PORT}/"
echo -e "  API端点: http://${HOST}:${PORT}/api/"
echo ""

# 启动服务
$PYTHON src/main.py --port "$PORT" --host "$HOST"
