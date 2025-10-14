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
    batch_size: int = 20,
    uuid: str = None,   # 新增参数，支持单条插入
):
    """
    从Doris读取uuid, alias_name, standard_name，生成向量并插入Qdrant向量库
    - 如果传入 uuid，则仅插入该条数据
    - 如果 uuid 为空，则全量插入（分页）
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
    client = QdrantClient(
        host=qdrant_config.get('host', 'localhost'),
        port=qdrant_config.get('port', 6333),
        api_key=qdrant_config.get('api_key', None)
    )

    if uuid:  # 单条插入
        sql = f"""
            SELECT uuid, alias_name, standard_name
            FROM {table_name}
            WHERE uuid = %s
        """
        cursor.execute(sql, (uuid,))
        row = cursor.fetchone()

        if row:
            text_to_embed = normalize_text(row['alias_name'])
            vector = await get_text_embedding(text_to_embed)
            point = PointStruct(
                id=row['uuid'],
                vector=vector,
                payload={
                    "brand_id": row['uuid'],
                    "aliases": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "is_activate": 1
                }
            )
            client.upsert(collection_name=vector_collection, points=[point])
            print(f"已插入单条数据 uuid={row['uuid']}")
        else:
            print(f"未找到 uuid={uuid} 对应的数据")

    else:  # 全量插入
        last_uuid = None
        while True:
            if last_uuid:
                sql = f"""
                    SELECT uuid, alias_name, standard_name
                    FROM {table_name}
                    WHERE uuid > %s
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (last_uuid, batch_size)
            else:
                sql = f"""
                    SELECT uuid, alias_name, standard_name
                    FROM {table_name}
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (batch_size,)

            cursor.execute(sql, params)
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
                            "brand_id": row['uuid'],
                            "aliases": row['alias_name'],
                            "standard_name": row['standard_name'],
                            "is_activate": 1
                        }
                    )
                )

            if points:
                client.upsert(collection_name=vector_collection, points=points)
                print(f"已插入 {len(points)} 条数据，最后uuid={rows[-1]['uuid']}")

            last_uuid = rows[-1]['uuid']

    cursor.close()
    conn.close()
    print("向量库插入完成！")


# 示例调用
if __name__ == "__main__":
    doris_config_test = {
        "host": "192.168.67.140",
        "port": 9030,  # 默认 MySQL 协议端口
        "user": "bfd_bmf_test",
        "password": "bfd_ibg_mf@168",
        "database": "bfd_geo_data_v1"
    }

    qdrant_config_test = {
        "host": "192.168.67.131",
        "port": 6333
    }

    # 全量插入
    # asyncio.run(insert_vectors_from_doris(
    #     doris_config = doris_config_test,
    #     table_name="geo_brand_aliases",
    #     vector_collection="geo_brand_aliases",
    #     qdrant_config=qdrant_config_test
    # ))

    input_list = [
"aa90dd47-7181-4751-b4fe-52d341245590",
"c6c5ffec-8b76-4f3f-9784-a1402115aec2",
"a48d3433-70c6-4ea1-a388-3c957a20a476",
"f44b8375-7d8a-428f-857f-b87b2ffe7c4f",
"a446ae2b-9b2c-4ea7-9c61-c9230ffed8e9",
"e3c57c76-ed0e-47f0-9670-b8fe1cbba752",
"f1ade0c5-7ab6-4be3-b0a3-9e701d8d8431",
"9bac769d-8a78-4bab-8004-d15ac2e5043d",
    ]

    for input_item in input_list:
        # 单条插入（uuid方式）
        asyncio.run(insert_vectors_from_doris(
            doris_config_test,
            table_name="geo_brand_aliases",
            vector_collection="geo_brand_aliases",
            qdrant_config=qdrant_config_test,
            uuid=input_item
        ))