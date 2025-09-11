#!/bin/bash

ACTION=$1
PORT=$2
WORKERS=$3
SERVICE_NAME=$4   # 可选: fastapi | scheduler

SCRIPT="main"
LOG_DIR="./logs"
LOG_FILE="$LOG_DIR/service_$PORT.log"
SCHEDULER_LOG_FILE="$LOG_DIR/scheduler_$PORT.log"
PID_FILE="/tmp/service_$PORT.pid"
SCHEDULER_PID_FILE="/tmp/scheduler_$PORT.pid"

mkdir -p "$LOG_DIR"

# 默认 worker 数量 1
if [ -z "$WORKERS" ]; then
    WORKERS=1
fi

start_fastapi() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "FastAPI 已经在端口 $PORT 上运行，PID: $(cat $PID_FILE)"
        return
    fi

    echo "启动 FastAPI: uvicorn $SCRIPT:app --host 0.0.0.0 --port $PORT --workers $WORKERS"
    nohup uvicorn "$SCRIPT:app" --host 0.0.0.0 --port "$PORT" --workers "$WORKERS" > "$LOG_FILE" 2>&1 &
    echo $! > "$PID_FILE"
    echo "FastAPI 已启动，PID: $(cat $PID_FILE)，日志: $LOG_FILE，Workers: $WORKERS"
}

start_scheduler() {
    if [ -f "$SCHEDULER_PID_FILE" ] && kill -0 $(cat "$SCHEDULER_PID_FILE") 2>/dev/null; then
        echo "Scheduler 已经在运行，PID: $(cat $SCHEDULER_PID_FILE)"
        return
    fi

    echo "启动 Scheduler..."
    nohup python scheduler.py > "$SCHEDULER_LOG_FILE" 2>&1 &
    echo $! > "$SCHEDULER_PID_FILE"
    echo "Scheduler 已启动，PID: $(cat $SCHEDULER_PID_FILE)，日志: $SCHEDULER_LOG_FILE"
}

stop_fastapi() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        echo "正在停止 FastAPI，PID: $PID"
        kill "$PID" && rm -f "$PID_FILE"
        echo "FastAPI 已停止"
    else
        echo "未找到 FastAPI PID 文件，服务可能未运行"
    fi
}

stop_scheduler() {
    if [ -f "$SCHEDULER_PID_FILE" ]; then
        PID=$(cat "$SCHEDULER_PID_FILE")
        echo "正在停止 Scheduler，PID: $PID"
        kill "$PID" && rm -f "$SCHEDULER_PID_FILE"
        echo "Scheduler 已停止"
    else
        echo "未找到 Scheduler PID 文件，可能未运行"
    fi
}

status_fastapi() {
    if [ -f "$PID_FILE" ] && kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "FastAPI 正在运行，PID: $(cat $PID_FILE)，端口: $PORT"
    else
        echo "FastAPI 未运行（端口: $PORT）"
    fi
}

status_scheduler() {
    if [ -f "$SCHEDULER_PID_FILE" ] && kill -0 $(cat "$SCHEDULER_PID_FILE") 2>/dev/null; then
        echo "Scheduler 正在运行，PID: $(cat $SCHEDULER_PID_FILE)"
    else
        echo "Scheduler 未运行"
    fi
}

case "$ACTION" in
    start)
        if [ -z "$PORT" ]; then echo "请提供端口号，如: ./service.sh start 8876 4 [fastapi|scheduler]"; exit 1; fi
        case "$SERVICE_NAME" in
            fastapi) start_fastapi ;;
            scheduler) start_scheduler ;;
            *) start_fastapi; start_scheduler ;;
        esac
        ;;
    stop)
        if [ -z "$PORT" ]; then echo "请提供端口号，如: ./service.sh stop 8876 [fastapi|scheduler]"; exit 1; fi
        case "$SERVICE_NAME" in
            fastapi) stop_fastapi ;;
            scheduler) stop_scheduler ;;
            *) stop_fastapi; stop_scheduler ;;
        esac
        ;;
    status)
        if [ -z "$PORT" ]; then echo "请提供端口号，如: ./service.sh status 8876 [fastapi|scheduler]"; exit 1; fi
        case "$SERVICE_NAME" in
            fastapi) status_fastapi ;;
            scheduler) status_scheduler ;;
            *) status_fastapi; status_scheduler ;;
        esac
        ;;
    *)
        echo "用法: $0 {start|stop|status} <port> [workers] [fastapi|scheduler]"
        exit 1
        ;;
esac