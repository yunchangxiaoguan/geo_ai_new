#!/bin/bash

# 品牌/产品知识库定时增强服务启动脚本

# 设置环境变量
export SCHEDULE_ENVIRONMENT=${SCHEDULE_ENVIRONMENT:-"test"}

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 切换到项目根目录
cd "$PROJECT_ROOT"

# 检查Python环境
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到Python3"
    exit 1
fi

# 检查依赖
echo "检查依赖..."
python3 -c "import fastapi, apscheduler, qdrant_client, pymysql, openai, sentence_transformers" 2>/dev/null
if [ $? -ne 0 ]; then
    echo "安装依赖..."
    pip install -r requirements.txt
fi

# 启动服务
echo "启动定时服务，环境: $SCHEDULE_ENVIRONMENT"
python3 schedule/main.py --environment "$SCHEDULE_ENVIRONMENT" --interval 6
