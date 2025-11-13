import asyncio
import os
import json
import pymysql
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct
from utils.get_vector import get_text_embedding
from utils.name_standardization import normalize_text
from typing import List, Union
from insert_brand_doris2qdrant import  save_checkpoint, load_checkpoint, generate_embedding

# -----------------------------
# 配置
# -----------------------------
CHECKPOINT_FILE = "last_pd_uuid_checkpoint.json"
BATCH_SIZE = 50
MAX_CONCURRENCY = 25  # 同时生成向量数量

# -----------------------------
# 主逻辑
# -----------------------------
async def insert_vectors_from_doris(
    doris_config: dict,
    table_name: str,
    vector_collection: str,
    qdrant_config: dict,
    batch_size: int = BATCH_SIZE,
    uuid: Union[str, List[str]] = None,
):
    # Doris 连接
    conn = pymysql.connect(
        host=doris_config['host'],
        port=doris_config['port'],
        user=doris_config['user'],
        password=doris_config['password'],
        database=doris_config['database'],
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )
    cursor = conn.cursor()

    # Qdrant 连接
    client = QdrantClient(
        host=qdrant_config.get('host', 'localhost'),
        port=qdrant_config.get('port', 6333),
        api_key=qdrant_config.get('api_key', None)
    )

    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

    # -----------------------------
    # 单条或指定 UUID 列表插入
    # -----------------------------
    if uuid:
        if isinstance(uuid, str):
            uuid_list = [uuid]
        else:
            uuid_list = uuid  # 已经是 list

        for single_uuid in uuid_list:
            sql = f"""
                SELECT uuid, brand_name, alias_name, standard_name, brand_id
                FROM {table_name}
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
                    "brand_code": row['brand_id'],
                }
            )
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, client.upsert, vector_collection, [point])
            print(f"已插入 uuid={single_uuid}")

        cursor.close()
        conn.close()
        return

    # -----------------------------
    # 全量插入
    # -----------------------------
    last_uuid = load_checkpoint()
    while True:
        if last_uuid:
            sql = f"""
                SELECT uuid, brand_name, alias_name, standard_name, brand_id
                FROM {table_name}
                WHERE uuid > %s
                ORDER BY uuid
                LIMIT %s
            """
            params = (last_uuid, batch_size)
        else:
            sql = f"""
                SELECT uuid, brand_name, alias_name, standard_name, brand_id
                FROM {table_name}
                ORDER BY uuid
                LIMIT %s
            """
            params = (batch_size,)

        cursor.execute(sql, params)
        rows = cursor.fetchall()
        if not rows:
            break

        embeddings: List[List[float]] = await asyncio.gather(*[
            generate_embedding(
                semaphore,
                f"{normalize_text(row.get('brand_name') or '')} {normalize_text(row.get('alias_name') or '')}".strip()
            )
            for row in rows
        ])

        points = [
            PointStruct(
                id=row['uuid'],
                vector=vec,
                payload={
                    "product_id": row['uuid'],
                    "brand_name": row['brand_name'],
                    "aliases": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "brand_code": row['brand_id'],
                },
            )
            for row, vec in zip(rows, embeddings)
        ]

        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, client.upsert, vector_collection, points)

        last_uuid = rows[-1]['uuid']
        save_checkpoint(last_uuid)
        print(f"已插入 {len(points)} 条数据，最后 uuid={last_uuid}")

    cursor.close()
    conn.close()
    print("全量插入完成！")


# -----------------------------
# 示例调用
# -----------------------------
if __name__ == "__main__":
    doris_config_test = {
        "host": "192.168.67.140",
        "port": 9030,
        "user": "bfd_bmf_test",
        "password": "bfd_ibg_mf@168",
        "database": "bfd_geo_data_v1"
    }

    qdrant_config_test = {
        "host": "192.168.67.191",
        "port": 6333
    }

    # 多条插入
    asyncio.run(insert_vectors_from_doris(
        doris_config_test,
        table_name="geo_product_aliases",
        vector_collection="geo_product_aliases",
        qdrant_config=qdrant_config_test,
        uuid=[
            "64676cc6-b961-46a9-b1bc-d3736b29f6cd",
"c7eb8d89-16d0-4b10-a46c-283509f0d897",
"c9a25e17-1c78-411f-b153-83eee24080ad",
"eca3b9bb-d704-4aaa-8bbc-c636096cdd04",
"21321588-662e-4d8e-9e05-49f8cab9c64d",
"39dc2074-2ad2-4e99-8e07-313bcaaa53e9",
"503e8b84-1f01-44ee-ad16-558ce5106b5c",
"b047f34e-9f91-4cf3-9046-648489177114",
"c19531f5-0f93-45a4-8356-ca873ea14e4e",
"56ca3f6c-35a0-4c84-8a67-11ed5248de72",
"f0e5f081-09d3-4c80-bb7c-806874c1eeaf",
"56ff77b5-43da-4469-8b3c-22dd7e9b18b5",
"7545d2c1-dcac-4d2a-a312-809f0d0e9aff",
"8c5fdc43-d961-44cd-965e-9a41c3495c10",
"abe76a83-c974-43a4-b8fb-6a26d7709701",
"1af5284e-9d39-4303-b8a8-b1edcaf2f487",
"505dc148-e886-458c-8186-d691770f034b",
"8b131158-1fd4-48d9-9c78-89fab6141b71",
"b4b3fae5-2118-4249-a2b4-d09846a220c9",
"c62f7812-79f8-4f61-9d03-baed45dd283f",
"a437fd43-31ee-46ff-ab5c-c62f6be78f7a",
"3e0fb779-e11b-4bdf-a32c-05508f92fcdb",
"5b23ae6a-cb30-44ba-b77c-d7fbd4efd27a",
"7558ec6b-079c-4ff2-8145-6c73c054c90d",
"e00174dd-a3b2-4502-b4df-c03e82f90c62",
        ]
    ))

    # 全量插入
    # asyncio.run(insert_vectors_from_doris(
    #     doris_config_test,
    #     table_name="geo_product_aliases",
    #     vector_collection="geo_product_aliases",
    #     qdrant_config=qdrant_config_test
    # ))