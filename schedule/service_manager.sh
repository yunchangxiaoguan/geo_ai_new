#!/bin/bash

# 品牌/产品知识库定时增强服务管理脚本

SERVICE_NAME="品牌/产品知识库定时增强服务"
API_PORT=8001
LOG_FILE="api_server.log"
PID_FILE="/tmp/schedule_service_${API_PORT}.pid"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 日志函数
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

log_debug() {
    echo -e "${BLUE}[DEBUG]${NC} $1"
}

# 检查服务状态
check_status() {
    echo "🔍 ${SERVICE_NAME}状态检查"
    echo "=================================================="
    
    # 检查进程
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p $PID > /dev/null 2>&1; then
            log_info "API服务进程正在运行 (PID: $PID)"
        else
            log_warn "PID文件存在但进程不存在，清理PID文件"
            rm -f "$PID_FILE"
        fi
    else
        log_warn "未找到PID文件"
    fi
    
    # 检查端口
    if lsof -i :$API_PORT > /dev/null 2>&1; then
        log_info "端口 $API_PORT 正在使用"
    else
        log_warn "端口 $API_PORT 未被使用"
    fi
    
    # 检查API响应
    if curl -s http://localhost:$API_PORT/ > /dev/null 2>&1; then
        log_info "API服务响应正常"
        echo "   服务信息:"
        curl -s http://localhost:$API_PORT/ | python3 -m json.tool 2>/dev/null || curl -s http://localhost:$API_PORT/
    else
        log_warn "API服务无响应"
    fi
    
    # 检查定时服务状态
    if curl -s http://localhost:$API_PORT/status > /dev/null 2>&1; then
        log_info "定时服务状态正常"
        echo "   详细状态:"
        curl -s http://localhost:$API_PORT/status | python3 -m json.tool 2>/dev/null || curl -s http://localhost:$API_PORT/status
    else
        log_warn "无法获取定时服务状态"
    fi
    
    echo ""
}

# 启动API服务
start_api() {
    log_info "启动API服务..."
    
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p $PID > /dev/null 2>&1; then
            log_warn "API服务已在运行 (PID: $PID)"
            return 1
        else
            log_warn "清理过期的PID文件"
            rm -f "$PID_FILE"
        fi
    fi
    
    # 启动服务
    nohup python main.py --api-only --port $API_PORT > $LOG_FILE 2>&1 &
    PID=$!
    echo $PID > "$PID_FILE"
    
    log_info "API服务启动中 (PID: $PID)"
    
    # 等待服务启动
    for i in {1..10}; do
        if curl -s http://localhost:$API_PORT/ > /dev/null 2>&1; then
            log_info "API服务启动成功"
            return 0
        fi
        sleep 1
    done
    
    log_error "API服务启动失败"
    return 1
}

# 停止API服务
stop_api() {
    log_info "停止API服务..."
    
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p $PID > /dev/null 2>&1; then
            log_info "停止进程 $PID"
            kill $PID
            
            # 等待进程结束
            for i in {1..10}; do
                if ! ps -p $PID > /dev/null 2>&1; then
                    log_info "API服务已停止"
                    rm -f "$PID_FILE"
                    return 0
                fi
                sleep 1
            done
            
            log_warn "强制停止进程 $PID"
            kill -9 $PID
            rm -f "$PID_FILE"
        else
            log_warn "进程不存在，清理PID文件"
            rm -f "$PID_FILE"
        fi
    else
        log_warn "未找到PID文件，尝试停止所有相关进程"
        pkill -f "python main.py" 2>/dev/null
    fi
    
    log_info "API服务已停止"
}

# 启动定时服务
start_scheduler() {
    log_info "启动定时服务..."
    
    if ! curl -s http://localhost:$API_PORT/ > /dev/null 2>&1; then
        log_error "API服务未运行，请先启动API服务"
        return 1
    fi
    
    # 启动定时服务
    response=$(curl -s -X POST "http://localhost:$API_PORT/start" \
        -H "Content-Type: application/json" \
        -d '{"environment": "test", "interval_hours": 6, "start_immediately": true}')
    
    if echo "$response" | grep -q '"code":0'; then
        log_info "定时服务启动成功"
        echo "   响应: $response"
    else
        log_error "定时服务启动失败"
        echo "   响应: $response"
        return 1
    fi
}

# 停止定时服务
stop_scheduler() {
    log_info "停止定时服务..."
    
    if ! curl -s http://localhost:$API_PORT/ > /dev/null 2>&1; then
        log_warn "API服务未运行"
        return 1
    fi
    
    # 停止定时服务
    response=$(curl -s -X POST "http://localhost:$API_PORT/stop")
    
    if echo "$response" | grep -q '"code":0'; then
        log_info "定时服务停止成功"
        echo "   响应: $response"
    else
        log_warn "定时服务停止失败或无响应"
        echo "   响应: $response"
    fi
}

# 手动执行任务
run_once() {
    log_info "手动执行知识库增强任务..."
    
    if ! curl -s http://localhost:$API_PORT/ > /dev/null 2>&1; then
        log_error "API服务未运行"
        return 1
    fi
    
    # 执行任务
    response=$(curl -s -X POST "http://localhost:$API_PORT/run_once" \
        -H "Content-Type: application/json" \
        -d '{"environment": "test"}')
    
    if echo "$response" | grep -q '"code":0'; then
        log_info "任务执行成功"
        echo "   响应: $response"
    else
        log_error "任务执行失败"
        echo "   响应: $response"
        return 1
    fi
}

# 查看日志
show_logs() {
    if [ -f "$LOG_FILE" ]; then
        log_info "显示最新日志 (最后20行):"
        tail -20 "$LOG_FILE"
    else
        log_warn "日志文件不存在: $LOG_FILE"
    fi
}

# 运行测试
run_tests() {
    local test_type="${1:-all}"
    local environment="${2:-test}"
    
    log_info "运行测试 (类型: $test_type, 环境: $environment)..."
    
    cd "$SCRIPT_DIR"
    
    if [ ! -f "test/run_tests.py" ]; then
        log_error "测试运行器不存在: test/run_tests.py"
        return 1
    fi
    
    python test/run_tests.py --test-type "$test_type" --environment "$environment"
    
    if [ $? -eq 0 ]; then
        log_info "测试执行成功"
    else
        log_error "测试执行失败"
        return 1
    fi
}

# 重启服务
restart() {
    log_info "重启服务..."
    stop_api
    sleep 2
    start_api
    sleep 3
    start_scheduler
}

# 显示帮助信息
show_help() {
    echo "🔧 ${SERVICE_NAME}管理脚本"
    echo "=================================================="
    echo "用法: $0 [命令] [参数]"
    echo ""
    echo "命令:"
    echo "  start-api      启动API服务"
    echo "  stop-api       停止API服务"
    echo "  start-scheduler 启动定时服务"
    echo "  stop-scheduler 停止定时服务"
    echo "  restart        重启所有服务"
    echo "  status         查看服务状态"
    echo "  run-once       手动执行一次任务"
    echo "  logs           查看日志"
    echo "  test [类型]    运行测试 (类型: prompt/logic/schedule/all)"
    echo "  help           显示帮助信息"
    echo ""
    echo "测试类型:"
    echo "  prompt         提示词测试"
    echo "  logic          逻辑测试"
    echo "  schedule       定时服务测试"
    echo "  all            所有测试 (默认)"
    echo ""
    echo "示例:"
    echo "  $0 start-api"
    echo "  $0 start-scheduler"
    echo "  $0 status"
    echo "  $0 restart"
    echo "  $0 test all"
    echo "  $0 test prompt"
}

# 主函数
main() {
    case "${1:-help}" in
        "start-api")
            start_api
            ;;
        "stop-api")
            stop_api
            ;;
        "start-scheduler")
            start_scheduler
            ;;
        "stop-scheduler")
            stop_scheduler
            ;;
        "restart")
            restart
            ;;
        "status")
            check_status
            ;;
        "run-once")
            run_once
            ;;
        "logs")
            show_logs
            ;;
        "test")
            run_tests "${2:-all}" "${3:-test}"
            ;;
        "help"|*)
            show_help
            ;;
    esac
}

# 执行主函数
main "$@"
