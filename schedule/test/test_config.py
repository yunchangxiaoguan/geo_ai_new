#!/usr/bin/env python3
"""
测试配置文件
管理测试相关的设置和常量
"""

import os
from typing import Dict, Any

class TestConfig:
    """测试配置类"""
    
    # 测试环境配置
    TEST_ENVIRONMENT = "test"
    PROD_ENVIRONMENT = "prod"
    
    # 测试数据配置
    TEST_DATA = {
        "brands": [
            "Apple",
            "华为", 
            "三星",
            "小米",
            "OPPO",
            "vivo",
            "一加",
            "魅族"
        ],
        "products": [
            "iPhone 15 Pro",
            "P60 Pro",
            "Galaxy S24",
            "小米14",
            "OPPO Find X7",
            "vivo X100",
            "OnePlus 12",
            "魅族21"
        ],
        "test_records": [
            {
                'q_id': 'test_001',
                'phone_model': 'iPhone 15 Pro',
                'brand': 'Apple',
                'reason': '高端智能手机',
                'is_standard_brand': 0,
                'is_standard_product': 0
            },
            {
                'q_id': 'test_002',
                'phone_model': 'P60',
                'brand': '华为',
                'reason': '拍照旗舰',
                'is_standard_brand': 1,
                'is_standard_product': 0
            },
            {
                'q_id': 'test_003',
                'phone_model': 'Galaxy S24',
                'brand': '三星',
                'reason': '安卓旗舰',
                'is_standard_brand': 0,
                'is_standard_product': 1
            }
        ]
    }
    
    # 测试超时配置
    TIMEOUTS = {
        "database_connection": 10,  # 数据库连接超时（秒）
        "llm_request": 30,          # LLM请求超时（秒）
        "vector_search": 15,        # 向量搜索超时（秒）
        "test_execution": 300       # 测试执行超时（秒）
    }
    
    # 测试限制配置
    LIMITS = {
        "max_test_records": 10,     # 最大测试记录数
        "max_vector_results": 5,    # 最大向量搜索结果数
        "max_llm_requests": 3       # 最大LLM请求数（避免过度调用）
    }
    
    # 日志配置
    LOG_CONFIG = {
        "level": "INFO",
        "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        "file": "test.log"
    }
    
    # 测试标记
    TEST_MARKS = {
        "slow": "标记为慢速测试",
        "integration": "标记为集成测试", 
        "unit": "标记为单元测试",
        "api": "标记为API测试"
    }
    
    @classmethod
    def get_test_data(cls, data_type: str) -> Any:
        """获取测试数据"""
        return cls.TEST_DATA.get(data_type, [])
    
    @classmethod
    def get_timeout(cls, timeout_type: str) -> int:
        """获取超时配置"""
        return cls.TIMEOUTS.get(timeout_type, 30)
    
    @classmethod
    def get_limit(cls, limit_type: str) -> int:
        """获取限制配置"""
        return cls.LIMITS.get(limit_type, 10)
    
    @classmethod
    def is_test_environment(cls) -> bool:
        """检查是否为测试环境"""
        return os.getenv("TEST_ENV", "test") == "test"
    
    @classmethod
    def should_skip_slow_tests(cls) -> bool:
        """是否跳过慢速测试"""
        return os.getenv("SKIP_SLOW_TESTS", "false").lower() == "true"
    
    @classmethod
    def should_mock_external_services(cls) -> bool:
        """是否模拟外部服务"""
        return os.getenv("MOCK_EXTERNAL", "true").lower() == "true"

# 测试工具函数
def create_test_record(**kwargs) -> Dict[str, Any]:
    """创建测试记录"""
    default_record = {
        'q_id': f"test_{kwargs.get('id', '001')}",
        'phone_model': kwargs.get('phone_model', 'Test Phone'),
        'brand': kwargs.get('brand', 'Test Brand'),
        'reason': kwargs.get('reason', '测试原因'),
        'is_standard_brand': kwargs.get('is_standard_brand', 0),
        'is_standard_product': kwargs.get('is_standard_product', 0),
        'create_time': kwargs.get('create_time', '2025-01-01 00:00:00'),
        'update_time': kwargs.get('update_time', '2025-01-01 00:00:00')
    }
    default_record.update(kwargs)
    return default_record

def create_test_batch(size: int = 5) -> list:
    """创建测试批次数据"""
    return [create_test_record(id=f"{i:03d}") for i in range(1, size + 1)]

# 测试装饰器
def skip_if_slow(func):
    """跳过慢速测试的装饰器"""
    def wrapper(*args, **kwargs):
        if TestConfig.should_skip_slow_tests():
            print(f"⏭️  跳过慢速测试: {func.__name__}")
            return True
        return func(*args, **kwargs)
    return wrapper

def mock_external_services(func):
    """模拟外部服务的装饰器"""
    def wrapper(*args, **kwargs):
        if TestConfig.should_mock_external_services():
            print(f"🎭  使用模拟服务: {func.__name__}")
            # 这里可以添加模拟逻辑
        return func(*args, **kwargs)
    return wrapper
