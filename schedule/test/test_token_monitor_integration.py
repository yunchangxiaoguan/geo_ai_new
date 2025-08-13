#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Token监控集成测试
测试在实际大模型调用中的Token监控功能
"""

import sys
import os
import logging
from unittest.mock import patch, Mock

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from service.llm_service import LLMService
except ImportError:
    # 如果直接导入失败，尝试从schedule包导入
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from schedule.service.llm_service import LLMService

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_enhance_brand_knowledge_with_monitoring():
    """测试品牌知识增强中的Token监控"""
    print("🔍 测试品牌知识增强中的Token监控")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 850
    mock_usage.prompt_tokens = 700
    mock_usage.completion_tokens = 150
    mock_completion.usage = mock_usage
    mock_completion.choices = [Mock()]
    mock_completion.choices[0].message.content = "Apple Inc. is a multinational technology company..."
    
    # 测试品牌知识增强（包含Token监控）
    with patch.object(llm_service.client.chat.completions, 'create', return_value=mock_completion) as mock_create:
        with patch.object(llm_service, '_monitor_token_usage', return_value=True) as mock_monitor:
            
            result = llm_service.enhance_brand_knowledge("Apple", "iPhone")
            
            # 验证大模型被调用
            mock_create.assert_called_once()
            
            # 验证Token监控被调用
            mock_monitor.assert_called_once_with(mock_completion)
            
            # 验证结果
            assert result is not None
            assert "brand" in result
            assert result["brand"] == "Apple"
            
            print("✅ 品牌知识增强Token监控测试通过")
            print(f"   - 大模型调用次数: {mock_create.call_count}")
            print(f"   - Token监控调用次数: {mock_monitor.call_count}")
            print(f"   - 总Token数: {mock_usage.total_tokens}")

def test_standardize_brand_name_with_monitoring():
    """测试品牌名称标准化中的Token监控"""
    print("\n🔍 测试品牌名称标准化中的Token监控")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 120
    mock_usage.prompt_tokens = 100
    mock_usage.completion_tokens = 20
    mock_completion.usage = mock_usage
    mock_completion.choices = [Mock()]
    mock_completion.choices[0].message.content = "Apple"
    
    # 测试品牌名称标准化（包含Token监控）
    with patch.object(llm_service.client.chat.completions, 'create', return_value=mock_completion) as mock_create:
        with patch.object(llm_service, '_monitor_token_usage', return_value=True) as mock_monitor:
            
            result = llm_service.standardize_brand_name("apple")
            
            # 验证大模型被调用
            mock_create.assert_called_once()
            
            # 验证Token监控被调用
            mock_monitor.assert_called_once_with(mock_completion)
            
            # 验证结果
            assert result == "Apple"
            
            print("✅ 品牌名称标准化Token监控测试通过")
            print(f"   - 大模型调用次数: {mock_create.call_count}")
            print(f"   - Token监控调用次数: {mock_monitor.call_count}")
            print(f"   - 总Token数: {mock_usage.total_tokens}")

def test_standardize_product_name_with_monitoring():
    """测试产品名称标准化中的Token监控"""
    print("\n🔍 测试产品名称标准化中的Token监控")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 150
    mock_usage.prompt_tokens = 120
    mock_usage.completion_tokens = 30
    mock_completion.usage = mock_usage
    mock_completion.choices = [Mock()]
    mock_completion.choices[0].message.content = "iPhone 15 Pro"
    
    # 测试产品名称标准化（包含Token监控）
    with patch.object(llm_service.client.chat.completions, 'create', return_value=mock_completion) as mock_create:
        with patch.object(llm_service, '_monitor_token_usage', return_value=True) as mock_monitor:
            
            result = llm_service.standardize_product_name("iphone 15 pro")
            
            # 验证大模型被调用
            mock_create.assert_called_once()
            
            # 验证Token监控被调用
            mock_monitor.assert_called_once_with(mock_completion)
            
            # 验证结果
            assert result == "iPhone 15 Pro"
            
            print("✅ 产品名称标准化Token监控测试通过")
            print(f"   - 大模型调用次数: {mock_create.call_count}")
            print(f"   - Token监控调用次数: {mock_monitor.call_count}")
            print(f"   - 总Token数: {mock_usage.total_tokens}")

def test_extract_keywords_with_monitoring():
    """测试关键词提取中的Token监控"""
    print("\n🔍 测试关键词提取中的Token监控")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 200
    mock_usage.prompt_tokens = 150
    mock_usage.completion_tokens = 50
    mock_completion.usage = mock_usage
    mock_completion.choices = [Mock()]
    mock_completion.choices[0].message.content = "Apple, iPhone, smartphone, technology"
    
    # 测试关键词提取（包含Token监控）
    with patch.object(llm_service.client.chat.completions, 'create', return_value=mock_completion) as mock_create:
        with patch.object(llm_service, '_monitor_token_usage', return_value=True) as mock_monitor:
            
            result = llm_service.extract_keywords("Apple iPhone is a popular smartphone")
            
            # 验证大模型被调用
            mock_create.assert_called_once()
            
            # 验证Token监控被调用
            mock_monitor.assert_called_once_with(mock_completion)
            
            # 验证结果
            assert isinstance(result, list)
            assert len(result) == 4
            assert "Apple" in result
            assert "iPhone" in result
            
            print("✅ 关键词提取Token监控测试通过")
            print(f"   - 大模型调用次数: {mock_create.call_count}")
            print(f"   - Token监控调用次数: {mock_monitor.call_count}")
            print(f"   - 总Token数: {mock_usage.total_tokens}")
            print(f"   - 提取关键词数: {len(result)}")

def test_monitoring_failure_handling():
    """测试Token监控失败时的处理"""
    print("\n🔍 测试Token监控失败时的处理")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 100
    mock_usage.prompt_tokens = 80
    mock_usage.completion_tokens = 20
    mock_completion.usage = mock_usage
    mock_completion.choices = [Mock()]
    mock_completion.choices[0].message.content = "Apple"
    
    # 测试Token监控失败时的处理
    with patch.object(llm_service.client.chat.completions, 'create', return_value=mock_completion) as mock_create:
        with patch.object(llm_service, '_monitor_token_usage', return_value=False) as mock_monitor:
            
            result = llm_service.standardize_brand_name("apple")
            
            # 验证大模型被调用
            mock_create.assert_called_once()
            
            # 验证Token监控被调用（即使失败也会调用）
            mock_monitor.assert_called_once_with(mock_completion)
            
            # 验证主流程不受影响
            assert result == "Apple"
            
            print("✅ Token监控失败处理测试通过")
            print(f"   - 大模型调用次数: {mock_create.call_count}")
            print(f"   - Token监控调用次数: {mock_monitor.call_count}")
            print(f"   - 主流程结果: {result}")

def run_all_integration_tests():
    """运行所有集成测试"""
    print("🚀 Token监控集成测试")
    print("=" * 60)
    
    try:
        test_enhance_brand_knowledge_with_monitoring()
        test_standardize_brand_name_with_monitoring()
        test_standardize_product_name_with_monitoring()
        test_extract_keywords_with_monitoring()
        test_monitoring_failure_handling()
        
        print("\n" + "=" * 60)
        print("📊 测试结果: 5/5 通过")
        print("🎉 所有Token监控集成测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    run_all_integration_tests()
