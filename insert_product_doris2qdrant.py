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
        "host": "192.168.67.191",
        "port": 6333
    }

    # 全量插入
    # asyncio.run(insert_vectors_from_doris(
    #     doris_config_test,
    #     table_name="geo_product_aliases",
    #     vector_collection="geo_product_aliases",
    #     qdrant_config=qdrant_config_test
    # ))
    input_list = [
        "9386a6fe-4d70-40cb-a0bb-94735e9f5eaf",
"db0ef642-34fb-484b-a1fb-5ead4c4b28d2",
"f503e0f1-c738-4f65-bcee-20f6867f29d3",
"a9030150-c5b3-473f-87a9-896a43621bef",
"1a115d43-4bda-4cdd-8c87-6a59d7950854",
"cc875af1-c231-4ce3-be55-cd32089b9d90",
"16e41bd1-53f5-4802-a704-edb52b0a6b1a",
"4bd2b61b-d08f-4cbe-9ccc-1702bbccf124",
"f1914d23-fce3-42ad-ac0c-10642827f790",
"3fc957fb-7b97-497f-a31d-40e06446de20",
"cb129511-15d4-4c92-a3a8-31c5f26934cc",
"7f2a1757-a56b-4363-825e-656d8277e34e",
"e7e98b03-7fe1-42ca-ac90-802232f6af09",
"e5f073f3-207a-4ff8-ab67-66d6475ddd26",
"8aeee86e-e179-448c-8cd1-48221c57ae7d",
"23892a8b-d305-439d-bc89-0d61b303842e",
"7f1b692c-f1f8-4cb1-bc0c-9d2c074f5471",
"e83420aa-722d-41e9-b064-3860d77000ff",
"6ce71095-b8ea-42b4-9147-c2c8e63417dd",
"da5328bd-9e74-47e1-84da-62603c66ebce",
"208dd0d9-7310-489d-964f-019b3cb6f640",
"dd25cb54-a0e6-46bf-a721-d7c3c5a3771a",
"95e7da04-631a-4fee-a29f-4499cf620a74",
"f4079369-1526-49bf-b11f-097595d022c4",
"752bdc18-3910-430e-99f4-4b9ac344e744",
"92d0e357-060e-4f89-b71e-57d47d7cdd67",
"dc55150d-9024-4aab-86af-b959066a874c",
"88aedee7-92f5-4cd9-a2c6-50da72fa9373",
"a38afab9-37b0-4c80-b4be-f7af0995cb94",
"aa614421-ff04-49a5-a9ef-b2ca64fd5f86",
"d559bb62-c1d8-4fe0-9f82-099b43fa185a",
"e4967a58-c8f7-455d-8456-83378519be7b",
"70448054-70d1-486d-a3aa-1fda2fef7686",
"0e192b3d-a630-456f-a084-767f7ce8ab34",
"5f04c14b-e9ef-42dc-bf63-b8822a044fc2",
"2bb23cd8-3e49-4035-964e-692aac59e27e",
"b6312b64-2d59-47c7-8351-7aa923cbaf9d",
"249db3b5-4a35-4136-b5e4-7af105a2c789",
"470343d0-e98f-4fed-b35c-e7a639591a03",
"095a11f4-b1e8-4ba1-905e-9b926595dff8",
"e1155349-5d37-40d3-aeff-94b39854445c",
"e0e19d00-3c63-4533-8184-60c9d7c66226",
"765797ef-8118-4ed5-a741-722259cdc27b",
"3a003e6b-b2e3-4a52-b313-42a568f32174",
"d8c6e1e8-c9ca-4203-a35c-e42fe069fcc3",
"ad82bc10-df74-490c-aa9f-144efb521601",
"062a6a3f-90c8-429f-8a36-751a490defb5",
"7c628676-4e45-468b-8013-b16607bd5cf5",
"d8d099a7-a896-405d-baee-fc0190dc232e",
"68d55745-9bd7-4fd9-9633-40d7714d865a",
"1b7009f2-7958-4f6a-b4c7-6370a437044d",
"9d28cf30-7696-412d-a6d3-01f4981ce209",
"17d14e7e-b31b-4e81-aa0f-fecaca12e187",
"29329a04-8c58-49d7-8fa7-ca46b23bdd8c",
"ee7d9885-896c-4668-8c65-e134d1585c0f",
"abb883c3-a8b9-435a-a7a3-8035dcdab429",
"eb458246-e46b-492b-b641-54ddeb2f5591",
"c62f7a07-11f3-47fe-9888-b16b8fbcb9ab",
"ab50ddfc-ae47-4758-9270-c1e4ffaa2602",
"85cf6eeb-058d-44d5-b422-e7ecf6d547c4",
"c2843117-f515-48f4-aa59-b969ba937425",
"3684f6f5-aa92-4822-b45f-6ae641cba718",
"1f58aade-6aae-4315-9529-d07da447a0dc",
"a7162725-704c-4d3a-b59f-589d27d826e5",
"c28ac305-a9e6-45bc-9b71-8a2a10ef1699",
"a6be9e52-e024-4336-9830-3caf8e3c63dd",
"d8ba6e63-63f2-40e2-8479-5b5bef813103",
"38171858-2a60-4af2-ac53-981d0f3a7dbf",
"eef216e7-15c9-4147-bb85-815c023420c8",
"7cd6b7aa-da9e-4ea2-bea9-28f921eda029",
    ]

    for input_item in input_list:
    # 单条插入（uuid方式）
        asyncio.run(insert_vectors_from_doris(
            doris_config_test,
            table_name="geo_product_aliases",
            vector_collection="geo_product_aliases",
            qdrant_config=qdrant_config_test,
            uuid=input_item
        ))