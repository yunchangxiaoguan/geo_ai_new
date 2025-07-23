import asyncio
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from function.brand_creator import BrandCreator
from function.question_creater import QuestionCreator
from function.text_label import TextLabeler

app = FastAPI()
labeler = TextLabeler()
brands_creator = BrandCreator()
questions_creator = QuestionCreator()

class LabelRequest(BaseModel):
    label_type: str
    text: str
    companyId: str
    token: Optional[str] = None

class BrandRequest(BaseModel):
    brand: str
    url: str
    companyId: str
    token: Optional[str] = None


@app.post("/label")
async def label_text(req: LabelRequest) -> Any:
    try:
        result = await labeler.text_label(req.label_type, req.text, req.companyId, req.token)
        return {"code": 0, "data": result}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re:
        raise HTTPException(status_code=500, detail=str(re))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"未知错误: {e}")

@app.post("/brands_questions")
async def create_brands(req: BrandRequest) -> Any:
    try:
        result1_task = brands_creator.generate_all_brand_info(req.brand, req.companyId, req.token)
        result2_task = questions_creator.questions_creator(
            brand_type="step-1", brand=req.brand, url=req.url,
            company_id=req.companyId, token=req.token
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
        # raise HTTPException(status_code=500, detail=str(re))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"未知错误: {e}")


if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8999, help="服务端口，默认8999")
    args = parser.parse_args()

    uvicorn.run("main:app", host="0.0.0.0", port=args.port)