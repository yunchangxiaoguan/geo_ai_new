"""
品牌/产品知识库定时增强服务包
"""

__version__ = "1.0.0"
__author__ = "GEO AI Team"
__description__ = "自动处理品牌/产品数据归一化和知识库增强的定时服务"

from .scheduler import ScheduleService
from .service.knowledge_enhancer import KnowledgeEnhancer
from .db.database import DatabaseManager
from .service.llm_service import LLMService
from .config.config import ScheduleConfig

# 测试相关导入（可选）
try:
    from .test import (
        test_prompt_loader,
        test_prompt_functions,
        test_database_query,
        test_enhancement_logic,
        ScheduleTester,
        run_all_prompt_tests,
        run_all_logic_tests,
        run_all_schedule_tests
    )
    TEST_AVAILABLE = True
except ImportError:
    TEST_AVAILABLE = False

__all__ = [
    "ScheduleService",
    "KnowledgeEnhancer", 
    "DatabaseManager",
    "LLMService",
    "ScheduleConfig"
]

# 如果测试可用，添加到导出列表
if TEST_AVAILABLE:
    __all__.extend([
        "test_prompt_loader",
        "test_prompt_functions", 
        "test_database_query",
        "test_enhancement_logic",
        "ScheduleTester",
        "run_all_prompt_tests",
        "run_all_logic_tests",
        "run_all_schedule_tests"
    ])
