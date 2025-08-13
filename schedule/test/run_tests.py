#!/usr/bin/env python3
"""
测试运行器脚本
可以运行所有测试或特定测试模块
"""

import sys
import os
import argparse
import logging
from typing import List, Dict, Any

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from schedule.test import (
        run_all_prompt_tests,
        run_all_logic_tests,
        run_all_schedule_tests,
        run_all_update_tests,
        run_all_token_monitor_tests,
        ScheduleTester
    )
except ImportError:
    # 如果作为独立脚本运行，尝试相对导入
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from test import (
        run_all_prompt_tests,
        run_all_logic_tests,
        run_all_schedule_tests,
        run_all_update_tests,
        run_all_token_monitor_tests,
        ScheduleTester
    )

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def run_prompt_tests() -> bool:
    """运行提示词相关测试"""
    print("🚀 运行提示词测试")
    print("=" * 60)
    return run_all_prompt_tests()

def run_logic_tests() -> bool:
    """运行逻辑相关测试"""
    print("🚀 运行逻辑测试")
    print("=" * 60)
    return run_all_logic_tests()

def run_schedule_tests(environment: str = "test") -> bool:
    """运行定时服务测试"""
    print("🚀 运行定时服务测试")
    print("=" * 60)
    return run_all_schedule_tests(environment)

def run_update_tests() -> bool:
    """运行更新逻辑测试"""
    print("🚀 运行更新逻辑测试")
    print("=" * 60)
    return run_all_update_tests()

def run_token_monitor_tests() -> bool:
    """运行Token监控测试"""
    print("🚀 运行Token监控测试")
    print("=" * 60)
    return run_all_token_monitor_tests()

def run_all_tests(environment: str = "test") -> Dict[str, bool]:
    """运行所有测试"""
    print("🚀 运行所有测试")
    print("=" * 60)
    
    results = {}
    
    # 运行提示词测试
    print("\n📝 1. 提示词测试")
    results['prompt_tests'] = run_prompt_tests()
    
    # 运行逻辑测试
    print("\n🧠 2. 逻辑测试")
    results['logic_tests'] = run_logic_tests()
    
    # 运行定时服务测试
    print("\n⏰ 3. 定时服务测试")
    results['schedule_tests'] = run_schedule_tests(environment)
    
    # 运行更新逻辑测试
    print("\n🔄 4. 更新逻辑测试")
    results['update_tests'] = run_update_tests()
    
    # 运行Token监控测试
    print("\n📊 5. Token监控测试")
    results['token_monitor_tests'] = run_token_monitor_tests()
    
    return results

def print_test_summary(results: Dict[str, bool]):
    """打印测试结果摘要"""
    print("\n" + "=" * 60)
    print("📊 测试结果摘要")
    print("=" * 60)
    
    total_tests = len(results)
    passed_tests = sum(1 for result in results.values() if result)
    failed_tests = total_tests - passed_tests
    
    print(f"总测试模块数: {total_tests}")
    print(f"通过: {passed_tests}")
    print(f"失败: {failed_tests}")
    
    print("\n详细结果:")
    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"  {test_name}: {status}")
    
    if failed_tests == 0:
        print("\n🎉 所有测试都通过了！")
        return True
    else:
        print(f"\n⚠️  有 {failed_tests} 个测试模块失败")
        return False

def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="运行定时服务测试")
    parser.add_argument(
        "--test-type",
        choices=["prompt", "logic", "schedule", "update", "token_monitor", "all"],
        default="all",
        help="测试类型 (默认: all)"
    )
    parser.add_argument(
        "--environment",
        choices=["test", "prod"],
        default="test",
        help="测试环境 (默认: test)"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="详细输出"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    print(f"🔧 测试环境: {args.environment}")
    print(f"📋 测试类型: {args.test_type}")
    
    try:
        if args.test_type == "prompt":
            success = run_prompt_tests()
            results = {"prompt_tests": success}
        elif args.test_type == "logic":
            success = run_logic_tests()
            results = {"logic_tests": success}
        elif args.test_type == "schedule":
            success = run_schedule_tests(args.environment)
            results = {"schedule_tests": success}
        elif args.test_type == "update":
            success = run_update_tests()
            results = {"update_tests": success}
        elif args.test_type == "token_monitor":
            success = run_token_monitor_tests()
            results = {"token_monitor_tests": success}
        else:  # all
            results = run_all_tests(args.environment)
        
        overall_success = print_test_summary(results)
        sys.exit(0 if overall_success else 1)
        
    except KeyboardInterrupt:
        print("\n⚠️  测试被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ 测试运行失败: {e}")
        logger.exception("测试运行异常")
        sys.exit(1)

if __name__ == "__main__":
    main()
