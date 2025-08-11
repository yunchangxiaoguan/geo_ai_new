"""
定时服务配置文件
"""

import os
from typing import Dict, Any

class ScheduleConfig:
    """定时服务配置类"""
    
    # 环境配置
    ENVIRONMENT = os.getenv("SCHEDULE_ENVIRONMENT", "test")
    
    # 数据库配置
    DATABASE_CONFIG = {
        "test": {
            "qdrant": {
                "host": "http://192.168.67.131:6333"
            },
            "doris": {
                "host": "192.168.67.140",
                "port": 9030,
                "user": "mf_data_product_test",
                "password": "data_product@create",
                "database": "bfd_geo_data_v1"
            }
        },
        "prod": {
            "qdrant": {
                "host": "http://192.168.67.191:6333"
            },
            "doris": {
                "host": "192.168.67.140",
                "port": 9030,
                "user": "data_product",
                "password": "data_product@create",
                "database": "bfd_geo_data_v1"
            }
        }
    }
    
    # 大模型配置
    LLM_CONFIG = {
        "ark_api_key": "381fb370-0514-4b27-931e-6de4bf77fdd6",
        "model": "bot-20250328114349-fc2h4",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3/bots"
    }
    
    # Qdrant配置
    QDRANT_CONFIG = {
        "collection_name": "mf_data_collection-2025",
        "vector_size": 768,
        "shard_number": 12,
        "replication_factor": 2,
        "similarity_threshold": 0.8
    }
    
    # 任务配置
    TASK_CONFIG = {
        "default_interval_hours": 6,
        "batch_size": 50,
        "max_retries": 3,
        "retry_delay_seconds": 60,
        "api_rate_limit_delay": 0.5
    }
    
    # 日志配置
    LOG_CONFIG = {
        "level": "INFO",
        "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        "file_rotation": "midnight",
        "backup_count": 7
    }
    
    # API配置
    API_CONFIG = {
        "host": "0.0.0.0",
        "port": 8001,
        "workers": 1
    }
    
    @classmethod
    def get_database_config(cls, environment: str = None) -> Dict[str, Any]:
        """
        获取数据库配置
        
        Args:
            environment: 环境类型，如果为None则使用默认环境
            
        Returns:
            数据库配置
        """
        env = environment or cls.ENVIRONMENT
        return cls.DATABASE_CONFIG.get(env, cls.DATABASE_CONFIG["test"])
    
    @classmethod
    def get_qdrant_config(cls) -> Dict[str, Any]:
        """
        获取Qdrant配置
        
        Returns:
            Qdrant配置
        """
        return cls.QDRANT_CONFIG
    
    @classmethod
    def get_llm_config(cls) -> Dict[str, Any]:
        """
        获取大模型配置
        
        Returns:
            大模型配置
        """
        return cls.LLM_CONFIG
    
    @classmethod
    def get_task_config(cls) -> Dict[str, Any]:
        """
        获取任务配置
        
        Returns:
            任务配置
        """
        return cls.TASK_CONFIG
    
    @classmethod
    def get_log_config(cls) -> Dict[str, Any]:
        """
        获取日志配置
        
        Returns:
            日志配置
        """
        return cls.LOG_CONFIG
    
    @classmethod
    def get_api_config(cls) -> Dict[str, Any]:
        """
        获取API配置
        
        Returns:
            API配置
        """
        return cls.API_CONFIG
