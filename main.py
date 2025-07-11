from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from function.text_label import TextLabeler

app = FastAPI()
labeler = TextLabeler()

class LabelRequest(BaseModel):
    label_type: str
    text: str

@app.post("/label")
async def label_text(req: LabelRequest) -> Any:
    try:
        result = await labeler.text_label(req.label_type, req.text)
        return {"code": 0, "data": result}
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except RuntimeError as re:
        raise HTTPException(status_code=500, detail=str(re))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"未知错误: {e}")


if __name__ == "__main__":
    import uvicorn
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8999, help="服务端口，默认8999")
    args = parser.parse_args()

    uvicorn.run("main:app", host="0.0.0.0", port=args.port)