from datetime import datetime, timedelta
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
    return today_str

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

FAILED_DATA_VECTORS_COLLECTION = "geo_vectors_cache"
BRAND_DORIS_NAME = "geo_brand_aliases"
PRODUCT_DORIS_NAME = "geo_product_aliases"
BRAND_COLLECTION_NAME = QDRANT_CONFIG["brand_collection"]
PRODUCT_COLLECTION_NAME = QDRANT_CONFIG["product_collection"]


# 工具函数
async def generate_embedding(semaphore: asyncio.Semaphore, text: str):
    async with semaphore:
        return await get_text_embedding(text)


async def qdt_search_similar_brands(brand_name: str, if_one_brand: int, brand_id: int = 0) -> list:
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
        key = "brand"
        response = await client.search(
            collection_name=FAILED_DATA_VECTORS_COLLECTION, # 未入库的品牌向量
            query_vector=vector,
            score_threshold=0.8,
            with_payload=True,
            limit=100,
            query_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="date",
                    match=models.MatchValue(value=datetime.today().strftime("%Y%m%d")),
                ),
                models.FieldCondition(
                    key="type",
                    match=models.MatchValue(value="brand")
                )
            ]
        )
        )
    results = extract_payload_values(response, key)
    return results


async def qdt_upsert_data(upsert_type: str, uuids: list[str]):
    """
    根据 point_id 更新/插入 Qdrant 向量，返回成功/失败统计
    :param upsert_type: brand 或 product
    :param uuids: Doris 表中的 uuid 列表
    :return: dict { total, success, failed, failed_uuids }
    """

    semaphore = asyncio.Semaphore(40)

    conn = None
    cursor = None
    points = []

    total = len(uuids)
    success = 0
    failed_uuids = []

    try:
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
            table_name = BRAND_DORIS_NAME
            collection_name = BRAND_COLLECTION_NAME
        else:
            table_name = PRODUCT_DORIS_NAME
            collection_name = PRODUCT_COLLECTION_NAME

        for single_uuid in uuids:
            try:
                # SQL 查询
                if upsert_type == "brand":
                    sql = f"""
                        SELECT uuid, alias_name, standard_name, brand_id, standard_brand_id
                        FROM {table_name}
                        WHERE uuid = %s
                    """
                else:
                    sql = f"""
                        SELECT uuid, brand_name, alias_name, standard_name, standard_brand_id
                        FROM {table_name}
                        WHERE uuid = %s
                    """

                cursor.execute(sql, (single_uuid,))
                row = cursor.fetchone()

                if not row:
                    print(f"[WARN] 未找到 uuid={single_uuid} 的 Doris 数据")
                    failed_uuids.append(single_uuid)
                    continue

                # 构建 embedding 文本
                if upsert_type == "brand":
                    text = normalize_text(row['alias_name'])
                else:
                    brand_name = normalize_text(row.get('brand_name') or "")
                    alias_name = normalize_text(row.get('alias_name') or "")
                    text = f"{brand_name} {alias_name}".strip()

                vector = await generate_embedding(semaphore, text)

                # 构建 payload
                if upsert_type == "brand":
                    payload = {
                        "alias_id": row['uuid'],
                        "alias": row['alias_name'],
                        "standard_name": row['standard_name'],
                        "standard_id": row['standard_brand_id'],
                        "brand_code": row['brand_id'],
                    }
                else:
                    payload = {
                        "brand_name": row['brand_name'],
                        "alias_id": row['uuid'],
                        "alias": row['alias_name'],
                        "standard_name": row['standard_name'],
                        "brand_code": row['standard_brand_id'],
                    }

                point = PointStruct(
                    id=row['uuid'],
                    vector=vector,
                    payload=payload
                )
                points.append(point)
                success += 1

            except Exception as row_err:
                print(f"[ERROR] 处理 uuid={single_uuid} 异常: {row_err}")
                failed_uuids.append(single_uuid)
                continue

        # Qdrant upsert
        if points:
            try:
                await client.upsert(
                    collection_name=collection_name,
                    points=points
                )
            except Exception as upsert_err:
                print(f"[ERROR] Qdrant 批量 upsert 失败: {upsert_err}")
                failed_uuids.extend([p.id for p in points])
                success = success - len(points)
                points = []

    except Exception as conn_err:
        print(f"[ERROR] 数据库连接或初始化异常: {conn_err}")

    finally:
        if cursor:
            try:
                cursor.close()
            except:
                pass

        if conn:
            try:
                conn.close()
            except:
                pass

    return {
        "total": total,
        "success": success,
        "failed": len(failed_uuids),
        "failed_uuids": failed_uuids
    }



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
    brand = "北京天安门"
    uuid = "000ed2f0-5bd9-482b-9c5d-618f3770e77f"
    industry_code = 10
    aliases = "大麦植发医院"
    standard_name = "大麦微针植发"
    res = asyncio.run(qdt_search_similar_brands(brand_name=brand, if_one_brand=0))
    # res = asyncio.run(qdt_upsert(upsert_type="brand", uuid=uuid, aliases=aliases, standard_name=standard_name, industry_code=industry_code))
    # res = asyncio.run(qdt_delete(delete_type="brand", point_ids=uuid))
    print(res)
