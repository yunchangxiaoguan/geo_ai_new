import asyncio
import httpx
import json
import random
from typing import Any, Optional
from qdrant_client import AsyncQdrantClient, models
from config.config import QDRANT_CONFIG


# 获取文本向量接口地址
url = "http://intrest.llm.mediaforce.cn/llm/getTextEmbed"

# 初始化 Qdrant 异步客户端
client = AsyncQdrantClient(
    url=QDRANT_CONFIG["host"],
    port=QDRANT_CONFIG["port"],
)


async def get_text_embedding(
        text: str,
        input_id: str = "temp_id",
        max_retries: int = 4,
        base_delay: float = 1.0,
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
        async with httpx.AsyncClient(timeout=20) as embed_client:
            try:
                response = await embed_client.post(url, headers=headers, json=payload)
                response.raise_for_status()  # 检查 HTTP 状态码
                data = response.json()
                text_vector = data.get("content", [None])[0]
                return text_vector
            except (httpx.HTTPError, json.JSONDecodeError, KeyError) as e:
                last_exception = e
                if attempt < max_retries:
                    delay = base_delay * (2 ** (attempt - 1)) + random.uniform(0, 0.5)
                    await asyncio.sleep(delay)

    raise last_exception


async def compute_similarity_from_qdrant(
    vector: list,
    collection: str,
    top_k: int = 3,
    threshold: float = 0.0,
    brand_code: str | int = 0,
):
    """
    在 qdrant 中查询最相似的向量
    优先查询 brand_code = 指定值，如果无结果则 fallback 到 brand_code = 0
    """
    use_vector = vector
    async def _search_with_brand_id(b_code: int | str):
        # score_threshold = 0 if b_code == 0 else threshold
        score_threshold = threshold

        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="brand_code",
                    match=models.MatchValue(value=b_code)
                )
            ]
        )

        return await client.search(
            collection_name=collection,
            query_vector=use_vector,
            score_threshold=score_threshold,
            limit=top_k,
            with_payload=True,
            query_filter=query_filter
        )

    async def _has_brand_code(b_code: int) -> bool:
        """
        查询 payload 中 brand_code == 给定值 的点是否存在。
        返回 True / False。
        """
        filter_condition = models.Filter(
            must=[
                models.FieldCondition(
                    key="brand_code",
                    match=models.MatchValue(value=b_code),
                )
            ]
        )

        result = await client.count(
            collection_name=collection,
            count_filter=filter_condition,
            exact=False
        )
        return result.count > 0


    results = []
    if brand_code == 0:
        results = await _search_with_brand_id(0)

    elif type(brand_code) == int and brand_code != 0:
        if await _has_brand_code(brand_code):
            results = await _search_with_brand_id(brand_code)
            if not results:
                results = await _search_with_brand_id(0)
                if results:
                    use_vector = await get_text_embedding(results[0].payload["standard_name"])
                    results_code = await _search_with_brand_id(brand_code)
                    if results_code:
                        results = results_code
        #     results = await _search_with_brand_id(0)
        #     if results:
        #         print(results[0].payload["standard_name"])
        #         use_vector = await get_text_embedding(results[0].payload["standard_name"])
        #         results_code = await _search_with_brand_id(brand_code)
        #         if results_code:
        #             results = results_code
        #         else:
        #             use_vector = vector
        #             results_code = await _search_with_brand_id(brand_code)
        #             if results_code:
        #                 results = results_code
        #     else:
        #         results = await _search_with_brand_id(brand_code)
        else:
            results = await _search_with_brand_id(0)
    else:
        results = await _search_with_brand_id(brand_code)
    formatted = [
            {
                "id": r.id,
                "score": round(float(r.score), 3),  # 转成 float，避免 numpy.float32 之类的问题
                "payload": r.payload
            }
            for r in results
        ]

    return formatted


if __name__ == "__main__":
    collection: str = "geo_brand_aliases"
    top_k = 3
    new_vector = asyncio.run(get_text_embedding("华为"))
    print(asyncio.run(compute_similarity_from_qdrant(new_vector, collection, top_k, 0.9, 0)))