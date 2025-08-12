# 测试文档

## 📁 测试目录结构

```
schedule/test/
├── __init__.py              # 测试包初始化文件
├── test_config.py           # 测试配置文件
├── test_prompts.py          # 提示词测试
├── test_new_logic.py        # 逻辑测试
├── test_schedule.py         # 定时服务测试
├── run_tests.py             # 测试运行器
└── README.md               # 测试文档
```

## 🚀 快速开始

### 运行所有测试

```bash
# 使用测试运行器
python schedule/test/run_tests.py

# 使用服务管理脚本
./schedule/service_manager.sh test all
```

### 运行特定测试

```bash
# 提示词测试
python schedule/test/run_tests.py --test-type prompt

# 逻辑测试
python schedule/test/run_tests.py --test-type logic

# 定时服务测试
python schedule/test/run_tests.py --test-type schedule

# 指定环境
python schedule/test/run_tests.py --test-type all --environment prod
```

## 📋 测试类型说明

### 1. 提示词测试 (`test_prompts.py`)

测试大模型提示词配置的完整功能：

- ✅ 提示词加载器测试
- ✅ 便捷函数测试
- ✅ LLM服务集成测试
- ✅ 提示词模板测试

**运行方式：**
```bash
python schedule/test/test_prompts.py
```

### 2. 逻辑测试 (`test_new_logic.py`)

测试新的SQL查询逻辑和知识库增强逻辑：

- ✅ 数据库查询逻辑测试
- ✅ 知识库增强逻辑测试
- ✅ SQL查询逻辑测试
- ✅ 增强策略测试

**运行方式：**
```bash
python schedule/test/test_new_logic.py
```

### 3. 定时服务测试 (`test_schedule.py`)

测试定时服务的完整功能：

- ✅ 数据库连接测试
- ✅ 大模型服务测试
- ✅ 知识库增强器测试
- ✅ 定时服务测试

**运行方式：**
```bash
python schedule/test/test_schedule.py
```

## ⚙️ 测试配置

### 环境变量

```bash
# 测试环境
export TEST_ENV=test

# 跳过慢速测试
export SKIP_SLOW_TESTS=true

# 模拟外部服务
export MOCK_EXTERNAL=true
```

### 测试配置类

```python
from schedule.test import TestConfig

# 获取测试数据
brands = TestConfig.get_test_data("brands")
products = TestConfig.get_test_data("products")

# 获取超时配置
timeout = TestConfig.get_timeout("database_connection")

# 获取限制配置
max_records = TestConfig.get_limit("max_test_records")
```

## 🛠️ 测试工具

### 创建测试数据

```python
from schedule.test import create_test_record, create_test_batch

# 创建单个测试记录
record = create_test_record(
    id="001",
    brand="Apple",
    phone_model="iPhone 15",
    is_standard_brand=0
)

# 创建批量测试数据
batch = create_test_batch(size=5)
```

### 测试装饰器

```python
from schedule.test import skip_if_slow, mock_external_services

@skip_if_slow
def test_slow_function():
    """慢速测试函数"""
    pass

@mock_external_services
def test_with_external_service():
    """使用外部服务的测试"""
    pass
```

## 📊 测试结果

### 成功示例

```
🚀 运行所有测试
============================================================

📝 1. 提示词测试
============================================================
🔍 测试提示词加载器
==================================================
✅ 配置加载成功
✅ 配置验证通过
✅ 任务列表获取成功
✅ 任务 brand_enhancement 提示词获取成功
✅ 任务 brand_standardization 提示词获取成功
✅ 任务 product_standardization 提示词获取成功
✅ 任务 keyword_extraction 提示词获取成功
✅ 提示词加载器测试通过

🔍 测试便捷函数
==================================================
✅ get_system_prompt 函数测试通过
✅ format_user_prompt 函数测试通过
✅ get_model_config 函数测试通过
✅ 便捷函数测试通过

🔍 测试LLM服务集成
==================================================
✅ LLM服务初始化成功
✅ 文本向量化测试通过
✅ 品牌名称标准化测试通过
✅ 产品名称标准化测试通过
✅ 关键词提取测试通过
✅ LLM服务集成测试通过

🔍 测试提示词模板
==================================================
✅ 品牌增强模板测试通过
✅ 品牌标准化模板测试通过
✅ 产品标准化模板测试通过
✅ 关键词提取模板测试通过
✅ 提示词模板测试通过

✅ 所有提示词测试通过

🧠 2. 逻辑测试
============================================================
🔍 测试数据库查询逻辑
==================================================
✅ 获取到 5 条未归一化数据

📋 数据示例:
  记录 1:
    q_id: test_001
    phone_model: iPhone 15 Pro
    brand: Apple
    is_standard_brand: 0
    is_standard_product: 0

✅ 数据库查询逻辑测试通过

🔍 测试知识库增强逻辑
==================================================
📋 测试数据处理逻辑:

  测试数据 1:
    q_id: test_001
    brand: Apple (is_standard_brand: 0)
    product: iPhone 15 Pro (is_standard_product: 0)
    ✅ 品牌需要增强: True
    ✅ 产品需要增强: True
    ✅ 需要LLM增强: True

  测试数据 2:
    q_id: test_002
    brand: 华为 (is_standard_brand: 1)
    product: P60 (is_standard_product: 0)
    ✅ 品牌需要增强: False
    ✅ 产品需要增强: True
    ✅ 需要LLM增强: True

  测试数据 3:
    q_id: test_003
    brand: 三星 (is_standard_brand: 0)
    product: Galaxy S24 (is_standard_product: 1)
    ✅ 品牌需要增强: True
    ✅ 产品需要增强: False
    ✅ 需要LLM增强: True

✅ 知识库增强逻辑测试通过

🔍 测试SQL查询逻辑
==================================================
✅ SQL查询逻辑测试通过

🔍 测试增强策略
==================================================
✅ 增强策略测试通过

✅ 所有逻辑测试通过

⏰ 3. 定时服务测试
============================================================
🔍 测试数据库连接
==================================================
✅ Doris连接测试成功，获取到 5 条数据
✅ Qdrant连接测试成功，集合数量: 2
✅ 数据库连接测试通过

🔍 测试大模型服务
==================================================
✅ 文本向量化测试成功，向量维度: 768
✅ 品牌名称标准化测试成功: 苹果 -> Apple
✅ 关键词提取测试成功: ['测试', '内容', '验证', '关键词', '提取', '功能']
✅ 大模型服务测试通过

🔍 测试知识库增强器
==================================================
✅ 知识库增强器初始化成功
✅ 知识库增强器测试通过

🔍 测试定时服务
==================================================
✅ 定时服务初始化成功
✅ 定时服务测试通过

✅ 所有定时服务测试通过

============================================================
📊 测试结果摘要
============================================================
总测试模块数: 3
通过: 3
失败: 0

详细结果:
  prompt_tests: ✅ 通过
  logic_tests: ✅ 通过
  schedule_tests: ✅ 通过

🎉 所有测试都通过了！
```

### 失败示例

```
❌ 测试运行失败: 数据库连接失败
```

## 🔧 故障排除

### 常见问题

1. **导入错误**
   ```bash
   # 确保在正确的目录下运行
   cd /path/to/geo_ai
   python schedule/test/run_tests.py
   ```

2. **数据库连接失败**
   ```bash
   # 检查数据库配置
   python -c "from schedule.db.database import DatabaseManager; db = DatabaseManager('test'); print('✅ 连接成功')"
   ```

3. **LLM服务失败**
   ```bash
   # 检查LLM配置
   python -c "from schedule.service.llm_service import LLMService; llm = LLMService(); print('✅ LLM服务正常')"
   ```

### 调试模式

```bash
# 启用详细日志
python schedule/test/run_tests.py --verbose

# 设置环境变量
export PYTHONPATH=/path/to/geo_ai:$PYTHONPATH
```

## 📝 添加新测试

### 1. 创建测试文件

```python
# schedule/test/test_new_feature.py
#!/usr/bin/env python3
"""
新功能测试
"""

import sys
import os
import logging

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from schedule.test import TestConfig, create_test_record
except ImportError:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from test import TestConfig, create_test_record

def test_new_feature():
    """测试新功能"""
    print("🔍 测试新功能")
    print("=" * 50)
    
    try:
        # 测试逻辑
        print("✅ 新功能测试通过")
        return True
    except Exception as e:
        print(f"❌ 新功能测试失败: {e}")
        return False

def run_all_new_feature_tests():
    """运行所有新功能测试"""
    tests = [
        test_new_feature,
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
    
    print(f"\n📊 新功能测试结果: {passed}/{total} 通过")
    return passed == total

if __name__ == "__main__":
    run_all_new_feature_tests()
```

### 2. 更新测试包

```python
# 在 schedule/test/__init__.py 中添加
from .test_new_feature import test_new_feature, run_all_new_feature_tests

__all__.extend([
    "test_new_feature",
    "run_all_new_feature_tests"
])
```

### 3. 更新测试运行器

```python
# 在 schedule/test/run_tests.py 中添加
def run_new_feature_tests() -> bool:
    """运行新功能测试"""
    print("🚀 运行新功能测试")
    print("=" * 60)
    return run_all_new_feature_tests()

# 在主函数中添加
elif args.test_type == "new_feature":
    success = run_new_feature_tests()
    results = {"new_feature_tests": success}
```

## 📚 相关文档

- [主项目README](../README.md)
- [服务管理脚本](../service_manager.sh)
- [配置文档](../config/README.md)
- [API文档](../main.py)
