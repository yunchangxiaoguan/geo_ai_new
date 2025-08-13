#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Token监控修复测试
测试修复后的Token监控功能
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
except ImportError:
    # 如果直接导入失败，尝试从schedule包导入
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from schedule.service.llm_service import LLMService

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_token_monitor_with_none_usage():
    """测试Token监控处理None usage的情况"""
    print("🔍 测试Token监控处理None usage的情况")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应，usage为None
    mock_completion = Mock()
    mock_completion.usage = None
    
    # 测试Token监控方法
    result = llm_service._monitor_token_usage(mock_completion)
    
    # 验证结果
    assert result == False, f"Token监控应该返回False，但返回了 {result}"
    
    print("✅ Token监控处理None usage测试通过")
    print("   - 正确处理了usage为None的情况")
    print("   - 返回了False而不是抛出异常")

def test_token_monitor_with_incomplete_usage():
    """测试Token监控处理不完整usage的情况"""
    print("\n🔍 测试Token监控处理不完整usage的情况")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应，usage缺少属性
    mock_completion = Mock()
    mock_usage = Mock()
    # 只设置部分属性
    mock_usage.total_tokens = 100
    # 不设置prompt_tokens和completion_tokens
    mock_completion.usage = mock_usage
    
    # 测试Token监控方法
    result = llm_service._monitor_token_usage(mock_completion)
    
    # 验证结果
    assert result == False, f"Token监控应该返回False，但返回了 {result}"
    
    print("✅ Token监控处理不完整usage测试通过")
    print("   - 正确处理了usage属性不完整的情况")
    print("   - 返回了False而不是抛出异常")

def test_token_monitor_with_valid_usage():
    """测试Token监控处理有效usage的情况"""
    print("\n🔍 测试Token监控处理有效usage的情况")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应，usage完整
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
        
        # 验证请求数据
        request_data = json.loads(call_args[1]['data'])
        assert request_data['content']['usage']['total_tokens'] == 500
        assert request_data['content']['usage']['prompt_tokens'] == 400
        assert request_data['content']['usage']['completion_tokens'] == 100
        
        print("✅ Token监控处理有效usage测试通过")
        print(f"   - 总Token数: {request_data['content']['usage']['total_tokens']}")
        print(f"   - 提示Token数: {request_data['content']['usage']['prompt_tokens']}")
        print(f"   - 完成Token数: {request_data['content']['usage']['completion_tokens']}")

def test_token_monitor_with_missing_attributes():
    """测试Token监控处理缺少属性的情况"""
    print("\n🔍 测试Token监控处理缺少属性的情况")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应，usage对象缺少属性
    mock_completion = Mock()
    mock_usage = Mock()
    # 删除某些属性
    del mock_usage.total_tokens
    mock_usage.prompt_tokens = 400
    mock_usage.completion_tokens = 100
    mock_completion.usage = mock_usage
    
    # 测试Token监控方法
    result = llm_service._monitor_token_usage(mock_completion)
    
    # 验证结果
    assert result == False, f"Token监控应该返回False，但返回了 {result}"
    
    print("✅ Token监控处理缺少属性测试通过")
    print("   - 正确处理了usage对象缺少属性的情况")
    print("   - 返回了False而不是抛出异常")

def test_token_monitor_error_handling():
    """测试Token监控错误处理"""
    print("\n🔍 测试Token监控错误处理")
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
    
    # 测试Token监控方法，模拟网络错误
    with patch('requests.post') as mock_post:
        # 模拟网络异常
        mock_post.side_effect = Exception("Network error")
        
        result = llm_service._monitor_token_usage(mock_completion)
        
        # 验证结果
        assert result == False, f"Token监控应该返回False，但返回了 {result}"
        
        print("✅ Token监控错误处理测试通过")
        print("   - 正确处理了网络异常")
        print("   - 返回了False而不是抛出异常")

def run_all_token_monitor_fix_tests():
    """运行所有Token监控修复测试"""
    print("🚀 Token监控修复测试")
    print("=" * 60)
    
    try:
        test_token_monitor_with_none_usage()
        test_token_monitor_with_incomplete_usage()
        test_token_monitor_with_valid_usage()
        test_token_monitor_with_missing_attributes()
        test_token_monitor_error_handling()
        
        print("\n" + "=" * 60)
        print("📊 测试结果: 5/5 通过")
        print("🎉 所有Token监控修复测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    run_all_token_monitor_fix_tests()
