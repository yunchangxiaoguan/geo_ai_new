#!/bin/bash

ACTION=$1
PORT=$2
SCRIPT="main.py"
LOG_DIR="./logs"
LOG_FILE="$LOG_DIR/service_$PORT.log"
PID_FILE="/tmp/service_$PORT.pid"

mkdir -p "$LOG_DIR"

start_service() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "服务已经在端口 $PORT 上运行，PID: $(cat $PID_FILE)"
        exit 1
    fi
    echo "启动服务: python $SCRIPT --port $PORT"
    nohup python "$SCRIPT" --port "$PORT" > "$LOG_FILE" 2>&1 &
    echo $! > "$PID_FILE"
    echo "服务已启动，PID: $(cat $PID_FILE)，日志: $LOG_FILE"
}

stop_service() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        echo "正在停止服务，PID: $PID"
        kill "$PID" && rm -f "$PID_FILE"
        echo "服务已停止"
    else
        echo "未找到端口 $PORT 的 PID 文件，服务可能未运行"
    fi
}

status_service() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            echo "服务正在运行，PID: $PID，端口: $PORT"
        else
            echo "PID 文件存在但进程未运行，清理中..."
            rm -f "$PID_FILE"
        fi
    else
        echo "服务未运行（端口: $PORT）"
    fi
}

case "$ACTION" in
    start)
        if [ -z "$PORT" ]; then echo "请提供端口号，如: ./service.sh start 8000"; exit 1; fi
        start_service
        ;;
    stop)
        if [ -z "$PORT" ]; then echo "请提供端口号，如: ./service.sh stop 8000"; exit 1; fi
        stop_service
        ;;
    status)
        if [ -z "$PORT" ]; then echo "请提供端口号，如: ./service.sh status 8000"; exit 1; fi
        status_service
        ;;
    *)
        echo "用法: $0 {start|stop|status} <port>"
        exit 1
        ;;
esac