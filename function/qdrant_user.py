import datetime
from typing import Optional
import asyncio
import pymysql
from qdrant_client import AsyncQdrantClient
from qdrant_client.http.models import PointStruct
from utils.get_vector import get_text_embedding
from utils.normalize_all import normalize_text
from qdrant_client.http import models
from config.config import QDRANT_CONFIG, DORIS_CONFIG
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

BRAND_DORIS_NAME = "geo_brand_aliases"
PRODUCT_DORIS_NAME = "geo_brand_aliases"
BRAND_COLLECTION_NAME = "geo_brand_aliases"
PRODUCT_COLLECTION_NAME = "geo_product_aliases"

# 工具函数
async def generate_embedding(semaphore: asyncio.Semaphore, text: str):
    async with semaphore:
        return await get_text_embedding(normalize_text(text))


async def qdt_search_similar_brands(brand_name: str, if_one_brand: int, brand_id: int) -> list:
    """
    if_one_brand == 1, 从别名表里检索, 需要带上brand_id参数
    if_one_brand == 0, 从每日归一失败的表里检索, 无brand_id参数
    """
    vector = await get_text_embedding(normalize_text(brand_name))
    if if_one_brand == 1:
        key = "standard_name"
        response = await client.search(
            collection_name=BRAND_COLLECTION_NAME,
            query_vector=vector,
            score_threshold=0.9,
            with_payload=True,
            limit=1,
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="brand_code",
                        match=models.MatchValue(value=brand_id)
                    )
                ]
            )
        )
    else:
        key = "key"
        response = await client.search(
            collection_name=get_brand_vectors_collection(), # 未入库的品牌向量
            query_vector=vector,
            score_threshold=0.8,
            with_payload=True,
            limit=100
        )
    results = extract_payload_values(response, key)
    return results


async def qdt_upsert_data(
        upsert_type: str, uuids: list[str]):
    """
    根据 point_id 更新/插入 Qdrant 向量
    :param upsert_type: brand or product
    :param uuids: doris表中的uuid
    """
    # points = []
    # if upsert_type == "brand":
    #     try:
    #         brand_aliases = normalize_text(aliases)
    #         vector = await get_text_embedding(brand_aliases)
    #         points.append(
    #             models.PointStruct(
    #                 id= uuid,
    #                 vector=vector,
    #                 payload={
    #                     "brand_id": uuid,
    #                     "aliases": aliases,
    #                     "standard_name": standard_name,
    #                     "industry_code": industry_code,
    #                     "is_activate": 1
    #                 }
    #             )
    #         )
    #         await client.upsert(collection_name=BRAND_COLLECTION_NAME, points=points)
    #     except Exception as e:
    #         raise RuntimeError(e)
    # if upsert_type == "product":
    #     try:
    #         product_aliases = normalize_text(brand_name) + " " + normalize_text(aliases)
    #         vector = await get_text_embedding(product_aliases)
    #         points.append(
    #             models.PointStruct(
    #                 id= uuid,
    #                 vector=vector,
    #                 payload={
    #                     "brand_id": uuid,
    #                     "aliases": aliases,
    #                     "standard_name": standard_name,
    #                     "industry_code": industry_code,
    #                     "is_activate": 1,
    #                     "brand_name": brand_name
    #                 }
    #             )
    #         )
    #         await client.upsert(collection_name=PRODUCT_COLLECTION_NAME, points=points)
    #     except Exception as e:
    #         raise RuntimeError(e)
    semaphore = asyncio.Semaphore(40)
    conn = pymysql.connect(
        host=DORIS_CONFIG['host'],
        port=DORIS_CONFIG['port'],
        user=DORIS_CONFIG['user'],
        password=DORIS_CONFIG['password'],
        database=DORIS_CONFIG['database'],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )
    cursor = conn.cursor()

    if upsert_type == "brand":
        for single_uuid in uuids:
            sql = f"""
                    SELECT uuid, alias_name, standard_name, brand_id, standard_brand_id
                    FROM {BRAND_DORIS_NAME}
                    WHERE uuid = %s
                """
            cursor.execute(sql, (single_uuid,))
            row = cursor.fetchone()
            if not row:
                print(f"未找到 uuid={single_uuid} 对应的数据")
                continue
            vector = await generate_embedding(semaphore, row['alias_name'])
            point = PointStruct(
                id=row['uuid'],
                vector=vector,
                payload={
                    "aliases_id": row['uuid'],
                    "aliases": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "standard_id": row['standard_brand_id'],
                    "brand_code": row['brand_id'],
                }
            )
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, client.upsert, BRAND_COLLECTION_NAME, [point])
            print(f"已插入 uuid={single_uuid}")
    else:
        for single_uuid in uuids:
            sql = f"""
                SELECT uuid, brand_name, alias_name, standard_name, standard_product_id, standard_brand_id
                FROM {PRODUCT_DORIS_NAME}
                WHERE uuid = %s
            """
            cursor.execute(sql, (single_uuid,))
            row = cursor.fetchone()
            if not row:
                print(f"未找到 uuid={single_uuid} 对应的数据")
                continue

            brand_name = normalize_text(row.get('brand_name') or "")
            alias_name = normalize_text(row.get('alias_name') or "")
            text_to_embed = f"{brand_name} {alias_name}".strip()
            vector = await generate_embedding(semaphore, text_to_embed)
            point = PointStruct(
                id=row['uuid'],
                vector=vector,
                payload={
                    "brand_id": row['uuid'],
                    "brand_name": row['brand_name'],
                    "aliases": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "standard_brand_id": row['standard_brand_id'],
                    "standard_id": row['standard_product_id'],
                }
            )
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, client.upsert, PRODUCT_COLLECTION_NAME, [point])
            print(f"已插入 uuid={single_uuid}")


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
