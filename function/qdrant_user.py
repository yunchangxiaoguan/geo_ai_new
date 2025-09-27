from typing import List, Optional

from qdrant_client import AsyncQdrantClient
from utils.get_vector import get_text_embedding
from utils.normalize_all import normalize_text
from utils.name_standardization import name_standard_local
from qdrant_client.http import models


client = AsyncQdrantClient("http://192.168.67.132:6333")

BRAND_COLLECTION_NAME = "brand_aliases_0828"
PRODUCT_COLLECTION_NAME = "product_aliases_0828"


async def qdt_search_similar_brand(brand_name):
    result = await name_standard_local(brand_name, "", log_failed=False, limit=1)
    if result.get('is_standard_brand') == 1:
        return result.get('final_brand')
    else:
        return None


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


async def find_similar_brands(
    brand,
    brand_threshold: float = 0.87,
):
    vector = await get_text_embedding(brand)
    similar_brands = []


#大麦植发医院
if __name__ == '__main__':
    import asyncio
    brand = "雍禾植发机构"
    uuid = "000ed2f0-5bd9-482b-9c5d-618f3770e77f"
    industry_code = 10
    aliases = "大麦植发医院"
    standard_name = "大麦微针植发"
    res = asyncio.run(qdt_search_similar_brand(brand_name=brand))
    # res = asyncio.run(qdt_upsert(upsert_type="brand", uuid=uuid, aliases=aliases, standard_name=standard_name, industry_code=industry_code))
    # res = asyncio.run(qdt_delete(delete_type="brand", point_ids=uuid))
    print(res)
