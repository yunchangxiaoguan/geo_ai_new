# 安装依赖：pip install fastapi uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from config import StandardizationConfig
from standardizer import ImprovedBrandProductStandardizer

# 初始化标准化器
config = StandardizationConfig()
standardizer = ImprovedBrandProductStandardizer(config)

# 定义请求体模型
class StandardizeRequest(BaseModel):
    brand: str = ""
    product: str = ""

# 定义响应体模型
class StandardizeResponse(BaseModel):
    final_brand: str
    final_product: str
    confidence_brand: float
    confidence_product: float

# 创建 FastAPI 应用
app = FastAPI(title="品牌产品标准化接口", version="1.0")

@app.post("/standardize", response_model=StandardizeResponse)
def standardize(data: StandardizeRequest):
    """
    标准化品牌和产品
    """
    try:
        result = standardizer.standardize(data.brand, data.product)
        return StandardizeResponse(
            final_brand=result.final_brand,
            final_product=result.final_product,
            confidence_brand=result.confidence_scores.get("brand", 0.0),
            confidence_product=result.confidence_scores.get("product", 0.0)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--host", type=str, default="0.0.0.0", help="绑定地址")
    parser.add_argument("--port", type=int, default=10012, help="服务端口")
    args = parser.parse_args()

    uvicorn.run("接口:app", host=args.host, port=args.port, reload=False)