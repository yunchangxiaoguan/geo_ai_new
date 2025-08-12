#!/usr/bin/env python3
"""
定时服务测试文件
"""

import sys
import os
import asyncio
import logging
from typing import Dict, Any

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from schedule.db.database import DatabaseManager
    from schedule.service.llm_service import LLMService
    from schedule.service.knowledge_enhancer import KnowledgeEnhancer
    from schedule.scheduler import ScheduleService
    from utils.log_recorder import create_logger
except ImportError:
    # 如果作为独立脚本运行，尝试相对导入
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from db.database import DatabaseManager
    from service.llm_service import LLMService
    from service.knowledge_enhancer import KnowledgeEnhancer
    from scheduler import ScheduleService
    from utils.log_recorder import create_logger

# 创建测试日志记录器
logger = create_logger("schedule_test")

class ScheduleTester:
    """定时服务测试类"""
    
    def __init__(self, environment: str = "test"):
        """
        初始化测试器
        
        Args:
            environment: 测试环境
        """
        self.environment = environment
        logger.info(f"初始化测试器，环境: {environment}")
    
    def test_database_connection(self) -> bool:
        """
        测试数据库连接
        
        Returns:
            连接是否成功
        """
        logger.info("测试数据库连接...")
        
        try:
            with DatabaseManager(self.environment) as db:
                # 测试Doris连接
                unstandardized_data = db.get_unstandardized_data(limit=5)
                logger.info(f"Doris连接测试成功，获取到 {len(unstandardized_data)} 条数据")
                
                # 测试Qdrant连接
                collections = db.qdrant_client.get_collections()
                logger.info(f"Qdrant连接测试成功，集合数量: {len(collections.collections)}")
                
                return True
                
        except Exception as e:
            logger.error(f"数据库连接测试失败: {e}")
            return False
    
    def test_llm_service(self) -> bool:
        """
        测试大模型服务
        
        Returns:
            测试是否成功
        """
        logger.info("测试大模型服务...")
        
        try:
            llm = LLMService(environment=self.environment)
            
            # 测试文本向量化
            test_text = "测试文本"
            vector = llm.get_text_embedding(test_text)
            logger.info(f"文本向量化测试成功，向量维度: {len(vector)}")
            
            # 测试品牌名称标准化
            test_brand = "苹果"
            standardized_brand = llm.standardize_brand_name(test_brand)
            logger.info(f"品牌名称标准化测试成功: {test_brand} -> {standardized_brand}")
            
            # 测试关键词提取
            test_content = "这是一个测试内容，用于验证关键词提取功能"
            keywords = llm.extract_keywords(test_content)
            logger.info(f"关键词提取测试成功: {keywords}")
            
            return True
            
        except Exception as e:
            logger.error(f"大模型服务测试失败: {e}")
            return False
    
    def test_knowledge_enhancer(self) -> bool:
        """
        测试知识库增强器
        
        Returns:
            测试是否成功
        """
        logger.info("测试知识库增强器...")
        
        try:
            enhancer = KnowledgeEnhancer(self.environment)
            
            # 测试处理未归一化数据
            result = enhancer.process_unstandardized_data(batch_size=2)
            logger.info(f"知识库增强器测试成功: {result}")
            
            enhancer.close()
            return True
            
        except Exception as e:
            logger.error(f"知识库增强器测试失败: {e}")
            return False
    
    def test_scheduler(self) -> bool:
        """
        测试调度器
        
        Returns:
            测试是否成功
        """
        logger.info("测试调度器...")
        
        try:
            scheduler = ScheduleService(self.environment)
            
            # 测试获取状态
            status = scheduler.get_status()
            logger.info(f"调度器状态测试成功: {status}")
            
            # 测试手动执行一次
            result = scheduler.run_once()
            logger.info(f"手动执行测试成功: {result}")
            
            scheduler.stop()
            return True
            
        except Exception as e:
            logger.error(f"调度器测试失败: {e}")
            return False
    
    def test_full_pipeline(self) -> bool:
        """
        测试完整流程
        
        Returns:
            测试是否成功
        """
        logger.info("测试完整流程...")
        
        try:
            # 创建知识库增强器
            enhancer = KnowledgeEnhancer(self.environment)
            
            # 获取少量未归一化数据
            unstandardized_data = enhancer.db_manager.get_unstandardized_data(limit=1)
            
            if not unstandardized_data:
                logger.warning("没有未归一化数据，跳过完整流程测试")
                enhancer.close()
                return True
            
            # 处理第一条数据
            data = unstandardized_data[0]
            result = enhancer._process_single_record(data)
            
            logger.info(f"完整流程测试成功: {result}")
            
            enhancer.close()
            return True
            
        except Exception as e:
            logger.error(f"完整流程测试失败: {e}")
            return False
    
    def run_all_tests(self) -> Dict[str, bool]:
        """
        运行所有测试
        
        Returns:
            测试结果字典
        """
        logger.info("开始运行所有测试...")
        
        test_results = {}
        
        # 测试数据库连接
        test_results["database_connection"] = self.test_database_connection()
        
        # 测试大模型服务
        test_results["llm_service"] = self.test_llm_service()
        
        # 测试知识库增强器
        test_results["knowledge_enhancer"] = self.test_knowledge_enhancer()
        
        # 测试调度器
        test_results["scheduler"] = self.test_scheduler()
        
        # 测试完整流程
        test_results["full_pipeline"] = self.test_full_pipeline()
        
        # 统计结果
        passed = sum(test_results.values())
        total = len(test_results)
        
        logger.info(f"测试完成: {passed}/{total} 通过")
        
        for test_name, result in test_results.items():
            status = "通过" if result else "失败"
            logger.info(f"  {test_name}: {status}")
        
        return test_results

def run_all_schedule_tests(environment: str = "test") -> bool:
    """
    运行所有定时服务测试
    
    Args:
        environment: 测试环境
        
    Returns:
        是否所有测试都通过
    """
    tester = ScheduleTester(environment)
    results = tester.run_all_tests()
    
    passed = sum(results.values())
    total = len(results)
    
    print(f"\n测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("✅ 所有测试通过")
        return True
    else:
        print("❌ 部分测试失败")
        return False

def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="定时服务测试")
    parser.add_argument("--environment", "-e", choices=["test", "prod"], default="test",
                       help="测试环境 (默认: test)")
    parser.add_argument("--test", "-t", choices=["all", "db", "llm", "enhancer", "scheduler", "pipeline"],
                       default="all", help="测试类型 (默认: all)")
    
    args = parser.parse_args()
    
    tester = ScheduleTester(args.environment)
    
    if args.test == "all":
        results = tester.run_all_tests()
    elif args.test == "db":
        results = {"database_connection": tester.test_database_connection()}
    elif args.test == "llm":
        results = {"llm_service": tester.test_llm_service()}
    elif args.test == "enhancer":
        results = {"knowledge_enhancer": tester.test_knowledge_enhancer()}
    elif args.test == "scheduler":
        results = {"scheduler": tester.test_scheduler()}
    elif args.test == "pipeline":
        results = {"full_pipeline": tester.test_full_pipeline()}
    
    # 输出结果
    passed = sum(results.values())
    total = len(results)
    
    print(f"\n测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("✅ 所有测试通过")
        sys.exit(0)
    else:
        print("❌ 部分测试失败")
        sys.exit(1)

if __name__ == "__main__":
    main()
