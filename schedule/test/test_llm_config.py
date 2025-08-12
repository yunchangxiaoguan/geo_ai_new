#!/usr/bin/env python3
"""
LLM配置测试脚本
测试配置加载和LLM服务初始化
"""

import sys
import os
import logging

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from schedule.config.llm_config_loader import (
        LLMConfigLoader, 
        get_openai_config, 
        get_embedding_config, 
        get_api_key, 
        get_base_url
    )
    from schedule.service.llm_service import LLMService
except ImportError:
    # 如果作为独立脚本运行，尝试相对导入
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from config.llm_config_loader import (
        LLMConfigLoader, 
        get_openai_config, 
        get_embedding_config, 
        get_api_key, 
        get_base_url
    )
    from service.llm_service import LLMService

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_config_loader():
    """测试配置加载器"""
    print("🔍 测试配置加载器")
    print("=" * 50)
    
    try:
        # 测试配置加载器
        loader = LLMConfigLoader(environment="test")
        
        # 验证配置
        assert loader.validate_config(), "配置验证失败"
        print("✅ 配置验证通过")
        
        # 测试获取配置
        openai_config = loader.get_openai_config()
        embedding_config = loader.get_embedding_config()
        
        assert "base_url" in openai_config, "OpenAI配置缺少base_url"
        assert "api_key" in openai_config, "OpenAI配置缺少api_key"
        assert "model" in openai_config, "OpenAI配置缺少model"
        assert "url" in embedding_config, "向量化配置缺少url"
        
        print("✅ 配置获取成功")
        print(f"   OpenAI基础URL: {openai_config['base_url']}")
        print(f"   OpenAI模型: {openai_config['model']}")
        print(f"   向量化服务URL: {embedding_config['url']}")
        
        print("✅ 配置加载器测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 配置加载器测试失败: {e}")
        return False

def test_config_functions():
    """测试配置函数"""
    print("🔍 测试配置函数")
    print("=" * 50)
    
    try:
        # 测试便捷函数
        openai_config = get_openai_config("test")
        embedding_config = get_embedding_config("test")
        api_key = get_api_key("test")
        base_url = get_base_url("test")
        
        assert openai_config, "获取OpenAI配置失败"
        assert embedding_config, "获取向量化配置失败"
        assert api_key, "获取API密钥失败"
        assert base_url, "获取基础URL失败"
        
        print("✅ 配置函数测试通过")
        print(f"   API密钥: {api_key[:10]}...")
        print(f"   基础URL: {base_url}")
        
        print("✅ 配置函数测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 配置函数测试失败: {e}")
        return False

def test_llm_service():
    """测试LLM服务"""
    print("🔍 测试LLM服务")
    print("=" * 50)
    
    try:
        # 测试LLM服务初始化
        llm_service = LLMService(environment="test")
        
        # 测试文本向量化
        test_text = "测试文本"
        vector = llm_service.get_text_embedding(test_text)
        
        assert vector, "文本向量化失败"
        assert len(vector) == 768, f"向量维度错误: {len(vector)}"
        
        print("✅ LLM服务测试通过")
        print(f"   向量维度: {len(vector)}")
        
        print("✅ LLM服务测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ LLM服务测试失败: {e}")
        return False

def test_environment_override():
    """测试环境变量覆盖"""
    print("🔍 测试环境变量覆盖")
    print("=" * 50)
    
    try:
        # 设置环境变量
        test_api_key = "test-api-key-12345"
        test_base_url = "https://test.example.com/api"
        
        os.environ["OPENAI_API_KEY"] = test_api_key
        os.environ["OPENAI_BASE_URL"] = test_base_url
        
        # 测试环境变量覆盖
        api_key = get_api_key("test")
        base_url = get_base_url("test")
        
        assert api_key == test_api_key, f"API密钥覆盖失败: {api_key}"
        assert base_url == test_base_url, f"基础URL覆盖失败: {base_url}"
        
        print("✅ 环境变量覆盖测试通过")
        print(f"   覆盖的API密钥: {api_key}")
        print(f"   覆盖的基础URL: {base_url}")
        
        # 清理环境变量
        if "OPENAI_API_KEY" in os.environ:
            del os.environ["OPENAI_API_KEY"]
        if "OPENAI_BASE_URL" in os.environ:
            del os.environ["OPENAI_BASE_URL"]
        
        print("✅ 环境变量覆盖测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 环境变量覆盖测试失败: {e}")
        return False

def run_all_llm_config_tests():
    """运行所有LLM配置测试"""
    print("🚀 LLM配置测试")
    print("=" * 60)
    
    tests = [
        ("配置加载器", test_config_loader),
        ("配置函数", test_config_functions),
        ("LLM服务", test_llm_service),
        ("环境变量覆盖", test_environment_override)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"❌ {test_name} 测试失败\n")
        except Exception as e:
            print(f"❌ {test_name} 测试异常: {e}\n")
    
    print("=" * 60)
    print(f"📊 测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🎉 所有测试通过！LLM配置功能正常")
        return True
    else:
        print("❌ 部分测试失败，请检查配置")
        return False

if __name__ == "__main__":
    success = run_all_llm_config_tests()
    sys.exit(0 if success else 1)
