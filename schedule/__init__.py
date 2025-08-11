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

__all__ = [
    "ScheduleService",
    "KnowledgeEnhancer", 
    "DatabaseManager",
    "LLMService",
    "ScheduleConfig"
]
