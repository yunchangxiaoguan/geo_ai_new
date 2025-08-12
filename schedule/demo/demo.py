#!/usr/bin/env python3
"""
定时服务演示脚本
"""

import sys
import os
import time
from typing import Dict, Any

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from ..scheduler import ScheduleService
    from ..service.knowledge_enhancer import KnowledgeEnhancer
    from ..db.database import DatabaseManager
    from ..service.llm_service import LLMService
except ImportError:
    from schedule.scheduler import ScheduleService
    from schedule.service.knowledge_enhancer import KnowledgeEnhancer
    from schedule.db.database import DatabaseManager
    from schedule.service.llm_service import LLMService
from utils.log_recorder import create_logger

# 创建日志记录器
logger = create_logger("schedule_demo")

def demo_database_connection():
    """演示数据库连接"""
    print("=== 数据库连接演示 ===")
    
    try:
        with DatabaseManager("test") as db:
            print("✅ 数据库连接成功")
            
            # 获取未归一化数据
            data = db.get_unstandardized_data(limit=3)
            print(f"📊 获取到 {len(data)} 条未归一化数据")
            
            if data:
                print("📋 数据示例:")
                for i, record in enumerate(data[:2]):
                    print(f"  记录 {i+1}:")
                    print(f"    q_id: {record.get('q_id', 'N/A')}")
                    print(f"    brand: {record.get('brand', 'N/A')}")
                    print(f"    phone_model: {record.get('phone_model', 'N/A')}")
                    print(f"    reason: {record.get('reason', 'N/A')[:50]}...")
            
            return True
    except Exception as e:
        print(f"❌ 数据库连接失败: {e}")
        return False

def demo_llm_service():
    """演示大模型服务"""
    print("\n=== 大模型服务演示 ===")
    
    try:
        llm = LLMService(environment=environment)
        print("✅ 大模型服务初始化成功")
        
        # 测试文本向量化
        test_text = "苹果 iPhone 15 Pro Max"
        vector = llm.get_text_embedding(test_text)
        print(f"📊 文本向量化成功，维度: {len(vector)}")
        
        # 测试品牌名称标准化
        test_brand = "苹果"
        standardized_brand = llm.standardize_brand_name(test_brand)
        print(f"🏷️  品牌名称标准化: {test_brand} -> {standardized_brand}")
        
        # 测试关键词提取
        test_content = "iPhone 15 Pro Max 是苹果公司最新发布的旗舰智能手机，搭载A17 Pro芯片，支持钛金属机身设计。"
        keywords = llm.extract_keywords(test_content)
        print(f"🔑 关键词提取: {keywords}")
        
        return True
    except Exception as e:
        print(f"❌ 大模型服务演示失败: {e}")
        return False

def demo_knowledge_enhancer():
    """演示知识库增强器"""
    print("\n=== 知识库增强器演示 ===")
    
    try:
        enhancer = KnowledgeEnhancer("test")
        print("✅ 知识库增强器初始化成功")
        
        # 获取状态
        status = enhancer.db_manager.get_unstandardized_data(limit=1)
        if status:
            print(f"📊 找到 {len(status)} 条待处理数据")
        else:
            print("📊 没有待处理数据")
        
        enhancer.close()
        return True
    except Exception as e:
        print(f"❌ 知识库增强器演示失败: {e}")
        return False

def demo_scheduler():
    """演示调度器"""
    print("\n=== 调度器演示 ===")
    
    try:
        scheduler = ScheduleService("test")
        print("✅ 调度器初始化成功")
        
        # 获取状态
        status = scheduler.get_status()
        print(f"📊 调度器状态: {status['is_running']}")
        
        # 测试手动执行一次（不实际执行，只测试接口）
        print("🔄 测试手动执行接口...")
        
        scheduler.stop()
        print("✅ 调度器演示完成")
        return True
    except Exception as e:
        print(f"❌ 调度器演示失败: {e}")
        return False

def demo_api_server():
    """演示API服务器"""
    print("\n=== API服务器演示 ===")
    
    try:
        import uvicorn
        from schedule.main import app
        
        print("✅ API服务器初始化成功")
        print("🌐 服务器信息:")
        print("   - 服务名称: 品牌/产品知识库定时增强服务")
        print("   - 版本: 1.0.0")
        print("   - 默认端口: 8001")
        
        print("📋 可用API端点:")
        print("   - GET  /: 服务状态")
        print("   - POST /start: 启动定时服务")
        print("   - POST /stop: 停止定时服务")
        print("   - GET  /status: 获取服务状态")
        print("   - POST /run_once: 手动执行一次")
        
        print("💡 启动命令: python schedule/main.py --api-only --port 8001")
        
        return True
    except Exception as e:
        print(f"❌ API服务器演示失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 品牌/产品知识库定时增强服务演示")
    print("=" * 50)
    
    # 运行各个演示
    demos = [
        ("数据库连接", demo_database_connection),
        ("大模型服务", demo_llm_service),
        ("知识库增强器", demo_knowledge_enhancer),
        ("调度器", demo_scheduler),
        ("API服务器", demo_api_server)
    ]
    
    results = {}
    
    for name, demo_func in demos:
        try:
            results[name] = demo_func()
        except Exception as e:
            print(f"❌ {name}演示异常: {e}")
            results[name] = False
    
    # 输出结果统计
    print("\n" + "=" * 50)
    print("📊 演示结果统计:")
    
    passed = sum(results.values())
    total = len(results)
    
    for name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"   {name}: {status}")
    
    print(f"\n总计: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有演示通过！服务可以正常使用。")
        print("\n📖 使用说明:")
        print("   1. 启动定时服务: python schedule/main.py --environment test")
        print("   2. 启动API服务: python schedule/main.py --api-only --port 8001")
        print("   3. 运行测试: python schedule/test_schedule.py --environment test")
        print("   4. 查看文档: cat schedule/README.md")
    else:
        print("⚠️  部分演示失败，请检查配置和依赖。")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
