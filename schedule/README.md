# 品牌/产品知识库定时增强服务

## 项目概述

本服务是一个自动化的品牌/产品知识库管理系统，主要负责业务数据的自动归一化处理和知识库的持续扩充维护。

## 系统架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   数据源层      │    │   处理层        │    │   存储层        │
│ geo_answer_label│───▶│ 定时调度服务    │───▶│ Qrant向量数据库 │
│                 │    │                 │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌─────────────────┐
                       │   大模型服务    │
                       │ (联网查询增强)  │
                       └─────────────────┘
```

## 核心功能

### 1. 业务数据定时归一化
- **目标表**: `geo_answer_label`
- **处理对象**: 未归一化的品牌/产品数据
- **匹配字段**: `brand`(品牌)、`phone_model`(产品)
- **匹配方式**: 基于Qdrant向量数据库的语义相似度检索
- **处理逻辑**: 向量匹配成功后自动更新归一化状态

### 2. 知识库增强
- **数据源**: `geo_answer_label`表中未归一化数据
- **处理方式**: 大模型联网查询增强
- **输出目标**: Qdrant向量数据库
- **处理频率**: 定时调度执行

## 文件结构

```
schedule/
├── main.py              # 主入口文件
├── scheduler.py         # 定时调度服务
├── knowledge_enhancer.py # 知识库增强器
├── database.py          # 数据库管理
├── llm_service.py       # 大模型服务
├── config.py            # 配置文件
├── test_schedule.py     # 测试文件
├── README.md            # 说明文档
└── docs/                # 技术文档
    ├── db-info.txt      # 数据库配置信息
    └── technical-implementation-logic.txt # 技术实现逻辑
```

## 安装依赖

```bash
# 安装Python依赖
pip install -r requirements.txt

# 或使用uv
uv pip install -r requirements.txt
```

### 主要依赖包

- `fastapi`: Web框架
- `uvicorn`: ASGI服务器
- `apscheduler`: 定时任务调度
- `qdrant-client`: Qdrant向量数据库客户端
- `pymysql`: MySQL/Doris数据库客户端
- `openai`: OpenAI API客户端
- `sentence-transformers`: 文本向量化
- `numpy`: 数值计算

## 使用方法

### 1. 命令行启动

```bash
# 启动定时服务（默认每6小时执行一次）
python schedule/main.py --environment test --interval 6

# 仅启动API服务
python schedule/main.py --api-only --port 8001

# 生产环境启动
python schedule/main.py --environment prod --interval 12
```

### 2. API接口

#### 启动服务
```bash
curl -X POST "http://localhost:8001/start" \
  -H "Content-Type: application/json" \
  -d '{
    "environment": "test",
    "interval_hours": 6,
    "start_immediately": true
  }'
```

#### 停止服务
```bash
curl -X POST "http://localhost:8001/stop"
```

#### 获取状态
```bash
curl -X GET "http://localhost:8001/status"
```

#### 手动执行一次
```bash
curl -X POST "http://localhost:8001/run_once" \
  -H "Content-Type: application/json" \
  -d '{"environment": "test"}'
```

### 3. 测试

```bash
# 运行所有测试
python schedule/test_schedule.py --environment test

# 测试特定模块
python schedule/test_schedule.py --test db      # 数据库连接测试
python schedule/test_schedule.py --test llm     # 大模型服务测试
python schedule/test_schedule.py --test enhancer # 知识库增强器测试
python schedule/test_schedule.py --test scheduler # 调度器测试
python schedule/test_schedule.py --test pipeline # 完整流程测试
```

## 配置说明

### 环境变量

- `SCHEDULE_ENVIRONMENT`: 运行环境，可选值：`test`、`prod`

### 数据库配置

#### 测试环境
- **Qdrant**: `http://192.168.67.131:6333`
- **Doris**: `192.168.67.140:9030`

#### 生产环境
- **Qdrant**: `http://192.168.67.191:6333`
- **Doris**: `192.168.67.140:9030`

### 大模型配置

- **API Key**: `381fb370-0514-4b27-931e-6de4bf77fdd6`
- **模型**: `bot-20250328114349-fc2h4`
- **Base URL**: `https://ark.cn-beijing.volces.com/api/v3/bots`

## 工作流程

### 1. 数据归一化流程

1. 从Doris数据库获取未归一化数据（`is_standard = 0`）
2. 使用大模型标准化品牌和产品名称
3. 生成文本向量并在Qdrant中搜索相似向量
4. 如果找到相似向量（相似度 > 0.8），直接更新归一化状态
5. 如果未找到相似向量，进行知识库增强

### 2. 知识库增强流程

1. 使用大模型联网查询品牌/产品详细信息
2. 提取关键词和情感分析
3. 生成增强内容的向量表示
4. 将增强知识上传到Qdrant向量数据库
5. 更新原始数据的归一化状态

### 3. 定时调度

- **知识库增强任务**: 默认每6小时执行一次
- **每日统计任务**: 每天凌晨2点执行
- **支持手动触发**: 通过API接口手动执行

## 监控和日志

### 日志文件

- 日志目录: `logs/`
- 日志文件: `schedule_scheduler.log`、`schedule_main.log`、`schedule_test.log`
- 日志轮转: 每天轮转，保留7天

### 监控指标

- 处理数据量统计
- 成功率统计
- 错误率统计
- 执行时间统计

## 故障排除

### 常见问题

1. **数据库连接失败**
   - 检查网络连接
   - 验证数据库配置
   - 确认数据库服务状态

2. **大模型API调用失败**
   - 检查API密钥有效性
   - 验证网络连接
   - 确认API配额

3. **向量数据库操作失败**
   - 检查Qdrant服务状态
   - 验证集合和索引配置
   - 确认存储空间

### 调试方法

```bash
# 查看详细日志
tail -f logs/schedule_scheduler.log

# 测试数据库连接
python schedule/test_schedule.py --test db

# 测试大模型服务
python schedule/test_schedule.py --test llm
```

## 部署说明

### 开发环境

```bash
# 克隆项目
git clone <repository_url>
cd geo_ai

# 安装依赖
pip install -r requirements.txt

# 启动服务
python schedule/main.py --environment test
```

### 生产环境

```bash
# 使用systemd服务
sudo cp schedule/schedule.service /etc/systemd/system/
sudo systemctl enable schedule
sudo systemctl start schedule

# 或使用Docker
docker build -t geo-ai-schedule .
docker run -d --name schedule-service geo-ai-schedule
```

## 开发指南

### 添加新功能

1. 在相应模块中添加功能代码
2. 更新配置文件（如需要）
3. 添加测试用例
4. 更新文档

### 代码规范

- 使用类型注解
- 添加详细的文档字符串
- 遵循PEP 8代码风格
- 添加适当的错误处理

## 许可证

本项目采用MIT许可证。
