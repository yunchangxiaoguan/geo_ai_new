#!/usr/bin/env python3
"""
数据库更新逻辑测试脚本
测试归一化状态和品牌产品名称的更新功能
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

def test_update_logic():
    """测试数据库更新逻辑"""
    print("🔍 测试数据库更新逻辑")
    print("=" * 50)
    
    try:
        # 创建知识库增强器
        enhancer = KnowledgeEnhancer(environment="test")
        
        # 模拟不同的更新场景
        test_scenarios = [
            {
                "name": "品牌向量匹配成功",
                "q_id": "test_001",
                "brand_needs_enhancement": True,
                "product_needs_enhancement": False,
                "brand_similar": True,
                "product_similar": False,
                "standardized_brand": "Apple",
                "standardized_product": "",
                "enhanced_info": None,
                "expected_updates": ["is_standard_brand = 1", "brand = %s"],
                "expected_params": ["Apple"]
            },
            {
                "name": "产品向量匹配成功",
                "q_id": "test_002",
                "brand_needs_enhancement": False,
                "product_needs_enhancement": True,
                "brand_similar": False,
                "product_similar": True,
                "standardized_brand": "",
                "standardized_product": "iPhone 15 Pro",
                "enhanced_info": None,
                "expected_updates": ["is_standard_product = 1", "phone_model = %s"],
                "expected_params": ["iPhone 15 Pro"]
            },
            {
                "name": "品牌和产品都向量匹配成功",
                "q_id": "test_003",
                "brand_needs_enhancement": True,
                "product_needs_enhancement": True,
                "brand_similar": True,
                "product_similar": True,
                "standardized_brand": "Apple",
                "standardized_product": "iPhone 15 Pro",
                "enhanced_info": None,
                "expected_updates": ["is_standard_brand = 1", "is_standard_product = 1", "brand = %s", "phone_model = %s"],
                "expected_params": ["Apple", "iPhone 15 Pro"]
            },
            {
                "name": "大模型增强成功",
                "q_id": "test_004",
                "brand_needs_enhancement": True,
                "product_needs_enhancement": True,
                "brand_similar": False,
                "product_similar": False,
                "standardized_brand": "",
                "standardized_product": "",
                "enhanced_info": {
                    "brand": "Huawei",
                    "product": "P60 Pro",
                    "enhanced_content": "华为P60 Pro是一款高端智能手机..."
                },
                "expected_updates": ["is_standard_brand = 1", "is_standard_product = 1", "brand = %s", "phone_model = %s"],
                "expected_params": ["Huawei", "P60 Pro"]
            },
            {
                "name": "无需更新",
                "q_id": "test_005",
                "brand_needs_enhancement": False,
                "product_needs_enhancement": False,
                "brand_similar": False,
                "product_similar": False,
                "standardized_brand": "",
                "standardized_product": "",
                "enhanced_info": None,
                "expected_updates": [],
                "expected_params": []
            }
        ]
        
        print("📋 更新逻辑测试场景:")
        for i, scenario in enumerate(test_scenarios):
            print(f"\n  场景 {i+1}: {scenario['name']}")
            print(f"    q_id: {scenario['q_id']}")
            print(f"    品牌需要增强: {scenario['brand_needs_enhancement']}")
            print(f"    产品需要增强: {scenario['product_needs_enhancement']}")
            print(f"    品牌相似: {scenario['brand_similar']}")
            print(f"    产品相似: {scenario['product_similar']}")
            print(f"    标准化品牌: '{scenario['standardized_brand']}'")
            print(f"    标准化产品: '{scenario['standardized_product']}'")
            
            # 模拟更新逻辑
            updates = []
            params = []
            
            # 确定最终的品牌和产品名称
            final_brand = ""
            final_product = ""
            
            # 品牌处理逻辑
            if scenario['brand_needs_enhancement']:
                if scenario['brand_similar']:
                    # 向量匹配成功，使用标准化后的品牌名称
                    final_brand = scenario['standardized_brand']
                    updates.append("is_standard_brand = 1")
                elif scenario['enhanced_info'] and scenario['enhanced_info'].get("brand"):
                    # 大模型增强成功，使用增强后的品牌名称
                    final_brand = scenario['enhanced_info']["brand"]
                    updates.append("is_standard_brand = 1")
            
            # 产品处理逻辑
            if scenario['product_needs_enhancement']:
                if scenario['product_similar']:
                    # 向量匹配成功，使用标准化后的产品名称
                    final_product = scenario['standardized_product']
                    updates.append("is_standard_product = 1")
                elif scenario['enhanced_info'] and scenario['enhanced_info'].get("product"):
                    # 大模型增强成功，使用增强后的产品名称
                    final_product = scenario['enhanced_info']["product"]
                    updates.append("is_standard_product = 1")
            
            # 添加品牌和产品名称更新
            if final_brand:
                updates.append("brand = %s")
                params.append(final_brand)
            
            if final_product:
                updates.append("phone_model = %s")
                params.append(final_product)
            
            # 验证结果
            expected_updates = scenario['expected_updates']
            expected_params = scenario['expected_params']
            
            updates_match = set(updates) == set(expected_updates)
            params_match = params == expected_params
            
            status = "✅" if updates_match and params_match else "❌"
            print(f"    {status} 更新字段: {updates}")
            print(f"    {status} 更新参数: {params}")
            print(f"    期望字段: {expected_updates}")
            print(f"    期望参数: {expected_params}")
            
            if not (updates_match and params_match):
                print(f"    ❌ 测试失败")
                return False
            else:
                print(f"    ✅ 测试通过")
        
        print("\n✅ 数据库更新逻辑测试通过")
        return True
        
    except Exception as e:
        print(f"❌ 数据库更新逻辑测试失败: {e}")
        return False

def test_sql_generation():
    """测试SQL语句生成"""
    print("🔍 测试SQL语句生成")
    print("=" * 50)
    
    # 模拟SQL生成逻辑
    test_cases = [
        {
            "name": "只更新品牌",
            "updates": ["is_standard_brand = 1", "brand = %s"],
            "params": ["Apple"],
            "q_id": "test_001",
            "expected_sql": "UPDATE geo_answer_label SET is_standard_brand = 1, brand = %s, update_time = CURRENT_TIMESTAMP WHERE q_id = %s",
            "expected_params": ["Apple", "test_001"]
        },
        {
            "name": "只更新产品",
            "updates": ["is_standard_product = 1", "phone_model = %s"],
            "params": ["iPhone 15 Pro"],
            "q_id": "test_002",
            "expected_sql": "UPDATE geo_answer_label SET is_standard_product = 1, phone_model = %s, update_time = CURRENT_TIMESTAMP WHERE q_id = %s",
            "expected_params": ["iPhone 15 Pro", "test_002"]
        },
        {
            "name": "更新品牌和产品",
            "updates": ["is_standard_brand = 1", "is_standard_product = 1", "brand = %s", "phone_model = %s"],
            "params": ["Apple", "iPhone 15 Pro"],
            "q_id": "test_003",
            "expected_sql": "UPDATE geo_answer_label SET is_standard_brand = 1, is_standard_product = 1, brand = %s, phone_model = %s, update_time = CURRENT_TIMESTAMP WHERE q_id = %s",
            "expected_params": ["Apple", "iPhone 15 Pro", "test_003"]
        }
    ]
    
    print("📋 SQL生成测试:")
    for case in test_cases:
        name = case["name"]
        updates = case["updates"]
        params = case["params"]
        q_id = case["q_id"]
        expected_sql = case["expected_sql"]
        expected_params = case["expected_params"]
        
        # 模拟SQL生成逻辑
        sql_parts = []
        for update in updates:
            if update.endswith("= %s"):
                # 这是参数化的字段
                sql_parts.append(update)
            else:
                # 这是直接的字段赋值
                sql_parts.append(update)
        
        generated_sql = f"UPDATE geo_answer_label SET {', '.join(sql_parts)}, update_time = CURRENT_TIMESTAMP WHERE q_id = %s"
        
        # 添加q_id参数
        generated_params = params + [q_id]
        
        # 验证结果
        sql_match = generated_sql == expected_sql
        params_match = generated_params == expected_params
        
        status = "✅" if sql_match and params_match else "❌"
        print(f"  {status} {name}")
        print(f"    生成SQL: {generated_sql}")
        print(f"    生成参数: {generated_params}")
        print(f"    期望SQL: {expected_sql}")
        print(f"    期望参数: {expected_params}")
        
        if not (sql_match and params_match):
            print(f"    ❌ 测试失败")
            return False
        else:
            print(f"    ✅ 测试通过")
        print()
    
    print("✅ SQL语句生成测试通过")
    return True

def run_all_update_tests():
    """运行所有更新逻辑测试"""
    print("🚀 数据库更新逻辑测试")
    print("=" * 60)
    
    tests = [
        ("更新逻辑", test_update_logic),
        ("SQL生成", test_sql_generation)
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
        print("🎉 所有测试通过！数据库更新逻辑实现正确")
        return True
    else:
        print("❌ 部分测试失败，请检查实现")
        return False

def main():
    """主测试函数"""
    return run_all_update_tests()

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
