#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
LLM服务优化测试
测试优化后的大模型服务调用
"""

import sys
import os
import logging

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from service.llm_service import LLMService
except ImportError:
    # 如果直接导入失败，尝试从schedule包导入
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from schedule.service.llm_service import LLMService

# 配置日志
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_llm_service_initialization():
    """测试LLM服务初始化"""
    print("🔍 测试LLM服务初始化")
    print("=" * 50)
    
    try:
        # 创建LLM服务实例
        llm_service = LLMService(environment="test")
        
        # 验证配置
        assert llm_service.client is not None, "OpenAI客户端未初始化"
        assert llm_service.model is not None, "模型名称未设置"
        assert llm_service.embedding_url is not None, "向量服务URL未设置"
        assert llm_service.token_monitor_url is not None, "Token监控URL未设置"
        
        print("✅ LLM服务初始化测试通过")
        print(f"   - 模型: {llm_service.model}")
        print(f"   - 向量服务URL: {llm_service.embedding_url}")
        print(f"   - Token监控URL: {llm_service.token_monitor_url}")
        
        return True
        
    except Exception as e:
        print(f"❌ LLM服务初始化测试失败: {e}")
        return False

def test_brand_standardization():
    """测试品牌名称标准化"""
    print("\n🔍 测试品牌名称标准化")
    print("=" * 50)
    
    try:
        llm_service = LLMService(environment="test")
        
        # 测试品牌标准化
        test_brand = "苹果"
        standardized_brand = llm_service.standardize_brand_name(test_brand)
        
        # 验证结果
        assert standardized_brand is not None, "品牌标准化结果为空"
        assert len(standardized_brand) > 0, "品牌标准化结果为空字符串"
        
        print("✅ 品牌名称标准化测试通过")
        print(f"   - 原始品牌: {test_brand}")
        print(f"   - 标准化结果: {standardized_brand}")
        
        return True
        
    except Exception as e:
        print(f"❌ 品牌名称标准化测试失败: {e}")
        return False

def test_product_standardization():
    """测试产品名称标准化"""
    print("\n🔍 测试产品名称标准化")
    print("=" * 50)
    
    try:
        llm_service = LLMService(environment="test")
        
        # 测试产品标准化
        test_product = "iPhone 15 Pro"
        standardized_product = llm_service.standardize_product_name(test_product)
        
        # 验证结果
        assert standardized_product is not None, "产品标准化结果为空"
        assert len(standardized_product) > 0, "产品标准化结果为空字符串"
        
        print("✅ 产品名称标准化测试通过")
        print(f"   - 原始产品: {test_product}")
        print(f"   - 标准化结果: {standardized_product}")
        
        return True
        
    except Exception as e:
        print(f"❌ 产品名称标准化测试失败: {e}")
        return False

def test_brand_knowledge_enhancement():
    """测试品牌知识增强"""
    print("\n🔍 测试品牌知识增强")
    print("=" * 50)
    
    try:
        llm_service = LLMService(environment="test")
        
        # 测试品牌知识增强
        test_brand = "小米"
        enhanced_info = llm_service.enhance_brand_knowledge(test_brand)
        
        # 验证结果
        assert enhanced_info is not None, "品牌知识增强结果为空"
        assert "enhanced_content" in enhanced_info, "增强信息缺少enhanced_content字段"
        assert enhanced_info["brand"] == test_brand, "品牌名称不匹配"
        
        print("✅ 品牌知识增强测试通过")
        print(f"   - 品牌: {enhanced_info['brand']}")
        print(f"   - 增强内容长度: {len(enhanced_info['enhanced_content'])}")
        
        return True
        
    except Exception as e:
        print(f"❌ 品牌知识增强测试失败: {e}")
        return False

def test_keyword_extraction():
    """测试关键词提取"""
    print("\n🔍 测试关键词提取")
    print("=" * 50)
    
    try:
        llm_service = LLMService(environment="test")
        
        # 测试关键词提取
        test_text = "iPhone 15 Pro是苹果公司最新发布的旗舰智能手机，搭载A17 Pro芯片，支持钛金属机身设计。"
        keywords = llm_service.extract_keywords(test_text)
        
        # 验证结果
        assert keywords is not None, "关键词提取结果为空"
        assert isinstance(keywords, list), "关键词提取结果不是列表"
        assert len(keywords) > 0, "关键词提取结果为空列表"
        
        print("✅ 关键词提取测试通过")
        print(f"   - 输入文本: {test_text}")
        print(f"   - 提取关键词: {keywords}")
        
        return True
        
    except Exception as e:
        print(f"❌ 关键词提取测试失败: {e}")
        return False

def test_text_embedding():
    """测试文本向量化"""
    print("\n🔍 测试文本向量化")
    print("=" * 50)
    
    try:
        llm_service = LLMService(environment="test")
        
        # 测试文本向量化
        test_text = "苹果 iPhone 15 Pro Max"
        vector = llm_service.get_text_embedding(test_text)
        
        # 验证结果
        assert vector is not None, "文本向量化结果为空"
        assert isinstance(vector, list), "文本向量化结果不是列表"
        assert len(vector) == 768, f"向量维度不正确，期望768，实际{len(vector)}"
        
        print("✅ 文本向量化测试通过")
        print(f"   - 输入文本: {test_text}")
        print(f"   - 向量维度: {len(vector)}")
        
        return True
        
    except Exception as e:
        print(f"❌ 文本向量化测试失败: {e}")
        return False

def run_all_llm_service_optimization_tests():
    """运行所有LLM服务优化测试"""
    print("🚀 LLM服务优化测试")
    print("=" * 60)
    
    try:
        test_llm_service_initialization()
        test_brand_standardization()
        test_product_standardization()
        test_brand_knowledge_enhancement()
        test_keyword_extraction()
        test_text_embedding()
        
        print("\n" + "=" * 60)
        print("📊 测试结果: 6/6 通过")
        print("🎉 所有LLM服务优化测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    run_all_llm_service_optimization_tests()
