"""
测试包初始化文件
包含定时服务的各种测试功能
"""

__version__ = "1.0.0"
__author__ = "GEO AI Team"

# 导出主要测试函数
from .test_prompts import (
    test_prompt_loader,
    test_prompt_functions,
    test_llm_service_integration,
    test_prompt_templates,
    run_all_prompt_tests
)

from .test_new_logic import (
    test_database_query,
    test_enhancement_logic,
    test_sql_logic,
    test_enhancement_strategy,
    run_all_logic_tests
)

from .test_schedule import (
    ScheduleTester,
    run_all_schedule_tests
)

# 导出测试配置和工具
from .test_config import (
    TestConfig,
    create_test_record,
    create_test_batch,
    skip_if_slow,
    mock_external_services
)

# 导出更新逻辑测试
from .test_update_logic import (
    test_update_logic,
    test_sql_generation,
    run_all_update_tests
)

# 导出分别逻辑测试
from .test_separate_logic import (
    test_brand_logic,
    test_product_logic,
    test_integration_logic,
    run_all_separate_tests
)

# 导出Token监控测试
from .test_token_monitor import (
    run_all_token_monitor_tests
)

__all__ = [
    # 提示词测试
    "test_prompt_loader",
    "test_prompt_functions", 
    "test_llm_service_integration",
    "test_prompt_templates",
    "run_all_prompt_tests",
    
    # 逻辑测试
    "test_database_query",
    "test_enhancement_logic",
    "test_sql_logic", 
    "test_enhancement_strategy",
    "run_all_logic_tests",
    
    # 定时服务测试
    "ScheduleTester",
    "run_all_schedule_tests",
    
    # 测试配置和工具
    "TestConfig",
    "create_test_record",
    "create_test_batch",
    "skip_if_slow",
    "mock_external_services",
    
    # 更新逻辑测试
    "test_update_logic",
    "test_sql_generation",
    "run_all_update_tests",
    
    # 分别逻辑测试
    "test_brand_logic",
    "test_product_logic",
    "test_integration_logic",
    "run_all_separate_tests",
    
    # Token监控测试
    "run_all_token_monitor_tests"
]
