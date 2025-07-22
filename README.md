## GEO 项目大模型部分接口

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

### 生成问题接口 /brands_questions