import asyncio
import pymysql
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct
from utils.get_vector import get_text_embedding
from utils.name_standardization import normalize_text


doris_config = {
        "host": "192.168.67.140",
        "port": 9030,
        "user": "data_product",
        "password": "data_product@create",
        "database": "mf_data_product_test"
    }
qdrant_config = {
        "host": "192.168.67.131",
        "port": 6333
    }

async def insert_vectors_from_doris(
    doris_config: dict,
    table_name: str,
    vector_collection: str,
    qdrant_config: dict,
    batch_size: int = 20,
    update_date: str = None,  # 格式 "YYYY-MM-DD"，可选
):
    """
    从Doris读取uuid, brand_name, alias_name, standard_name，生成向量并插入Qdrant向量库
    可选：根据 update_time 过滤数据（例如只处理今天的）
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

    last_uuid = None
    while True:
        if update_date:  # 有日期过滤
            if last_uuid:
                sql = f"""
                    SELECT uuid, brand_name, alias_name, standard_name
                    FROM {table_name}
                    WHERE uuid > %s AND DATE(update_time) = %s
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (last_uuid, update_date, batch_size)
            else:
                sql = f"""
                    SELECT uuid, brand_name, alias_name, standard_name
                    FROM {table_name}
                    WHERE DATE(update_time) = %s
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (update_date, batch_size)
        else:  # 全量
            if last_uuid:
                sql = f"""
                    SELECT uuid, brand_name, alias_name, standard_name
                    FROM {table_name}
                    WHERE uuid > %s
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (last_uuid, batch_size)
            else:
                sql = f"""
                    SELECT uuid, brand_name, alias_name, standard_name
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
            text_to_embed = normalize_text(row['brand_name']) + ' ' + normalize_text(row['alias_name'])
            vector = await get_text_embedding(text_to_embed)
            points.append(
                PointStruct(
                    id=row['uuid'],  # 用 uuid 作为唯一 ID
                    vector=vector,
                    payload={
                        "brand_id": row['uuid'],
                        "brand_name": row['brand_name'],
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
    print("插入完成！")


# 示例调用
if __name__ == "__main__":

    # 不加时间筛选
    asyncio.run(insert_vectors_from_doris(
        doris_config,
        table_name="geo_product_aliases_test",
        vector_collection="product_aliases_0828",
        qdrant_config=qdrant_config
    ))

    # 只插入今天 update 的数据
    # from datetime import datetime
    # today = datetime.now().strftime("%Y-%m-%d")
    # asyncio.run(insert_vectors_from_doris(
    #     doris_config,
    #     table_name="geo_product_aliases_test",
    #     vector_collection="product_aliases_0828",
    #     qdrant_config=qdrant_config,
    #     update_date=today
    # ))