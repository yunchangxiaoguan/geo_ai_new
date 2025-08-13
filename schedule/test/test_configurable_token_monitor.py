#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
可配置Token监控功能测试
测试Token监控地址从配置文件读取的功能
"""

import sys
import os
import json
import logging
from unittest.mock import Mock, patch

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from service.llm_service import LLMService
    from config.llm_config_loader import get_token_monitor_config, get_llm_config_loader
except ImportError:
    # 如果直接导入失败，尝试从schedule包导入
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from schedule.service.llm_service import LLMService
    from schedule.config.llm_config_loader import get_token_monitor_config, get_llm_config_loader

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_token_monitor_config_loading():
    """测试Token监控配置加载"""
    print("🔍 测试Token监控配置加载")
    print("=" * 50)
    
    # 获取Token监控配置
    config = get_token_monitor_config("test")
    
    # 验证配置字段
    assert "url" in config, "Token监控配置缺少url字段"
    assert "timeout" in config, "Token监控配置缺少timeout字段"
    assert "type" in config, "Token监控配置缺少type字段"
    
    # 验证配置值
    assert config["url"] == "http://intrest.llm.mediaforce.cn/api/llm/token/monitor"
    assert config["timeout"] == 10.0
    assert config["type"] == 42
    
    print("✅ Token监控配置加载测试通过")
    print(f"   - URL: {config['url']}")
    print(f"   - 超时: {config['timeout']}秒")
    print(f"   - 类型: {config['type']}")

def test_llm_service_token_monitor_initialization():
    """测试LLM服务Token监控初始化"""
    print("\n🔍 测试LLM服务Token监控初始化")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 验证Token监控URL已正确设置
    assert llm_service.token_monitor_url is not None, "Token监控URL未设置"
    assert llm_service.token_monitor_url == "http://intrest.llm.mediaforce.cn/api/llm/token/monitor"
    
    # 验证Token监控配置已加载
    assert llm_service.token_monitor_config is not None, "Token监控配置未加载"
    assert "url" in llm_service.token_monitor_config
    assert "timeout" in llm_service.token_monitor_config
    assert "type" in llm_service.token_monitor_config
    
    print("✅ LLM服务Token监控初始化测试通过")
    print(f"   - Token监控URL: {llm_service.token_monitor_url}")
    print(f"   - 配置超时: {llm_service.token_monitor_config['timeout']}")
    print(f"   - 配置类型: {llm_service.token_monitor_config['type']}")

def test_token_monitor_with_configurable_parameters():
    """测试使用可配置参数的Token监控"""
    print("\n🔍 测试使用可配置参数的Token监控")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 500
    mock_usage.prompt_tokens = 400
    mock_usage.completion_tokens = 100
    mock_completion.usage = mock_usage
    
    # 测试Token监控方法
    with patch('requests.post') as mock_post:
        # 模拟成功的响应
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.text = '{"status": "success"}'
        mock_post.return_value = mock_response
        
        result = llm_service._monitor_token_usage(mock_completion)
        
        # 验证结果
        assert result == True, f"Token监控应该成功，但返回了 {result}"
        
        # 验证请求参数
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        
        # 验证URL来自配置
        assert call_args[0][0] == llm_service.token_monitor_url
        
        # 验证超时来自配置
        assert call_args[1]['timeout'] == llm_service.token_monitor_config['timeout']
        
        # 验证请求数据
        request_data = json.loads(call_args[1]['data'])
        assert request_data['type'] == llm_service.token_monitor_config['type']
        
        print("✅ 可配置参数Token监控测试通过")
        print(f"   - 监控URL: {call_args[0][0]}")
        print(f"   - 超时设置: {call_args[1]['timeout']}秒")
        print(f"   - 监控类型: {request_data['type']}")

def test_environment_specific_config():
    """测试环境特定配置"""
    print("\n🔍 测试环境特定配置")
    print("=" * 50)
    
    # 测试不同环境的配置
    test_config = get_token_monitor_config("test")
    prod_config = get_token_monitor_config("prod")
    
    # 验证配置存在
    assert test_config is not None, "测试环境配置未加载"
    assert prod_config is not None, "生产环境配置未加载"
    
    # 验证配置结构一致
    assert "url" in test_config and "url" in prod_config
    assert "timeout" in test_config and "timeout" in prod_config
    assert "type" in test_config and "type" in prod_config
    
    print("✅ 环境特定配置测试通过")
    print(f"   - 测试环境URL: {test_config['url']}")
    print(f"   - 生产环境URL: {prod_config['url']}")
    print(f"   - 测试环境超时: {test_config['timeout']}")
    print(f"   - 生产环境超时: {prod_config['timeout']}")

def test_config_validation():
    """测试配置验证"""
    print("\n🔍 测试配置验证")
    print("=" * 50)
    
    # 获取配置加载器
    loader = get_llm_config_loader("test")
    
    # 验证配置
    is_valid = loader.validate_config()
    
    # 验证结果
    assert is_valid == True, "配置验证应该通过"
    
    print("✅ 配置验证测试通过")
    print("   - 所有必需配置部分都存在")
    print("   - 所有必需字段都存在")
    print("   - 配置格式正确")

def test_config_reload():
    """测试配置重新加载"""
    print("\n🔍 测试配置重新加载")
    print("=" * 50)
    
    # 获取配置加载器
    loader = get_llm_config_loader("test")
    
    # 获取初始配置
    initial_config = loader.get_token_monitor_config()
    
    # 重新加载配置
    reload_success = loader.reload_config()
    
    # 验证重新加载成功
    assert reload_success == True, "配置重新加载应该成功"
    
    # 获取重新加载后的配置
    reloaded_config = loader.get_token_monitor_config()
    
    # 验证配置一致
    assert initial_config == reloaded_config, "重新加载后的配置应该与初始配置一致"
    
    print("✅ 配置重新加载测试通过")
    print("   - 重新加载成功")
    print("   - 配置保持一致")

def run_all_configurable_token_monitor_tests():
    """运行所有可配置Token监控测试"""
    print("🚀 可配置Token监控功能测试")
    print("=" * 60)
    
    try:
        test_token_monitor_config_loading()
        test_llm_service_token_monitor_initialization()
        test_token_monitor_with_configurable_parameters()
        test_environment_specific_config()
        test_config_validation()
        test_config_reload()
        
        print("\n" + "=" * 60)
        print("📊 测试结果: 6/6 通过")
        print("🎉 所有可配置Token监控测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    run_all_configurable_token_monitor_tests()

