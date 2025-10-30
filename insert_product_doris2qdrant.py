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
    从Doris读取 uuid, brand_name, alias_name, standard_name，生成向量并插入Qdrant
    - 如果传入 uuid，则只插入该条数据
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
            SELECT uuid, brand_name, alias_name, standard_name, brand_id
            FROM {table_name}
            WHERE uuid = %s
        """
        cursor.execute(sql, (uuid,))
        row = cursor.fetchone()

        if row:
            text_to_embed = normalize_text(row['brand_name']) + " " + normalize_text(row['alias_name'])
            vector = await get_text_embedding(text_to_embed)
            point = PointStruct(
                id=row['uuid'],
                vector=vector,
                payload={
                    "product_id": row['uuid'],
                    "brand_name": row['brand_name'],
                    "aliases": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "is_activate": 1,
                    "brand_code": row['brand_id'],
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

            points = []
            for row in rows:
                text_to_embed = normalize_text(row['brand_name']) + " " + normalize_text(row['alias_name'])
                vector = await get_text_embedding(text_to_embed)
                points.append(
                    PointStruct(
                        id=row['uuid'],
                        vector=vector,
                        payload={
                            "product_id": row['uuid'],
                            "brand_name": row['brand_name'],
                            "aliases": row['alias_name'],
                            "standard_name": row['standard_name'],
                            "is_activate": 1,
                            "brand_code": row['brand_id'],
                        }
                    )
                )

            if points:
                client.upsert(collection_name=vector_collection, points=points)
                print(f"已插入 {len(points)} 条数据，最后uuid={rows[-1]['uuid']}")

            last_uuid = rows[-1]['uuid']

    cursor.close()
    conn.close()
    print("插入完成！")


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
        "host": "192.168.67.132",
        "port": 6333
    }

    # 全量插入
    asyncio.run(insert_vectors_from_doris(
        doris_config_test,
        table_name="geo_product_aliases",
        vector_collection="geo_product_aliases_test",
        qdrant_config=qdrant_config_test
    ))
    # input_list = [
    #     "499e9f01-fef1-4b73-990f-8115ba06afc2",
    # ]
    #
    # for input_item in input_list:
    # # 单条插入（uuid方式）
    #     asyncio.run(insert_vectors_from_doris(
    #         doris_config_test,
    #         table_name="geo_product_aliases",
    #         vector_collection="geo_product_aliases",
    #         qdrant_config=qdrant_config_test,
    #         uuid=input_item
    #     ))