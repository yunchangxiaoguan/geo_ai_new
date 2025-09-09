import asyncio
from typing import Any, Optional
import traceback
import logging
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from contextlib import asynccontextmanager

from function.brand_creator import BrandCreator
from function.question_creater import QuestionCreator
from function.article_content_classify import article_content_classify
from function.answer_label import TextLabeler
from function.text_sentiment import article_sent
from function.article_creater import strategy_creator, article_content_creator
from scheduler import start_scheduler_on_startup

@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动定时任务
    scheduler = start_scheduler_on_startup()
    logger.info("FastAPI 启动完成，定时任务已注册")
    try:
        yield
    finally:
        # 可以在这里做关闭前的清理工作
        logger.info("FastAPI 正在关闭，清理资源...")

app = FastAPI(lifespan=lifespan)

labeler = TextLabeler()
brands_creator = BrandCreator()
questions_creator = QuestionCreator()

class LabelRequest(BaseModel):
    label_type: str
    text: str
    companyId: str

class BrandRequest(BaseModel):
    brand: str
    url: str
    companyId: str

class ArticleSentRequest(BaseModel):
    title: str
    summary: str
    companyId: str

class ArticleClassifyRequest(BaseModel):
    title: str
    summary: str
    companyId: str

class StrategyRequest(BaseModel):
    brand: str
    topic: str
    article_type: list
    urls: list
    companyId: str
    product: Optional[str] = None

class ArticleCreateRequest(BaseModel):
    brand: str
    production: Optional[str] = None
    title: str
    summary: str
    url: str
    web_type: str
    article_type: str
    strategy_title: str
    suggestion: str
    customer_request: Optional[str] = None
    companyId: str

logger = logging.getLogger(__name__)

# 答案信息抽取
@app.post("/label")
async def label_text(req: LabelRequest, token: Optional[str] = None) -> Any:
    try:
        result = await labeler.text_label(req.label_type, req.text, req.companyId, token)
        return {"code": 0, "data": result}
    except ValueError as ve:
        logger.error(f"ValueError: {ve}\n{traceback.format_exc()}")
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re:
        logger.error(f"RuntimeError: {re}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=str(re))
    except Exception as e:
        logger.error(f"Unexpected error: {e}\n{traceback.format_exc()}")
        raise HTTPException(status_code=500, detail=f"未知错误: {e}")

# 标签情感分类接口
@app.post("/article_sent")
async def tag_sent_endpoint(req: ArticleSentRequest, token: Optional[str] = None):
    try:
        result = await article_sent(title=req.title, summary= req.summary, company_id=req.companyId, token=token)
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 引文内容类型分类接口
@app.post("/article_classify")
async def article_content_classify(req: ArticleClassifyRequest, token: Optional[str] = None):
    try:
        result = await article_content_classify(req.title, req.summary, req.companyId, token)
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 品牌问题生成接口
@app.post("/brands_questions")
async def create_brands(req: BrandRequest, token: Optional[str] = None) -> Any:
    try:
        result1_task = brands_creator.generate_all_brand_info(brand=req.brand, company_id=req.companyId, token=token)
        result2_task = questions_creator.questions_creator(
            brand_type="step-1", brand=req.brand, url=req.url,
            company_id=req.companyId, token=token
        )

        result1, result2 = await asyncio.gather(result1_task, result2_task)

        result = {
            "companyId": req.companyId,
            "brand": {
                "brandName": req.brand,
                "officialWebsite": req.url
            },
            "competitorBrands": result1.get("competitorBrands", []),
            "products": result1.get("products", []),
            "marketingTopic": [
                {
                    "topicName": item.get("topic", ""),
                    "questionList": [{"question": q} for q in item.get("questions", [])]
                }
                for item in result2
            ]
        }

        return {"code": 0, "data": result}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re:
        return {"code": 500, "msg": str(re)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"未知错误: {e}")


# 生成优化策略标题接口
@app.post("/create_strategy_info")
async def create_strategy(req: StrategyRequest, token: Optional[str] = None):

    try:
        result = await strategy_creator(
            brand=req.brand, topic=req.topic, article_type=req.article_type, urls=req.urls, product= req.product, company_id=req.companyId, token=token
        )

        return {"code": 0, "data": result}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/create_article")
async def create_article(req: ArticleCreateRequest, token: Optional[str] = None):
    async def event_stream():
        try:
            async for chunk in article_content_creator(
                brand=req.brand, product=req.production, title=req.title, summary=req.summary, url=req.url,
                web_type=req.web_type, article_type=req.article_type, strategy_title=req.strategy_title,
                suggestion=req.suggestion, company_id=req.companyId,
                customer_request=req.customer_request, token=token
            ):
                yield chunk
        except Exception as e:
            yield f"data: 生成例文失败: {e}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8999, help="服务端口，默认8999")
    args = parser.parse_args()

    # 启动接口服务
    uvicorn.run("main:app", host="0.0.0.0", port=args.port, log_level="info")