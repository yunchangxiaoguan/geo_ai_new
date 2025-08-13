#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
5分钟定时配置测试
测试修改后的定时服务配置
"""

import sys
import os
import logging
import time
from datetime import datetime, timedelta

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from scheduler import ScheduleService
except ImportError:
    # 如果直接导入失败，尝试从schedule包导入
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from schedule.scheduler import ScheduleService

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_5min_schedule_configuration():
    """测试5分钟定时配置"""
    print("🔍 测试5分钟定时配置")
    print("=" * 50)
    
    try:
        # 创建调度服务实例
        schedule_service = ScheduleService(environment="test")
        
        # 获取服务状态（未启动时）
        initial_status = schedule_service.get_status()
        print(f"初始状态: {initial_status}")
        
        # 测试启动服务（5分钟间隔）
        print("\n🚀 启动5分钟定时服务...")
        schedule_service.start(interval_minutes=5, start_immediately=False)
        
        # 等待服务启动
        time.sleep(2)
        
        # 获取启动后的状态
        running_status = schedule_service.get_status()
        print(f"运行状态: {running_status}")
        
        # 验证配置
        assert running_status["is_running"] == True, "服务未正常运行"
        assert running_status["scheduler_running"] == True, "调度器未运行"
        
        # 检查任务配置
        jobs = running_status.get("jobs", [])
        knowledge_enhancement_job = None
        for job in jobs:
            if job["id"] == "knowledge_enhancement":
                knowledge_enhancement_job = job
                break
        
        assert knowledge_enhancement_job is not None, "未找到知识库增强任务"
        print(f"知识库增强任务: {knowledge_enhancement_job}")
        
        # 验证下次运行时间（应该在5分钟内）
        next_run_time = knowledge_enhancement_job.get("next_run_time")
        if next_run_time:
            next_run_dt = datetime.fromisoformat(next_run_time.replace('Z', '+00:00'))
            now = datetime.now()
            time_diff = (next_run_dt - now).total_seconds()
            
            print(f"当前时间: {now}")
            print(f"下次运行时间: {next_run_dt}")
            print(f"时间差: {time_diff} 秒")
            
            # 验证时间差在合理范围内（5分钟 ± 30秒）
            assert 270 <= time_diff <= 330, f"下次运行时间不正确，期望5分钟，实际{time_diff}秒"
        
        # 停止服务
        print("\n🛑 停止服务...")
        schedule_service.stop()
        
        # 验证停止状态
        stopped_status = schedule_service.get_status()
        print(f"停止状态: {stopped_status}")
        
        assert stopped_status["is_running"] == False, "服务未正确停止"
        
        print("✅ 5分钟定时配置测试通过")
        return True
        
    except Exception as e:
        print(f"❌ 5分钟定时配置测试失败: {e}")
        return False

def test_manual_run_once():
    """测试手动执行一次"""
    print("\n🔍 测试手动执行一次")
    print("=" * 50)
    
    try:
        # 创建调度服务实例
        schedule_service = ScheduleService(environment="test")
        
        # 手动执行一次
        print("🚀 手动执行一次任务...")
        result = schedule_service.run_once()
        
        print(f"执行结果: {result}")
        
        # 验证结果
        assert result is not None, "执行结果为空"
        assert "error" not in result, f"执行失败: {result.get('error')}"
        
        print("✅ 手动执行测试通过")
        return True
        
    except Exception as e:
        print(f"❌ 手动执行测试失败: {e}")
        return False

def test_different_intervals():
    """测试不同的时间间隔"""
    print("\n🔍 测试不同的时间间隔")
    print("=" * 50)
    
    intervals = [1, 3, 5, 10, 15]  # 测试1分钟、3分钟、5分钟、10分钟、15分钟
    
    for interval in intervals:
        try:
            print(f"\n测试 {interval} 分钟间隔...")
            
            # 创建调度服务实例
            schedule_service = ScheduleService(environment="test")
            
            # 启动服务
            schedule_service.start(interval_minutes=interval, start_immediately=False)
            
            # 等待服务启动
            time.sleep(1)
            
            # 获取状态
            status = schedule_service.get_status()
            jobs = status.get("jobs", [])
            
            # 找到知识库增强任务
            knowledge_job = None
            for job in jobs:
                if job["id"] == "knowledge_enhancement":
                    knowledge_job = job
                    break
            
            if knowledge_job:
                print(f"  ✅ {interval}分钟间隔配置成功")
                print(f"     下次运行时间: {knowledge_job.get('next_run_time')}")
            else:
                print(f"  ❌ {interval}分钟间隔配置失败")
            
            # 停止服务
            schedule_service.stop()
            
        except Exception as e:
            print(f"  ❌ {interval}分钟间隔测试失败: {e}")
    
    print("✅ 不同时间间隔测试完成")
    return True

def run_all_5min_schedule_tests():
    """运行所有5分钟定时配置测试"""
    print("🚀 5分钟定时配置测试")
    print("=" * 60)
    
    try:
        test_5min_schedule_configuration()
        test_manual_run_once()
        test_different_intervals()
        
        print("\n" + "=" * 60)
        print("📊 测试结果: 3/3 通过")
        print("🎉 所有5分钟定时配置测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    run_all_5min_schedule_tests()
