#!/bin/bash

echo "🔍 品牌/产品知识库定时增强服务状态检查"
echo "=================================================="

# 检查API服务进程
echo "📊 API服务进程状态:"
if pgrep -f "python schedule/main.py --api-only" > /dev/null; then
    echo "✅ API服务正在运行"
    API_PID=$(pgrep -f "python schedule/main.py --api-only")
    echo "   进程ID: $API_PID"
else
    echo "❌ API服务未运行"
fi

echo ""

# 检查API服务响应
echo "🌐 API服务响应状态:"
if curl -s http://localhost:8001/ > /dev/null; then
    echo "✅ API服务响应正常"
    echo "   服务信息:"
    curl -s http://localhost:8001/ | python3 -m json.tool 2>/dev/null || curl -s http://localhost:8001/
else
    echo "❌ API服务无响应"
fi

echo ""

# 检查定时服务状态
echo "⏰ 定时服务状态:"
if curl -s http://localhost:8001/status > /dev/null; then
    echo "✅ 定时服务状态正常"
    echo "   详细状态:"
    curl -s http://localhost:8001/status | python3 -m json.tool 2>/dev/null || curl -s http://localhost:8001/status
else
    echo "❌ 无法获取定时服务状态"
fi

echo ""

# 显示日志文件
echo "📋 最新日志信息:"
if [ -f "api_server.log" ]; then
    echo "   最后10行日志:"
    tail -10 api_server.log | sed 's/^/   /'
else
    echo "   未找到日志文件"
fi

echo ""
echo "=================================================="
echo "💡 使用说明:"
echo "   启动API服务: nohup python schedule/main.py --api-only --port 8001 > api_server.log 2>&1 &"
echo "   启动定时服务: curl -X POST http://localhost:8001/start -H 'Content-Type: application/json' -d '{\"environment\": \"test\"}'"
echo "   停止定时服务: curl -X POST http://localhost:8001/stop"
echo "   手动执行任务: curl -X POST http://localhost:8001/run_once -H 'Content-Type: application/json' -d '{\"environment\": \"test\"}'"
