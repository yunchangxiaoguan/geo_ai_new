# 读取doris中is_active = 0 的数据，并删除向量库里的对应数据
import asyncio
import pymysql
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from config.config import DORIS_CONFIG, QDRANT_CONFIG


# Doris 连接配置
doris_default_config = {
    "host": DORIS_CONFIG["host"],
    "port": DORIS_CONFIG["port"],
    "user": DORIS_CONFIG["user"],
    "password": DORIS_CONFIG["password"],
    "database": DORIS_CONFIG["database"]
}

# Qdrant 连接配置
qdrant_default_config = {
        "host": QDRANT_CONFIG["host"],
        "port": QDRANT_CONFIG["port"]
    }

async def get_inactive_uuids():
    """从 Doris 查询 is_active=0 的 uuid"""
    conn = pymysql.connect(
        host=doris_default_config["host"],
        port=doris_default_config["port"],
        user=doris_default_config["user"],
        password=doris_default_config["password"],
        database=doris_default_config["database"]
    )
    try:
        with conn.cursor() as cursor:
            sql = "SELECT uuid FROM geo_brand_aliases WHERE is_active = 0"
            cursor.execute(sql)
            results = cursor.fetchall()
            uuids = [row[0] for row in results]
            print(uuids)
            return uuids
    finally:
        conn.close()

async def delete_vectors_by_brand_uuids(qdrant_config, uuids):
    """批量删除 Qdrant 中 payload.brand_id 在 uuids 内的向量"""
    client = QdrantClient(host=qdrant_config["host"], port=qdrant_config["port"])
    collection = "geo_brand_aliases_master"

    # 构造 Filter
    delete_filter = rest.Filter(
        must=[
            rest.FieldCondition(
                key="alias_id",
                match=rest.MatchAny(any=uuids)
            )
        ]
    )

    client.delete(
        collection_name=collection,
        points_selector=delete_filter
    )
    print(f"批量删除 {len(uuids)} 条向量 (brand_id in uuids)")


async def delete_vectors_by_product_uuids(qdrant_config, uuids):
    """批量删除 Qdrant 中 payload.brand_id 在 uuids 内的向量"""
    client = QdrantClient(host=qdrant_config["host"], port=qdrant_config["port"])
    collection = "geo_product_aliases"

    # 构造 Filter
    delete_filter = rest.Filter(
        must=[
            rest.FieldCondition(
                key="alias_id",
                match=rest.MatchAny(any=uuids)
            )
        ]
    )

    client.delete(
        collection_name=collection,
        points_selector=delete_filter
    )
    print(f"批量删除 {len(uuids)} 条向量 (product_id in uuids)")


async def main():
    qdrant_config_pd = {
        "host": "192.168.67.191",
        "port": 6333
    }
    qdrant_config_test = {
        "host": "192.168.67.131",
        "port": 6333
    }

    uuids = [
        "7a6f92d4-3ee1-4e68-839b-8781af808b4d",
    ]
    if not uuids:
        print("没有需要删除的 uuid")
        return
    print(f"待删除 {len(uuids)} 条 uuid")
    await delete_vectors_by_product_uuids(qdrant_config_pd, uuids)
    await delete_vectors_by_product_uuids(qdrant_config_test, uuids)
    await delete_vectors_by_brand_uuids(qdrant_config_pd, uuids)
    await delete_vectors_by_brand_uuids(qdrant_config_test, uuids)


if __name__ == "__main__":
    asyncio.run(main())