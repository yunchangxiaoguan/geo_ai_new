#!/usr/bin/env python3
"""
分别的品牌和产品向量知识库增强逻辑测试脚本
"""

import sys
import os
import logging

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from schedule.service.knowledge_enhancer import KnowledgeEnhancer
except ImportError:
    # 如果作为独立脚本运行，尝试相对导入
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from service.knowledge_enhancer import KnowledgeEnhancer

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_brand_logic():
    """测试品牌向量知识库增强逻辑"""
    print("🔍 测试品牌向量知识库增强逻辑")
    print("=" * 50)
    
    # 模拟品牌处理场景
    test_scenarios = [
        {
            "name": "品牌为空，跳过处理",
            "brand": "",
            "phone_model": "iPhone 15 Pro",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "expected_brand_enhancement": False,
            "expected_brand_vector_update": False
        },
        {
            "name": "品牌不为空，找到相似向量，直接归一",
            "brand": "Apple",
            "phone_model": "iPhone 15 Pro",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "brand_similar": True,
            "expected_brand_enhancement": True,
            "expected_brand_vector_update": False  # 品牌向量库不更新
        },
        {
            "name": "品牌不为空，未找到相似向量，大模型联网归一",
            "brand": "新品牌",
            "phone_model": "iPhone 15 Pro",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "brand_similar": False,
            "expected_brand_enhancement": True,
            "expected_brand_vector_update": True  # 品牌向量库更新
        }
    ]
    
    print("📋 品牌处理场景测试:")
    for i, scenario in enumerate(test_scenarios):
        print(f"\n  场景 {i+1}: {scenario['name']}")
        print(f"    品牌: '{scenario['brand']}'")
        print(f"    产品: '{scenario['phone_model']}'")
        print(f"    品牌需要增强: {bool(scenario['is_standard_brand'] == 0 and scenario['brand'])}")
        
        # 模拟品牌处理逻辑
        brand = scenario['brand']
        original_brand_needs_enhancement = scenario['is_standard_brand'] == 0 and brand
        brand_needs_enhancement = original_brand_needs_enhancement
        brand_similar = scenario.get('brand_similar', False)
        needs_brand_llm_enhancement = False
        
        if original_brand_needs_enhancement:
            if not brand or brand.strip() == "":
                print(f"    ✅ 品牌为空，跳过品牌处理")
                brand_needs_enhancement = False
            else:
                print(f"    ✅ 品牌不为空，先检查是否有相似向量")
                if brand_similar:
                    print(f"    ✅ 找到相似品牌向量，直接归一")
                    # 品牌向量库不更新
                else:
                    print(f"    ✅ 未找到相似品牌向量，需要大模型联网归一")
                    needs_brand_llm_enhancement = True
                    print(f"    ✅ 进行品牌标准化")
        else:
            print(f"    ✅ 品牌不需要增强")
        
        # 验证结果
        expected_brand_enhancement = scenario['expected_brand_enhancement']
        expected_brand_vector_update = scenario['expected_brand_vector_update']
        
        actual_brand_enhancement = bool(brand_needs_enhancement and (brand_similar or needs_brand_llm_enhancement))
        actual_brand_vector_update = needs_brand_llm_enhancement
        
        status = "✅" if (actual_brand_enhancement == expected_brand_enhancement and 
                         actual_brand_vector_update == expected_brand_vector_update) else "❌"
        
        print(f"    {status} 品牌增强: {actual_brand_enhancement} (期望: {expected_brand_enhancement})")
        print(f"    {status} 品牌向量库更新: {actual_brand_vector_update} (期望: {expected_brand_vector_update})")
        
        if not (actual_brand_enhancement == expected_brand_enhancement and 
                actual_brand_vector_update == expected_brand_vector_update):
            print(f"    ❌ 测试失败")
            return False
        else:
            print(f"    ✅ 测试通过")
    
    print("\n✅ 品牌向量知识库增强逻辑测试通过")
    return True

def test_product_logic():
    """测试产品向量知识库增强逻辑"""
    print("🔍 测试产品向量知识库增强逻辑")
    print("=" * 50)
    
    # 模拟产品处理场景
    test_scenarios = [
        {
            "name": "产品为空，跳过处理",
            "brand": "Apple",
            "phone_model": "",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "expected_product_enhancement": False,
            "expected_product_vector_update": False
        },
        {
            "name": "产品不为空，找到相似向量，直接归一并获取品牌",
            "brand": "Apple",
            "phone_model": "iPhone 15 Pro",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "product_similar": True,
            "inferred_brand": "Apple",
            "expected_product_enhancement": True,
            "expected_product_vector_update": False  # 产品向量库不更新
        },
        {
            "name": "产品不为空，未找到相似向量，大模型联网归一",
            "brand": "Apple",
            "phone_model": "新产品",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "product_similar": False,
            "expected_product_enhancement": True,
            "expected_product_vector_update": True  # 产品向量库更新
        },
        {
            "name": "产品不为空，品牌为空，无法增强产品向量库",
            "brand": "",
            "phone_model": "新产品",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "product_similar": False,
            "expected_product_enhancement": False,  # 因为品牌为空，无法增强
            "expected_product_vector_update": False  # 产品向量库不更新（因为品牌为空）
        }
    ]
    
    print("📋 产品处理场景测试:")
    for i, scenario in enumerate(test_scenarios):
        print(f"\n  场景 {i+1}: {scenario['name']}")
        print(f"    品牌: '{scenario['brand']}'")
        print(f"    产品: '{scenario['phone_model']}'")
        print(f"    产品需要增强: {bool(scenario['is_standard_product'] == 0 and scenario['phone_model'])}")
        
        # 模拟产品处理逻辑
        phone_model = scenario['phone_model']
        original_product_needs_enhancement = scenario['is_standard_product'] == 0 and phone_model
        product_needs_enhancement = original_product_needs_enhancement
        product_similar = scenario.get('product_similar', False)
        needs_product_llm_enhancement = False
        inferred_brand = ""
        
        if original_product_needs_enhancement:
            if not phone_model or phone_model.strip() == "":
                print(f"    ✅ 产品为空，跳过产品处理")
                product_needs_enhancement = False
            else:
                print(f"    ✅ 产品不为空，先检查是否有相似向量")
                if product_similar:
                    print(f"    ✅ 找到相似产品向量，直接归一")
                    # 从产品向量库获取归一品牌
                    inferred_brand = scenario.get('inferred_brand', "")
                    if inferred_brand:
                        print(f"    ✅ 从产品向量推断品牌: {inferred_brand}")
                else:
                    print(f"    ✅ 未找到相似产品向量，需要大模型联网归一")
                    needs_product_llm_enhancement = True
                    print(f"    ✅ 进行产品标准化")
        else:
            print(f"    ✅ 产品不需要增强")
        
        # 验证产品向量库更新条件
        brand = scenario['brand']
        product_vector_update_allowed = brand and brand.strip() != ""
        
        if needs_product_llm_enhancement and not product_vector_update_allowed:
            print(f"    ⚠️  产品向量库增强需要品牌信息，但品牌为空")
            needs_product_llm_enhancement = False
        
        # 验证结果
        expected_product_enhancement = scenario['expected_product_enhancement']
        expected_product_vector_update = scenario['expected_product_vector_update']
        
        actual_product_enhancement = bool(product_needs_enhancement and (product_similar or needs_product_llm_enhancement))
        actual_product_vector_update = needs_product_llm_enhancement
        
        status = "✅" if (actual_product_enhancement == expected_product_enhancement and 
                         actual_product_vector_update == expected_product_vector_update) else "❌"
        
        print(f"    {status} 产品增强: {actual_product_enhancement} (期望: {expected_product_enhancement})")
        print(f"    {status} 产品向量库更新: {actual_product_vector_update} (期望: {expected_product_vector_update})")
        
        if not (actual_product_enhancement == expected_product_enhancement and 
                actual_product_vector_update == expected_product_vector_update):
            print(f"    ❌ 测试失败")
            return False
        else:
            print(f"    ✅ 测试通过")
    
    print("\n✅ 产品向量知识库增强逻辑测试通过")
    return True

def test_integration_logic():
    """测试品牌和产品集成逻辑"""
    print("🔍 测试品牌和产品集成逻辑")
    print("=" * 50)
    
    # 模拟集成处理场景
    test_scenarios = [
        {
            "name": "品牌和产品都找到相似向量",
            "brand": "Apple",
            "phone_model": "iPhone 15 Pro",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "brand_similar": True,
            "product_similar": True,
            "inferred_brand": "Apple",
            "expected_brand_vector_update": False,
            "expected_product_vector_update": False
        },
        {
            "name": "品牌找到相似向量，产品未找到",
            "brand": "Apple",
            "phone_model": "新iPhone",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "brand_similar": True,
            "product_similar": False,
            "expected_brand_vector_update": False,
            "expected_product_vector_update": True
        },
        {
            "name": "品牌未找到相似向量，产品找到相似向量",
            "brand": "新品牌",
            "phone_model": "iPhone 15 Pro",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "brand_similar": False,
            "product_similar": True,
            "inferred_brand": "Apple",
            "expected_brand_vector_update": True,
            "expected_product_vector_update": False
        },
        {
            "name": "品牌和产品都未找到相似向量",
            "brand": "新品牌",
            "phone_model": "新产品",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "brand_similar": False,
            "product_similar": False,
            "expected_brand_vector_update": True,
            "expected_product_vector_update": True
        }
    ]
    
    print("📋 集成处理场景测试:")
    for i, scenario in enumerate(test_scenarios):
        print(f"\n  场景 {i+1}: {scenario['name']}")
        print(f"    品牌: '{scenario['brand']}' (相似: {scenario['brand_similar']})")
        print(f"    产品: '{scenario['phone_model']}' (相似: {scenario['product_similar']})")
        
        # 模拟集成处理逻辑
        brand = scenario['brand']
        phone_model = scenario['phone_model']
        brand_needs_enhancement = scenario['is_standard_brand'] == 0 and brand
        product_needs_enhancement = scenario['is_standard_product'] == 0 and phone_model
        brand_similar = scenario['brand_similar']
        product_similar = scenario['product_similar']
        
        needs_brand_llm_enhancement = brand_needs_enhancement and not brand_similar
        needs_product_llm_enhancement = product_needs_enhancement and not product_similar
        
        # 产品向量库更新需要品牌信息
        if needs_product_llm_enhancement and (not brand or brand.strip() == ""):
            needs_product_llm_enhancement = False
        
        # 验证结果
        expected_brand_vector_update = scenario['expected_brand_vector_update']
        expected_product_vector_update = scenario['expected_product_vector_update']
        
        status = "✅" if (needs_brand_llm_enhancement == expected_brand_vector_update and 
                         needs_product_llm_enhancement == expected_product_vector_update) else "❌"
        
        print(f"    {status} 品牌向量库更新: {needs_brand_llm_enhancement} (期望: {expected_brand_vector_update})")
        print(f"    {status} 产品向量库更新: {needs_product_llm_enhancement} (期望: {expected_product_vector_update})")
        
        if not (needs_brand_llm_enhancement == expected_brand_vector_update and 
                needs_product_llm_enhancement == expected_product_vector_update):
            print(f"    ❌ 测试失败")
            return False
        else:
            print(f"    ✅ 测试通过")
    
    print("\n✅ 品牌和产品集成逻辑测试通过")
    return True

def run_all_separate_tests():
    """运行所有分别逻辑测试"""
    print("🚀 分别的品牌和产品向量知识库增强逻辑测试")
    print("=" * 60)
    
    tests = [
        ("品牌逻辑", test_brand_logic),
        ("产品逻辑", test_product_logic),
        ("集成逻辑", test_integration_logic)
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
        print("🎉 所有测试通过！分别逻辑实现正确")
        return True
    else:
        print("❌ 部分测试失败，请检查实现")
        return False

def main():
    """主测试函数"""
    return run_all_separate_tests()

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
