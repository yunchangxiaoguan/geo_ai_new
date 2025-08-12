#!/usr/bin/env python3
"""
提示词配置功能测试脚本
测试大模型提示词配置的完整功能
"""

import sys
import os
import json
import logging

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from schedule.config.prompt_loader import PromptLoader, get_system_prompt, format_user_prompt, get_model_config
    from schedule.service.llm_service import LLMService
except ImportError:
    # 如果作为独立脚本运行，尝试相对导入
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from config.prompt_loader import PromptLoader, get_system_prompt, format_user_prompt, get_model_config
    from service.llm_service import LLMService

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_prompt_loader():
    """测试提示词加载器"""
    print("🔍 测试提示词加载器")
    print("=" * 50)
    
    try:
        # 创建加载器实例
        loader = PromptLoader()
        
        # 测试配置加载
        assert loader.config is not None, "配置加载失败"
        print("✅ 配置加载成功")
        
        # 测试配置验证
        assert loader.validate_config(), "配置验证失败"
        print("✅ 配置验证通过")
        
        # 测试获取任务列表
        tasks = loader.get_all_tasks()
        expected_tasks = [
            "brand_enhancement",
            "brand_standardization", 
            "product_standardization",
            "keyword_extraction"
        ]
        assert all(task in tasks for task in expected_tasks), "任务列表不完整"
        print("✅ 任务列表获取成功")
        
        # 测试获取提示词
        for task in expected_tasks:
            system_prompt = loader.get_system_prompt(task)
            user_template = loader.get_user_prompt_template(task)
            model_config = loader.get_model_config(task)
            
            assert system_prompt, f"任务 {task} 缺少system提示词"
            assert user_template, f"任务 {task} 缺少用户提示词模板"
            assert model_config, f"任务 {task} 缺少模型配置"
            
            print(f"✅ 任务 {task} 提示词获取成功")
        
        print("✅ 提示词加载器测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 提示词加载器测试失败: {e}")
        return False

def test_prompt_functions():
    """测试便捷函数"""
    print("🔍 测试便捷函数")
    print("=" * 50)
    
    try:
        # 测试获取system提示词
        system_prompt = get_system_prompt("brand_enhancement")
        assert system_prompt == "你是一个专业的品牌和产品分析师，请提供准确、详细、客观的信息。"
        print("✅ get_system_prompt 函数测试通过")
        
        # 测试格式化用户提示词
        user_prompt = format_user_prompt("brand_standardization", brand="苹果")
        expected_prompt = "请将品牌名称'苹果'标准化为官方标准名称，只返回标准名称，不要其他内容。"
        assert user_prompt == expected_prompt
        print("✅ format_user_prompt 函数测试通过")
        
        # 测试获取模型配置
        model_config = get_model_config("keyword_extraction")
        expected_config = {"temperature": 0.1, "max_tokens": 200, "description": "关键词提取的模型参数"}
        assert model_config == expected_config
        print("✅ get_model_config 函数测试通过")
        
        print("✅ 便捷函数测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 便捷函数测试失败: {e}")
        return False

def test_llm_service_integration():
    """测试LLM服务集成"""
    print("🔍 测试LLM服务集成")
    print("=" * 50)
    
    try:
        # 创建LLM服务实例
        llm_service = LLMService(environment="test")
        print("✅ LLM服务实例创建成功")
        
        # 测试提示词获取（不实际调用API）
        system_prompt = get_system_prompt("brand_enhancement")
        user_prompt = format_user_prompt("brand_enhancement", brand="华为", product="P60")
        model_config = get_model_config("brand_enhancement")
        
        print(f"✅ System提示词: {system_prompt}")
        print(f"✅ User提示词: {user_prompt}")
        print(f"✅ 模型配置: {model_config}")
        
        print("✅ LLM服务集成测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ LLM服务集成测试失败: {e}")
        return False

def test_prompt_templates():
    """测试提示词模板"""
    print("🔍 测试提示词模板")
    print("=" * 50)
    
    try:
        # 测试各种任务的提示词模板
        test_cases = [
            {
                "task": "brand_enhancement",
                "params": {"brand": "小米", "product": "13 Ultra"},
                "description": "品牌知识增强"
            },
            {
                "task": "brand_standardization", 
                "params": {"brand": "Apple"},
                "description": "品牌名称标准化"
            },
            {
                "task": "product_standardization",
                "params": {"product": "iPhone 15 Pro"},
                "description": "产品名称标准化"
            },
            {
                "task": "keyword_extraction",
                "params": {"text": "华为P60是一款高端智能手机，具有优秀的拍照功能和长续航能力。"},
                "description": "关键词提取"
            },

        ]
        
        for case in test_cases:
            task = case["task"]
            params = case["params"]
            description = case["description"]
            
            system_prompt = get_system_prompt(task)
            user_prompt = format_user_prompt(task, **params)
            model_config = get_model_config(task)
            
            print(f"✅ {description}:")
            print(f"   System: {system_prompt}")
            print(f"   User: {user_prompt}")
            print(f"   Config: {model_config}")
            print()
        
        print("✅ 提示词模板测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 提示词模板测试失败: {e}")
        return False

def test_config_reload():
    """测试配置重新加载"""
    print("🔍 测试配置重新加载")
    print("=" * 50)
    
    try:
        loader = PromptLoader()
        
        # 获取原始配置
        original_system = loader.get_system_prompt("brand_enhancement")
        
        # 重新加载配置
        success = loader.reload_config()
        assert success, "配置重新加载失败"
        
        # 验证配置一致性
        reloaded_system = loader.get_system_prompt("brand_enhancement")
        assert original_system == reloaded_system, "重新加载后配置不一致"
        
        print("✅ 配置重新加载测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 配置重新加载测试失败: {e}")
        return False

def run_all_prompt_tests():
    """运行所有提示词测试"""
    print("🚀 提示词配置功能测试")
    print("=" * 60)
    
    tests = [
        ("提示词加载器", test_prompt_loader),
        ("便捷函数", test_prompt_functions),
        ("LLM服务集成", test_llm_service_integration),
        ("提示词模板", test_prompt_templates),
        ("配置重新加载", test_config_reload)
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
        print("🎉 所有测试通过！提示词配置功能正常")
        return True
    else:
        print("❌ 部分测试失败，请检查配置")
        return False

def main():
    """主测试函数"""
    return run_all_prompt_tests()

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
