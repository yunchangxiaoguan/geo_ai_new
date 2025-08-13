#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Token监控功能测试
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

def test_token_monitor_method():
    """测试Token监控方法"""
    print("🔍 测试Token监控方法")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 741
    mock_usage.prompt_tokens = 629
    mock_usage.completion_tokens = 112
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
        
        # 验证URL
        assert call_args[0][0] == "http://intrest.llm.mediaforce.cn/api/llm/token/monitor"
        
        # 验证请求数据
        request_data = json.loads(call_args[1]['data'])
        assert request_data['type'] == 42
        assert request_data['content']['model'] == llm_service.model
        assert request_data['content']['object'] == "chat.completion"
        assert request_data['content']['usage']['total_tokens'] == 741
        assert request_data['content']['usage']['prompt_tokens'] == 629
        assert request_data['content']['usage']['completion_tokens'] == 112
        
        print("✅ Token监控方法测试通过")
        print(f"   - 监控URL: {call_args[0][0]}")
        print(f"   - 模型: {request_data['content']['model']}")
        print(f"   - 总Token数: {request_data['content']['usage']['total_tokens']}")
        print(f"   - 提示Token数: {request_data['content']['usage']['prompt_tokens']}")
        print(f"   - 完成Token数: {request_data['content']['usage']['completion_tokens']}")

def test_token_monitor_failure():
    """测试Token监控失败情况"""
    print("\n🔍 测试Token监控失败情况")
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
    
    # 测试Token监控方法失败情况
    with patch('requests.post') as mock_post:
        # 模拟失败的响应
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = '{"error": "Internal Server Error"}'
        mock_post.return_value = mock_response
        
        result = llm_service._monitor_token_usage(mock_completion)
        
        # 验证结果
        assert result == False, f"Token监控应该失败，但返回了 {result}"
        
        print("✅ Token监控失败情况测试通过")
        print(f"   - 响应状态码: {mock_response.status_code}")
        print(f"   - 响应内容: {mock_response.text}")

def test_token_monitor_exception():
    """测试Token监控异常情况"""
    print("\n🔍 测试Token监控异常情况")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 300
    mock_usage.prompt_tokens = 250
    mock_usage.completion_tokens = 50
    mock_completion.usage = mock_usage
    
    # 测试Token监控方法异常情况
    with patch('requests.post') as mock_post:
        # 模拟网络异常
        mock_post.side_effect = Exception("Network error")
        
        result = llm_service._monitor_token_usage(mock_completion)
        
        # 验证结果
        assert result == False, f"Token监控应该失败，但返回了 {result}"
        
        print("✅ Token监控异常情况测试通过")
        print(f"   - 异常信息: Network error")

def test_monitor_data_structure():
    """测试监控数据结构"""
    print("\n🔍 测试监控数据结构")
    print("=" * 50)
    
    # 创建LLM服务实例
    llm_service = LLMService(environment="test")
    
    # 模拟OpenAI API响应
    mock_completion = Mock()
    mock_usage = Mock()
    mock_usage.total_tokens = 1000
    mock_usage.prompt_tokens = 800
    mock_usage.completion_tokens = 200
    mock_completion.usage = mock_usage
    
    # 测试监控数据结构
    with patch('requests.post') as mock_post:
        mock_response = Mock()
        mock_response.status_code = 200
        mock_post.return_value = mock_response
        
        llm_service._monitor_token_usage(mock_completion)
        
        # 获取发送的数据
        call_args = mock_post.call_args
        request_data = json.loads(call_args[1]['data'])
        
        # 验证数据结构
        assert 'type' in request_data, "缺少type字段"
        assert 'content' in request_data, "缺少content字段"
        assert request_data['type'] == 42, f"type字段值错误: {request_data['type']}"
        
        content = request_data['content']
        required_fields = ['id', 'created', 'model', 'object', 'usage', 'base_resp']
        for field in required_fields:
            assert field in content, f"缺少{field}字段"
        
        usage = content['usage']
        usage_fields = ['total_tokens', 'total_characters', 'prompt_tokens', 'completion_tokens', 'prompt_tokens_details']
        for field in usage_fields:
            assert field in usage, f"usage中缺少{field}字段"
        
        base_resp = content['base_resp']
        assert 'status_code' in base_resp, "base_resp中缺少status_code字段"
        assert 'status_msg' in base_resp, "base_resp中缺少status_msg字段"
        
        print("✅ 监控数据结构测试通过")
        print(f"   - 数据结构完整")
        print(f"   - 所有必需字段都存在")
        print(f"   - 字段值正确")

def run_all_token_monitor_tests():
    """运行所有Token监控测试"""
    print("🚀 Token监控功能测试")
    print("=" * 60)
    
    try:
        test_token_monitor_method()
        test_token_monitor_failure()
        test_token_monitor_exception()
        test_monitor_data_structure()
        
        print("\n" + "=" * 60)
        print("📊 测试结果: 4/4 通过")
        print("🎉 所有Token监控测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    run_all_token_monitor_tests()
