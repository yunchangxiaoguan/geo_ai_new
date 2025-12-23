import asyncio
from typing import Any, Optional
import traceback
import logging
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from starlette.middleware.cors import CORSMiddleware

from function.brand_creator import BrandCreator
from function.question_creater import QuestionCreator
from function.article_classify import article_classify
from function.answer_label import TextLabeler
from function.text_sentiment import article_sent
from function.article_creater import strategy_creator, article_content_creator
from function.industry_classify import industry_classify
from function.question_classify import question_classify
from function.qdrant_user import qdt_upsert_data, qdt_delete_data, qdt_search_similar_brands


app = FastAPI()

# 注册中间件  解决跨域问题
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


labeler = TextLabeler()
brands_creator = BrandCreator()
questions_creator = QuestionCreator()

class LabelRequest(BaseModel):
    brand: str
    mode: str = "normal"
    product: str = ""
    label_type: str = "default"
    question: str = ""
    text: str
    companyId: str | int
    brand_id: str | int
    if_store: bool | None = True

class BrandRequest(BaseModel):
    brand: str
    url: str
    companyId: str

class ArticleSentRequest(BaseModel):
    brand: str
    title: Optional[str] = None
    summary: Optional[str] = None
    companyId: str

class ArticleClassifyRequest(BaseModel):
    brand: str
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

class IndustryClassifyRequest(BaseModel):
    brand: str
    companyId: str

class QdtSearchBrandRequest(BaseModel):
    search_type:int
    brand: str
    brand_id: int
    companyId: str

class QdtUpsertRequest(BaseModel):
    upsert_type: str
    uuids: list[str]
    companyId: str

class QdtDelRequest(BaseModel):
    delete_type: str
    uuids: list[str]
    companyId: str

class BrandInfoRequest(BaseModel):
    brand: str
    url: str
    industry: str
    companyId: str

class QuestionClassifyRequest(BaseModel):
    question: str
    companyId: str


logger = logging.getLogger(__name__)

# 答案信息抽取
@app.post("/label")
async def label_text(req: LabelRequest, token: Optional[str] = None) -> Any:
    try:
        result = await labeler.text_label(
            mode=req.mode, label_type=req.label_type, if_store=req.if_store,
            brand=req.brand, product=req.product, question=req.question, text=req.text,
            company_id=req.companyId, brand_id=req.brand_id,
        )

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
    if req.summary is None and req.title is None:
        return {"code": 0, "data": "1"}
    try:
        result = await article_sent(brand=req.brand ,title=req.title, summary= req.summary, company_id=req.companyId, token=token)
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 引文内容类型分类接口
@app.post("/article_classify")
async def article_content_classify(req: ArticleClassifyRequest, token: Optional[str] = None):
    try:
        result = await article_classify(req.brand, req.title, req.summary, req.companyId, token)
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# 品牌问题生成接口
@app.post("/brands_questions")
async def create_brands(req: BrandRequest, token: Optional[str] = None) -> Any:
    try:
        result1 = await brands_creator.generate_all_brand_info(brand=req.brand, company_id=req.companyId, token=token)
        result2 = await questions_creator.questions_creator(
            brand_type="step-1", brand=req.brand, url=req.url,
            company_id=req.companyId, token=token
        )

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
        raise HTTPException(status_code=400, detail=str(re))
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


# 加入心跳检测机制的流式接口
# @app.post("/create_article")
# async def create_article(req: ArticleCreateRequest, token: Optional[str] = None):
#
#     HEARTBEAT_INTERVAL: int = 15  # 秒
#
#     async def event_stream():
#         stop_event = asyncio.Event()
#
#         async def heartbeat():
#             while not stop_event.is_set():
#                 await asyncio.sleep(HEARTBEAT_INTERVAL)
#                 yield "data: ping\n\n"
#
#         async def main_stream():
#             try:
#                 async for chunk in article_content_creator(
#                     brand=req.brand, product=req.production, title=req.title, summary=req.summary, url=req.url,
#                     web_type=req.web_type, article_type=req.article_type, strategy_title=req.strategy_title,
#                     suggestion=req.suggestion, company_id=req.companyId,
#                     customer_request=req.customer_request, token=token
#                 ):
#                     yield chunk
#             except Exception as e:
#                 yield f"data: 生成例文失败: {e}\n\n"
#             finally:
#                 stop_event.set()
#
#         hb = heartbeat()
#         main = main_stream()
#
#         while True:
#             # 优先产出主流内容
#             chunk = await anext(main, None)
#             if chunk:
#                 yield chunk
#                 continue
#
#             # 主流结束 → 退出循环
#             if chunk is None:
#                 break
#
#             # 无主流内容 → 发心跳
#             hb_chunk = await anext(hb, None)
#             if hb_chunk:
#                 yield hb_chunk
#
#     return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/industry_classify")
async def industry_classifier(req: IndustryClassifyRequest, token: Optional[str] = None):
    try:
        result = await industry_classify(brand=req.brand, company_id=req.companyId, token=token)
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/question_classify")
async def question_classifier(req: QuestionClassifyRequest, token: Optional[str] = None):
    try:
        result = await question_classify(question=req.question, company_id=req.companyId, token=token)
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/qdt/search")
async def qdt_search(req: QdtSearchBrandRequest, token: Optional[str] = None):
    try:
        result = await qdt_search_similar_brands(
            brand_name=req.brand,
            if_one_brand=req.search_type,
            brand_id=req.brand_id
        )

        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/qdt/upsert")
async def qdt_upsert(req: QdtUpsertRequest, token: Optional[str] = None):
    try:
        result = await qdt_upsert_data(
            req.upsert_type, req.uuids
        )
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/qdt/delete")
async def qdt_delete(req: QdtDelRequest, token: Optional[str] = None):
    try:
        await qdt_delete_data(req.delete_type, req.uuids)
        return {"code": 0, "data": "Success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/getBrandInfo")
async def get_brand_info(req: BrandInfoRequest, token: Optional[str] = None):
    try:
        result = await brands_creator.brand_info(
            brand=req.brand, brand_url= req.url, industry=req.industry, company_id=req.companyId, token=token
        )
        return {"code": 0, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))



if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8999, help="服务端口，默认8999")
    args = parser.parse_args()

    # 启动接口服务
    uvicorn.run("main:app", host="0.0.0.0", port=args.port, reload=True, log_level="info")