import asyncio
import httpx
import json
import random
from typing import Any, Optional

url = "http://intrest.llm.mediaforce.cn/llm/getTextEmbed"

async def get_text_embedding(
    text: str,
    input_id: str = "temp_id",
    max_retries: int = 4,
    base_delay: float = 1.0
) -> Optional[Any]:
    headers = {"Content-Type": "application/json"}
    payload = {
        "input": [
            {
                "id": input_id,
                "title": text,
                "content": ""
            }
        ]
    }

    last_exception: Optional[Exception] = None

    for attempt in range(1, max_retries + 1):
        async with httpx.AsyncClient(timeout=20) as client:
            try:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()  # 检查 HTTP 状态码
                data = response.json()
                return data.get("content", [None])[0]
            except (httpx.HTTPError, json.JSONDecodeError, KeyError) as e:
                last_exception = e
                if attempt < max_retries:
                    delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 0.5)
                    await asyncio.sleep(delay)

    # 如果全部失败，返回 None 或抛出最后一次异常
    # return None
    raise last_exception

async def compute_similarity_from_qdrant(vector: list, collection: str, top_k: int, threshold: int):
    
if __name__ == "__main__":
    print(asyncio.run(get_text_embedding("抖音 asdD", "hayy123")))