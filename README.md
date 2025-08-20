## GEO 项目大模型部分接口

###
目前用于 **GEO_V2.0** 生产环境

### 使用uv管理环境
```bash
  uv venv .venv
  source .venv/bin/activate
  uv pip install -r requirements.txt
```


### 启动、停止、状态查询
```bash 
  chmod +x service.sh
  ./service.sh start 端口号
  ./service.sh stop 端口号
  ./service.sh status 端口号
```

### 打标接口 /label

### 品牌配置及问题生成接口 /brands_questions

### 引文内容类型分类接口 /article_classify

### tag 标签情感分类接口 /tag_sent

### 策略名及策略建议内容生成接口 /create_strategy_info

###     