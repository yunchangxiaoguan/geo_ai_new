import asyncio
import pymysql
import json
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct
from utils.name_standardization import normalize_text
from typing import List, Union
from utils.get_vector import get_text_embedding
from insert_brand_doris2qdrant import save_checkpoint, load_checkpoint, generate_embedding

# -----------------------------
# 配置
# -----------------------------
CHECKPOINT_FILE = "last_pd_uuid_checkpoint.json"
BATCH_SIZE = 100
MAX_CONCURRENCY = 25  # 同时生成向量数量


# -----------------------------
# 工具函数
# -----------------------------
def save_checkpoint(last_uuid: str):
    with open(CHECKPOINT_FILE, "w") as f:
        json.dump({"last_uuid": last_uuid}, f)


def load_checkpoint() -> str:
    if os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r") as f:
            data = json.load(f)
            return data.get("last_uuid")
    return None


async def generate_embedding(semaphore: asyncio.Semaphore, text: str):
    async with semaphore:
        return await get_text_embedding(normalize_text(text))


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
        api_key=qdrant_config.get('api_key', None),
        timeout=10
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
                SELECT uuid, brand_name, alias_name, standard_name, standard_brand_id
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
                    "brand_name": row['brand_name'],
                    "alias_id": row['uuid'],
                    "alias": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "brand_code": row['standard_brand_id'],
                }
            )
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, client.upsert, vector_collection, [point])
            print(f"已插入 uuid={single_uuid}")

        cursor.close()
        conn.close()

    # -----------------------------
    # 全量插入
    # -----------------------------
    last_uuid = load_checkpoint()
    while True:
        if last_uuid:
            sql = f"""
                SELECT uuid, brand_name, alias_name, standard_name, standard_brand_id
                FROM {table_name}
                WHERE is_active = 1 AND uuid > %s
                ORDER BY uuid
                LIMIT %s
            """
            params = (last_uuid, batch_size)
        else:
            sql = f"""
                SELECT uuid, brand_name, alias_name, standard_name, standard_brand_id
                FROM {table_name}
                WHERE is_active = 1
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
                    "brand_name": row['brand_name'],
                    "alias_id": row['uuid'],
                    "alias": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "brand_code": row['standard_brand_id'],
                }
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
        "database": "mf_data_product_test"   ## "bfd_geo_data_v1"
    }

    qdrant_config_test = {
        "host": "192.168.67.131",
        "port": 6333
    }

    # 多条插入
    # asyncio.run(insert_vectors_from_doris(
    #     doris_config_test,
    #     table_name="geo_product_aliases",
    #     vector_collection="geo_product_aliases",
    #     qdrant_config=qdrant_config_test,
    #     uuid=[
    #         "64676cc6-b961-46a9-b1bc-d3736b29f6cd",
    #     ]
    # ))

    # 全量插入
    asyncio.run(insert_vectors_from_doris(
        doris_config_test,
        table_name="geo_product_aliases",
        vector_collection="geo_product_aliases",
        qdrant_config=qdrant_config_test
    ))