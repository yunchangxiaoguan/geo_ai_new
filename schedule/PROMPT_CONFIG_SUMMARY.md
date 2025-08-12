# 大模型System提示词配置总结

## 🎯 功能概述

成功将大模型的system提示词提取到配置文件中，实现了提示词的集中管理和灵活配置。

## 📁 新增文件

### 1. 配置文件
- **`schedule/config/prompts.json`** - 提示词配置文件
  - 包含所有任务的system提示词
  - 包含用户提示词模板
  - 包含模型参数配置

### 2. 加载器
- **`schedule/config/prompt_loader.py`** - 提示词加载器
  - 提供配置加载和验证功能
  - 提供便捷的访问函数
  - 支持配置重新加载

### 3. 测试文件
- **`schedule/test_prompts.py`** - 功能测试脚本
  - 全面测试提示词配置功能
  - 验证LLM服务集成
  - 确保配置正确性

## 🔧 配置结构

### 1. System提示词配置
```json
{
  "llm_prompts": {
    "brand_enhancement": {
      "system": "你是一个专业的品牌和产品分析师，请提供准确、详细、客观的信息。",
      "description": "品牌知识增强的system提示词"
    },
    "brand_standardization": {
      "system": "你是品牌名称标准化专家，请只返回标准化的品牌名称。",
      "description": "品牌名称标准化的system提示词"
    },
    "product_standardization": {
      "system": "你是产品名称标准化专家，请只返回标准化的产品名称。",
      "description": "产品名称标准化的system提示词"
    },
    "keyword_extraction": {
      "system": "你是关键词提取专家，请提取最相关的关键词。",
      "description": "关键词提取的system提示词"
    },
    "sentiment_analysis": {
      "system": "你是情感分析专家，请返回JSON格式的分析结果。",
      "description": "情感分析的system提示词"
    }
  }
}
```

### 2. 用户提示词模板
```json
{
  "user_prompts": {
    "brand_enhancement": {
      "template": "请为品牌'{brand}'和产品'{product}'提供详细的知识增强信息，包括品牌背景、产品特点、市场定位等。",
      "description": "品牌知识增强的用户提示词模板"
    },
    "brand_standardization": {
      "template": "请将品牌名称'{brand}'标准化为官方标准名称，只返回标准名称，不要其他内容。",
      "description": "品牌名称标准化的用户提示词模板"
    },
    "product_standardization": {
      "template": "请将产品名称'{product}'标准化为官方标准名称，只返回标准名称，不要其他内容。",
      "description": "产品名称标准化的用户提示词模板"
    },
    "keyword_extraction": {
      "template": "请从以下文本中提取5-10个最重要的关键词，用逗号分隔：\n\n{text}",
      "description": "关键词提取的用户提示词模板"
    },
    "sentiment_analysis": {
      "template": "请分析以下文本的情感倾向，返回JSON格式：{{\"sentiment\": \"positive/negative/neutral\", \"confidence\": 0.95, \"reason\": \"分析原因\"}}\n\n文本：{text}",
      "description": "情感分析的用户提示词模板"
    }
  }
}
```

### 3. 模型参数配置
```json
{
  "model_config": {
    "brand_enhancement": {
      "temperature": 0.1,
      "max_tokens": 2000,
      "description": "品牌知识增强的模型参数"
    },
    "brand_standardization": {
      "temperature": 0.1,
      "max_tokens": 50,
      "description": "品牌名称标准化的模型参数"
    },
    "product_standardization": {
      "temperature": 0.1,
      "max_tokens": 100,
      "description": "产品名称标准化的模型参数"
    },
    "keyword_extraction": {
      "temperature": 0.1,
      "max_tokens": 200,
      "description": "关键词提取的模型参数"
    },
    "sentiment_analysis": {
      "temperature": 0.1,
      "max_tokens": 300,
      "description": "情感分析的模型参数"
    }
  }
}
```

## 🛠️ 使用方法

### 1. 基本使用
```python
from schedule.config.prompt_loader import get_system_prompt, format_user_prompt, get_model_config

# 获取system提示词
system_prompt = get_system_prompt("brand_enhancement")

# 格式化用户提示词
user_prompt = format_user_prompt("brand_standardization", brand="苹果")

# 获取模型配置
model_config = get_model_config("keyword_extraction")
```

### 2. 在LLM服务中使用
```python
from schedule.service.llm_service import LLMService

# 创建LLM服务实例
llm_service = LLMService()

# 服务会自动使用配置文件中的提示词
enhanced_info = llm_service.enhance_brand_knowledge("华为", "P60")
standardized_brand = llm_service.standardize_brand_name("苹果")
keywords = llm_service.extract_keywords("华为P60是一款高端智能手机")
sentiment = llm_service.analyze_sentiment("这款手机非常好用！")
```

### 3. 高级使用
```python
from schedule.config.prompt_loader import PromptLoader

# 创建加载器实例
loader = PromptLoader()

# 获取所有任务
tasks = loader.get_all_tasks()

# 验证配置
is_valid = loader.validate_config()

# 重新加载配置
loader.reload_config()
```

## 📊 测试结果

### ✅ 测试通过项目
1. **提示词加载器测试** - ✅ 通过
   - 配置加载成功
   - 配置验证通过
   - 任务列表获取成功
   - 所有任务提示词获取成功

2. **便捷函数测试** - ✅ 通过
   - `get_system_prompt` 函数测试通过
   - `format_user_prompt` 函数测试通过
   - `get_model_config` 函数测试通过

3. **LLM服务集成测试** - ✅ 通过
   - LLM服务实例创建成功
   - 提示词获取正常
   - 模型配置正确

4. **提示词模板测试** - ✅ 通过
   - 品牌知识增强模板正常
   - 品牌名称标准化模板正常
   - 产品名称标准化模板正常
   - 关键词提取模板正常
   - 情感分析模板正常

5. **配置重新加载测试** - ✅ 通过
   - 配置重新加载成功
   - 配置一致性验证通过

### 📈 测试统计
- **总测试数**: 5
- **通过数**: 5
- **通过率**: 100%

## 🎯 核心优势

### 1. 集中管理
- 所有提示词统一存储在配置文件中
- 便于维护和修改
- 支持版本控制

### 2. 灵活配置
- 支持模板化提示词
- 支持参数化配置
- 支持不同任务的差异化配置

### 3. 易于扩展
- 新增任务只需在配置文件中添加
- 无需修改代码
- 支持热重载

### 4. 类型安全
- 提供便捷的访问函数
- 支持配置验证
- 错误处理完善

### 5. 测试完备
- 提供完整的测试脚本
- 覆盖所有功能点
- 确保配置正确性

## 🔄 修改后的代码结构

### 修改前
```python
# 硬编码的提示词
completion = self.client.chat.completions.create(
    model=self.model,
    messages=[
        {"role": "system", "content": "你是一个专业的品牌和产品分析师，请提供准确、详细、客观的信息。"},
        {"role": "user", "content": query}
    ],
    temperature=0.1,
    max_tokens=2000
)
```

### 修改后
```python
# 使用配置文件中的提示词
system_prompt = get_system_prompt("brand_enhancement")
user_prompt = format_user_prompt("brand_enhancement", brand=brand, product=product)
model_config = get_model_config("brand_enhancement")

completion = self.client.chat.completions.create(
    model=self.model,
    messages=[
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt}
    ],
    temperature=model_config.get("temperature", 0.1),
    max_tokens=model_config.get("max_tokens", 2000)
)
```

## 📝 使用建议

### 1. 配置管理
- 定期备份配置文件
- 使用版本控制管理配置变更
- 在生产环境谨慎修改配置

### 2. 提示词优化
- 根据实际效果调整提示词
- 测试不同参数组合
- 记录最佳实践

### 3. 监控和维护
- 定期运行测试脚本
- 监控提示词效果
- 及时更新配置

## 🎉 总结

✅ **完成的功能**:
1. 将所有system提示词提取到配置文件
2. 创建了完整的提示词加载器
3. 修改了LLM服务使用配置化的提示词
4. 提供了便捷的访问函数
5. 创建了完整的测试脚本
6. 所有测试通过，功能正常

🎯 **核心价值**:
- 提高了代码的可维护性
- 增强了配置的灵活性
- 简化了提示词的管理
- 支持了功能的扩展性
- 确保了配置的正确性

大模型system提示词配置功能已完全实现，可以投入使用！🚀
