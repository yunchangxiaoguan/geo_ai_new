import asyncio
import pymysql
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct
from utils.get_vector import get_text_embedding
from utils.name_standardization import normalize_text

async def insert_vectors_from_doris(
    doris_config: dict,
    table_name: str,
    vector_collection: str,
    qdrant_config: dict,
    batch_size: int = 2
):
    """
    从Doris读取uuid, aliases_name, standard_name，生成向量并插入Qdrant向量库
    """
    # 连接Doris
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

    # 连接Qdrant
    # client = QdrantClient(
    #     host=qdrant_config.get('host', 'localhost'),
    #     port=qdrant_config.get('port', 6333),
    #     api_key=qdrant_config.get('api_key', None)
    # )

    offset = 0
    while True:
        cursor.execute(
            f"SELECT uuid, alias_name, standard_name FROM {table_name} LIMIT %s OFFSET %s",
            (batch_size, offset)
        )
        rows = cursor.fetchall()
        if not rows:
            break

        points = []
        for row in rows:
            text_to_embed = normalize_text(row['alias_name'])
            vector = await get_text_embedding(text_to_embed)
            points.append(
                PointStruct(
                    id=row['uuid'],
                    vector=vector,
                    payload={
                        "aliases_name": row['alias_name'],
                        "standard_name": row['standard_name'],
                        "is_standard": 1
                    }
                )
            )
            print(points)
            exit(0)

        if points:
            # client.upsert(collection_name=vector_collection, points=points)
            print(points)
        offset += batch_size

    cursor.close()
    conn.close()
    print("插入完成！")

# 示例调用
if __name__ == "__main__":
    doris_config = {
        "host": "192.168.67.140",
        "port": 9030,
        "user": "data_product",
        "password": "data_product@create",
        "database": "mf_data_product_test"
    }
    qdrant_config = {
        "host": "http://192.168.67.131",
        "port": 6333
    }

    asyncio.run(insert_vectors_from_doris(
        doris_config,
        table_name="geo_brand_aliases_test",
        vector_collection="my_collection",
        qdrant_config=qdrant_config
    ))