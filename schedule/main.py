#!/usr/bin/env python3
"""
品牌/产品知识库定时增强服务
主入口文件
"""

import argparse
import logging
import sys
import os
from typing import Dict, Any

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
import uvicorn

try:
    from .scheduler import ScheduleService
except ImportError:
    from schedule.scheduler import ScheduleService
from utils.log_recorder import create_logger

# 创建日志记录器
logger = create_logger("schedule_main")

# 全局调度服务实例
schedule_service = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动事件
    global schedule_service
    logger.info("定时服务应用启动")
    yield
    # 关闭事件
    if schedule_service:
        schedule_service.stop()
    logger.info("定时服务应用关闭")

# 创建FastAPI应用
app = FastAPI(
    title="品牌/产品知识库定时增强服务",
    description="自动处理品牌/产品数据归一化和知识库增强的定时服务",
    version="1.0.0",
    lifespan=lifespan
)

# Pydantic模型定义
class StartRequest(BaseModel):
    environment: str = "test"
    interval_minutes: int = 5
    start_immediately: bool = True

class RunOnceRequest(BaseModel):
    environment: str = "test"

@app.get("/")
async def root():
    """根路径"""
    return {
        "service": "品牌/产品知识库定时增强服务",
        "version": "1.0.0",
        "status": "running"
    }

@app.post("/start")
async def start_service(request: StartRequest):
    """
    启动定时调度服务
    
    Args:
        request: 启动请求参数
        
    Returns:
        启动结果
    """
    global schedule_service
    
    try:
        if schedule_service and schedule_service.is_running:
            return {
                "code": 0,
                "message": "服务已在运行中",
                "data": schedule_service.get_status()
            }
        
        # 创建并启动服务
        schedule_service = ScheduleService(request.environment)
        
        # 在后台启动服务
        import threading
        def start_background():
            try:
                schedule_service.start(
                    interval_minutes=request.interval_minutes,
                    start_immediately=request.start_immediately
                )
            except Exception as e:
                logger.error(f"后台启动服务失败: {e}")
        
        thread = threading.Thread(target=start_background, daemon=True)
        thread.start()
        
        # 等待服务启动
        import time
        time.sleep(2)
        
        return {
            "code": 0,
            "message": "服务启动成功",
            "data": {
                "environment": request.environment,
                "interval_minutes": request.interval_minutes,
                "start_immediately": request.start_immediately,
                "status": "starting"
            }
        }
        
    except Exception as e:
        logger.error(f"启动服务失败: {e}")
        raise HTTPException(status_code=500, detail=f"启动服务失败: {str(e)}")

@app.post("/stop")
async def stop_service():
    """
    停止定时调度服务
    
    Returns:
        停止结果
    """
    global schedule_service
    
    try:
        if not schedule_service or not schedule_service.is_running:
            return {
                "code": 0,
                "message": "服务未在运行",
                "data": {"status": "stopped"}
            }
        
        schedule_service.stop()
        
        return {
            "code": 0,
            "message": "服务停止成功",
            "data": {"status": "stopped"}
        }
        
    except Exception as e:
        logger.error(f"停止服务失败: {e}")
        raise HTTPException(status_code=500, detail=f"停止服务失败: {str(e)}")

@app.get("/status")
async def get_status():
    """
    获取服务状态
    
    Returns:
        服务状态信息
    """
    global schedule_service
    
    try:
        if not schedule_service:
            return {
                "code": 0,
                "message": "服务未初始化",
                "data": {"status": "not_initialized"}
            }
        
        status = schedule_service.get_status()
        
        return {
            "code": 0,
            "message": "获取状态成功",
            "data": status
        }
        
    except Exception as e:
        logger.error(f"获取状态失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取状态失败: {str(e)}")

@app.post("/run_once")
async def run_once(request: RunOnceRequest):
    """
    手动执行一次知识库增强任务
    
    Args:
        request: 执行请求参数
        
    Returns:
        执行结果
    """
    try:
        # 创建临时服务实例执行任务
        temp_service = ScheduleService(request.environment)
        result = temp_service.run_once()
        temp_service.stop()
        
        return {
            "code": 0,
            "message": "手动执行完成",
            "data": result
        }
        
    except Exception as e:
        logger.error(f"手动执行失败: {e}")
        raise HTTPException(status_code=500, detail=f"手动执行失败: {str(e)}")

def run_cli():
    """命令行接口"""
    parser = argparse.ArgumentParser(description="品牌/产品知识库定时增强服务")
    parser.add_argument("--environment", "-e", choices=["test", "prod"], default="test",
                       help="运行环境 (默认: test)")
    parser.add_argument("--interval", "-i", type=int, default=1,
                       help="执行间隔（小时） (默认: 1)")
    parser.add_argument("--no-immediate", action="store_true",
                       help="不立即执行第一次任务")
    parser.add_argument("--host", default="0.0.0.0",
                       help="API服务监听地址 (默认: 0.0.0.0)")
    parser.add_argument("--port", "-p", type=int, default=8001,
                       help="API服务监听端口 (默认: 8001)")
    parser.add_argument("--api-only", action="store_true",
                       help="仅启动API服务，不启动定时任务")
    
    args = parser.parse_args()
    
    if args.api_only:
        # 仅启动API服务
        logger.info(f"启动API服务: {args.host}:{args.port}")
        uvicorn.run(app, host=args.host, port=args.port)
    else:
        # 启动定时服务
        logger.info(f"启动定时服务，环境: {args.environment}, 间隔: {args.interval}小时")
        
        try:
            schedule_service = ScheduleService(args.environment)
            schedule_service.start(
                interval_hours=args.interval,
                start_immediately=not args.no_immediate
            )
        except KeyboardInterrupt:
            logger.info("收到中断信号，停止服务")
            if schedule_service:
                schedule_service.stop()
        except Exception as e:
            logger.error(f"服务运行失败: {e}")
            sys.exit(1)

if __name__ == "__main__":
    run_cli()
