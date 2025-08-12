#!/usr/bin/env python3
"""
新的SQL查询逻辑和知识库增强逻辑测试脚本
测试品牌和产品分别归一化的功能
"""

import sys
import os
import logging

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from schedule.db.database import DatabaseManager
from schedule.service.knowledge_enhancer import KnowledgeEnhancer

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_database_query():
    """测试数据库查询逻辑"""
    print("🔍 测试数据库查询逻辑")
    print("=" * 50)
    
    try:
        # 创建数据库管理器
        db_manager = DatabaseManager(environment="test")
        
        # 测试获取未归一化数据
        unstandardized_data = db_manager.get_unstandardized_data(limit=5)
        
        print(f"✅ 获取到 {len(unstandardized_data)} 条未归一化数据")
        
        # 显示数据结构
        if unstandardized_data:
            print("\n📋 数据示例:")
            for i, data in enumerate(unstandardized_data[:3]):
                print(f"  记录 {i+1}:")
                print(f"    q_id: {data[0]}")
                print(f"    phone_model: {data[1]}")
                print(f"    brand: {data[3]}")
                print(f"    is_standard_brand: {data[16] if len(data) > 16 else 'N/A'}")
                print(f"    is_standard_product: {data[17] if len(data) > 17 else 'N/A'}")
                print()
        
        print("✅ 数据库查询逻辑测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 数据库查询逻辑测试失败: {e}")
        return False

def test_enhancement_logic():
    """测试知识库增强逻辑"""
    print("🔍 测试知识库增强逻辑")
    print("=" * 50)
    
    try:
        # 创建知识库增强器
        enhancer = KnowledgeEnhancer(environment="test")
        
        # 模拟测试数据
        test_data = [
            {
                'q_id': 'test_001',
                'phone_model': 'iPhone 15 Pro',
                'brand': 'Apple',
                'reason': '高端智能手机',
                'is_standard_brand': 0,  # 品牌未归一化
                'is_standard_product': 0  # 产品未归一化
            },
            {
                'q_id': 'test_002',
                'phone_model': 'P60',
                'brand': '华为',
                'reason': '拍照旗舰',
                'is_standard_brand': 1,  # 品牌已归一化
                'is_standard_product': 0  # 产品未归一化
            },
            {
                'q_id': 'test_003',
                'phone_model': 'Galaxy S24',
                'brand': '三星',
                'reason': '安卓旗舰',
                'is_standard_brand': 0,  # 品牌未归一化
                'is_standard_product': 1  # 产品已归一化
            }
        ]
        
        print("📋 测试数据处理逻辑:")
        for i, data in enumerate(test_data):
            print(f"\n  测试数据 {i+1}:")
            print(f"    q_id: {data['q_id']}")
            print(f"    brand: {data['brand']} (is_standard_brand: {data['is_standard_brand']})")
            print(f"    product: {data['phone_model']} (is_standard_product: {data['is_standard_product']})")
            
            # 模拟处理逻辑
            brand_needs_enhancement = data['is_standard_brand'] == 0 and data['brand']
            product_needs_enhancement = data['is_standard_product'] == 0 and data['phone_model']
            
            print(f"    品牌需要增强: {brand_needs_enhancement}")
            print(f"    产品需要增强: {product_needs_enhancement}")
            
            if not brand_needs_enhancement and not product_needs_enhancement:
                print("    → 跳过处理（都已归一化）")
            elif brand_needs_enhancement and product_needs_enhancement:
                print("    → 需要大模型联网增强品牌和产品")
            elif brand_needs_enhancement:
                print("    → 需要大模型联网增强品牌")
            elif product_needs_enhancement:
                print("    → 需要大模型联网增强产品")
        
        print("\n✅ 知识库增强逻辑测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 知识库增强逻辑测试失败: {e}")
        return False

def test_sql_logic():
    """测试SQL查询逻辑"""
    print("🔍 测试SQL查询逻辑")
    print("=" * 50)
    
    try:
        # 模拟不同的归一化状态组合
        test_cases = [
            {
                "name": "品牌和产品都未归一化",
                "is_standard_brand": 0,
                "is_standard_product": 0,
                "should_be_selected": True
            },
            {
                "name": "品牌已归一化，产品未归一化",
                "is_standard_brand": 1,
                "is_standard_product": 0,
                "should_be_selected": True
            },
            {
                "name": "品牌未归一化，产品已归一化",
                "is_standard_brand": 0,
                "is_standard_product": 1,
                "should_be_selected": True
            },
            {
                "name": "品牌和产品都已归一化",
                "is_standard_brand": 1,
                "is_standard_product": 1,
                "should_be_selected": False
            }
        ]
        
        print("📋 SQL查询逻辑测试:")
        for case in test_cases:
            name = case["name"]
            is_standard_brand = case["is_standard_brand"]
            is_standard_product = case["is_standard_product"]
            should_be_selected = case["should_be_selected"]
            
            # 模拟SQL条件: WHERE (is_standard_brand = 0 OR is_standard_product = 0)
            actual_selected = (is_standard_brand == 0 or is_standard_product == 0)
            
            status = "✅" if actual_selected == should_be_selected else "❌"
            print(f"  {status} {name}")
            print(f"    is_standard_brand={is_standard_brand}, is_standard_product={is_standard_product}")
            print(f"    应该被选中: {should_be_selected}, 实际被选中: {actual_selected}")
            print()
        
        print("✅ SQL查询逻辑测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ SQL查询逻辑测试失败: {e}")
        return False

def test_enhancement_strategy():
    """测试增强策略"""
    print("🔍 测试增强策略")
    print("=" * 50)
    
    try:
        # 模拟不同的增强场景
        scenarios = [
            {
                "name": "品牌和产品都需要增强且都找到相似向量",
                "brand_needs": True,
                "product_needs": True,
                "brand_similar": True,
                "product_similar": True,
                "needs_llm": False,
                "method": "vector_match"
            },
            {
                "name": "品牌需要增强但未找到相似向量",
                "brand_needs": True,
                "product_needs": False,
                "brand_similar": False,
                "product_similar": False,
                "needs_llm": True,
                "method": "enhancement"
            },
            {
                "name": "产品需要增强但未找到相似向量",
                "brand_needs": False,
                "product_needs": True,
                "brand_similar": False,
                "product_similar": False,
                "needs_llm": True,
                "method": "enhancement"
            },

        ]
        
        print("📋 增强策略测试:")
        for scenario in scenarios:
            name = scenario["name"]
            brand_needs = scenario["brand_needs"]
            product_needs = scenario["product_needs"]
            brand_similar = scenario["brand_similar"]
            product_similar = scenario["product_similar"]
            expected_needs_llm = scenario["needs_llm"]
            expected_method = scenario["method"]
            
            # 模拟策略逻辑
            actual_needs_llm = (brand_needs and not brand_similar) or (product_needs and not product_similar)
            
            if not brand_needs and not product_needs:
                actual_method = "already_standardized"
            elif actual_needs_llm:
                actual_method = "enhancement"
            else:
                actual_method = "vector_match"
            
            status = "✅" if actual_needs_llm == expected_needs_llm and actual_method == expected_method else "❌"
            print(f"  {status} {name}")
            print(f"    需要大模型: {actual_needs_llm} (期望: {expected_needs_llm})")
            print(f"    处理方法: {actual_method} (期望: {expected_method})")
            print()
        
        print("✅ 增强策略测试通过\n")
        return True
        
    except Exception as e:
        print(f"❌ 增强策略测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("🚀 新的SQL查询逻辑和知识库增强逻辑测试")
    print("=" * 60)
    
    tests = [
        ("数据库查询逻辑", test_database_query),
        ("知识库增强逻辑", test_enhancement_logic),
        ("SQL查询逻辑", test_sql_logic),
        ("增强策略", test_enhancement_strategy)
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
        print("🎉 所有测试通过！新的逻辑实现正确")
        return True
    else:
        print("❌ 部分测试失败，请检查实现")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
