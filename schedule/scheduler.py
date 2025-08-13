import logging
import signal
import sys
from datetime import datetime
from typing import Dict, Any, Optional
import time

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

try:
    from .service.knowledge_enhancer import KnowledgeEnhancer
except ImportError:
    from schedule.service.knowledge_enhancer import KnowledgeEnhancer
from utils.log_recorder import create_logger

logger = create_logger("schedule_scheduler")

class ScheduleService:
    """定时调度服务，负责管理知识库增强的定时任务"""
    
    def __init__(self, environment: str = "test"):
        """
        初始化定时调度服务
        
        Args:
            environment: 环境类型，"test" 或 "prod"
        """
        self.environment = environment
        self.scheduler = BackgroundScheduler()
        self.enhancer = None
        self.is_running = False
        
        # 设置信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def start(self, interval_minutes: int = 5, start_immediately: bool = True):
        """
        启动定时调度服务
        
        Args:
            interval_minutes: 执行间隔（分钟）
            start_immediately: 是否立即执行一次
        """
        try:
            logger.info(f"启动定时调度服务，环境: {self.environment}, 间隔: {interval_minutes}分钟")
            
            # 初始化知识库增强器
            self.enhancer = KnowledgeEnhancer(self.environment)
            
            # 添加定时任务
            self.scheduler.add_job(
                func=self._run_enhancement_task,
                trigger=IntervalTrigger(minutes=interval_minutes),
                id='knowledge_enhancement',
                name='知识库增强任务',
                args=[interval_minutes],
                replace_existing=True
            )
            
            # 添加每日统计任务
            self.scheduler.add_job(
                func=self._run_daily_stats,
                trigger=CronTrigger(hour=2, minute=0),  # 每天凌晨2点执行
                id='daily_stats',
                name='每日统计任务',
                replace_existing=True
            )
            
            # 启动调度器
            self.scheduler.start()
            self.is_running = True
            
            logger.info("定时调度服务启动成功")
            
            # 如果要求立即执行
            if start_immediately:
                logger.info("立即执行一次知识库增强任务")
                # 在后台线程中执行，避免阻塞
                import threading
                def run_immediately():
                    try:
                        self._run_enhancement_task(interval_minutes)
                    except Exception as e:
                        logger.error(f"立即执行任务失败: {e}")
                
                thread = threading.Thread(target=run_immediately, daemon=True)
                thread.start()
            
            # 不在主线程中保持运行，让调度器在后台运行
            logger.info("定时调度服务已在后台启动")
            
        except Exception as e:
            logger.error(f"启动定时调度服务失败: {e}")
            self.stop()
            raise
    
    def _run_enhancement_task(self, interval_minutes: int):
        """
        执行知识库增强任务
        
        Args:
            interval_minutes: 执行间隔（分钟）
        """
        try:
            logger.info(f"开始执行知识库增强任务，时间: {datetime.now()}")
            
            if not self.enhancer:
                logger.error("知识库增强器未初始化")
                return
            
            # 执行增强任务（传入小时数，保持兼容性）
            interval_hours = interval_minutes / 60.0
            result = self.enhancer.run_scheduled_enhancement(interval_hours)
            
            # 记录执行结果
            self._log_execution_result(result)
            
            logger.info(f"知识库增强任务执行完成: {result}")
            
        except Exception as e:
            logger.error(f"执行知识库增强任务失败: {e}")
            self._log_error("enhancement_task", str(e))
    
    def _run_daily_stats(self):
        """执行每日统计任务"""
        try:
            logger.info(f"开始执行每日统计任务，时间: {datetime.now()}")
            
            # 这里可以添加每日统计逻辑
            # 例如：统计处理数据量、成功率、错误率等
            
            stats = {
                "timestamp": datetime.now().isoformat(),
                "environment": self.environment,
                "type": "daily_stats",
                "message": "每日统计任务执行完成"
            }
            
            logger.info(f"每日统计任务执行完成: {stats}")
            
        except Exception as e:
            logger.error(f"执行每日统计任务失败: {e}")
            self._log_error("daily_stats", str(e))
    
    def _log_execution_result(self, result: Dict[str, Any]):
        """
        记录执行结果
        
        Args:
            result: 执行结果
        """
        try:
            # 这里可以将执行结果保存到数据库或文件
            # 目前只是记录到日志
            logger.info(f"执行结果记录: {result}")
        except Exception as e:
            logger.error(f"记录执行结果失败: {e}")
    
    def _log_error(self, task_type: str, error_message: str):
        """
        记录错误信息
        
        Args:
            task_type: 任务类型
            error_message: 错误信息
        """
        try:
            error_log = {
                "timestamp": datetime.now().isoformat(),
                "environment": self.environment,
                "task_type": task_type,
                "error": error_message
            }
            logger.error(f"任务执行错误: {error_log}")
        except Exception as e:
            logger.error(f"记录错误信息失败: {e}")
    
    def _keep_alive(self):
        """保持服务运行"""
        try:
            while self.is_running:
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("收到中断信号，准备停止服务")
            self.stop()
    
    def _signal_handler(self, signum, frame):
        """信号处理器"""
        logger.info(f"收到信号 {signum}，准备停止服务")
        self.stop()
        sys.exit(0)
    
    def stop(self):
        """停止定时调度服务"""
        try:
            logger.info("停止定时调度服务")
            
            # 停止调度器
            if self.scheduler.running:
                self.scheduler.shutdown(wait=False)
            
            # 关闭知识库增强器
            if self.enhancer:
                self.enhancer.close()
            
            self.is_running = False
            logger.info("定时调度服务已停止")
            
        except Exception as e:
            logger.error(f"停止定时调度服务失败: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """
        获取服务状态
        
        Returns:
            服务状态信息
        """
        try:
            jobs = []
            for job in self.scheduler.get_jobs():
                jobs.append({
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time.isoformat() if job.next_run_time else None,
                    "trigger": str(job.trigger)
                })
            
            return {
                "is_running": self.is_running,
                "environment": self.environment,
                "scheduler_running": self.scheduler.running,
                "jobs": jobs,
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            logger.error(f"获取服务状态失败: {e}")
            return {
                "is_running": self.is_running,
                "environment": self.environment,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def run_once(self) -> Dict[str, Any]:
        """
        手动执行一次知识库增强任务
        
        Returns:
            执行结果
        """
        try:
            logger.info("手动执行知识库增强任务")
            
            if not self.enhancer:
                self.enhancer = KnowledgeEnhancer(self.environment)
            
            # 使用默认的5分钟间隔对应的小时数
            result = self.enhancer.run_scheduled_enhancement(5/60.0)
            
            logger.info(f"手动执行完成: {result}")
            return result
            
        except Exception as e:
            logger.error(f"手动执行失败: {e}")
            return {
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }
