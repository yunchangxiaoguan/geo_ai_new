import datetime
from typing import Optional

from qdrant_client import AsyncQdrantClient
from utils.get_vector import get_text_embedding
from utils.normalize_all import normalize_text
from qdrant_client.http import models
from config.config import QDRANT_CONFIG
from functools import lru_cache

@lru_cache(maxsize=1)
def _get_cached_brand_vectors_collection():
    """缓存当天的 collection 名称"""
    today_str = datetime.date.today().strftime("%Y%m%d")
    return f"geo_brand_vectors_{today_str}"

def get_brand_vectors_collection() -> str:
    """自动更新缓存，返回当天的 collection 名称"""
    cached_name = _get_cached_brand_vectors_collection()
    today_str = datetime.date.today().strftime("%Y%m%d")
    if cached_name.endswith(today_str):
        # 仍然是当天，直接返回缓存
        return cached_name
    # 日期变化，清除缓存并重新生成
    _get_cached_brand_vectors_collection.cache_clear()
    return _get_cached_brand_vectors_collection()


client = AsyncQdrantClient(
    url=QDRANT_CONFIG["host"],
    port=QDRANT_CONFIG["port"]
)

BRAND_COLLECTION_NAME = "geo_brand_aliases"
PRODUCT_COLLECTION_NAME = "geo_product_aliases"


async def qdt_search_similar_brands(brand_name, if_one_brand) -> list:
    if if_one_brand == 1:
        collection_name = BRAND_COLLECTION_NAME
        key = "standard_name"
        score_threshold = 0.9
        limit = 1
    else:
        brand_vectors_collection = get_brand_vectors_collection()  # 未入库的品牌向量
        collection_name = brand_vectors_collection
        key = "key"
        score_threshold = 0.8
        limit = 100
    vector = await get_text_embedding(normalize_text(brand_name))
    response = await client.search(
        collection_name=collection_name,
        query_vector=vector,
        score_threshold=score_threshold,
        with_payload=True,
        limit=limit
    )
    results = extract_payload_values(response, key)
    return results


async def qdt_upsert_data(
        upsert_type, uuid, aliases, standard_name,
        industry_code, brand_name: Optional[str] = None
):
    """
            根据 point_id 删除 Qdrant 向量
            :param upsert_type: brand or product
            :param uuid: doris表中的uuid
            :param aliases: 品牌/产品别名
            :param standard_name: 品牌/产品标准名
            :param industry_code: 品牌行业代码
            :param brand_name: 产品对应的品牌标准名，只有插入产品时需要
            """
    points = []
    if upsert_type == "brand":
        try:
            brand_aliases = normalize_text(aliases)
            vector = await get_text_embedding(brand_aliases)
            points.append(
                models.PointStruct(
                    id= uuid,
                    vector=vector,
                    payload={
                        "brand_id": uuid,
                        "aliases": aliases,
                        "standard_name": standard_name,
                        "industry_code": industry_code,
                        "is_activate": 1
                    }
                )
            )
            await client.upsert(collection_name=BRAND_COLLECTION_NAME, points=points)
        except Exception as e:
            raise RuntimeError(e)
    if upsert_type == "product":
        try:
            product_aliases = normalize_text(brand_name) + " " + normalize_text(aliases)
            vector = await get_text_embedding(product_aliases)
            points.append(
                models.PointStruct(
                    id= uuid,
                    vector=vector,
                    payload={
                        "brand_id": uuid,
                        "aliases": aliases,
                        "standard_name": standard_name,
                        "industry_code": industry_code,
                        "is_activate": 1,
                        "brand_name": brand_name
                    }
                )
            )
            await client.upsert(collection_name=PRODUCT_COLLECTION_NAME, points=points)
        except Exception as e:
            raise RuntimeError(e)


async def qdt_delete_data(delete_type, point_ids: list[str|int]):
    """
        根据 point_id 删除 Qdrant 向量
        :param delete_type: brand or product
        :param point_ids: 需要删除的 point_id 列表
        """
    if delete_type == "brand":
        try:

           await client.delete(
               collection_name=BRAND_COLLECTION_NAME,
               points_selector=models.PointIdsList(points=point_ids)
           )
        except Exception as e:
            raise RuntimeError(e)
    if delete_type == "product":
        try:
            await client.delete(
               collection_name=PRODUCT_COLLECTION_NAME,
                points_selector=models.PointIdsList(points=point_ids)
            )
        except Exception as e:
            raise RuntimeError(e)


def extract_payload_values(points, key: str) -> list:
    values = []
    for point in points:
        if point.payload and key in point.payload:
            values.append(point.payload[key])
    return values


#大麦植发医院
if __name__ == '__main__':
    import asyncio
    brand = "哈药六厂"
    uuid = "000ed2f0-5bd9-482b-9c5d-618f3770e77f"
    industry_code = 10
    aliases = "大麦植发医院"
    standard_name = "大麦微针植发"
    res = asyncio.run(qdt_search_similar_brands(brand_name=brand, if_one_brand=0))
    # res = asyncio.run(qdt_upsert(upsert_type="brand", uuid=uuid, aliases=aliases, standard_name=standard_name, industry_code=industry_code))
    # res = asyncio.run(qdt_delete(delete_type="brand", point_ids=uuid))
    print(res)
