import asyncio
import ast
import os
import uuid
import pymysql
from datetime import datetime, timedelta
from function.auto_standard import auto_standard_dify
from qdrant_client import AsyncQdrantClient, models
from insert_brand_doris2qdrant import insert_vectors_from_doris
from utils.name_standardization import name_standard_local
from config.config import DORIS_CONFIG, QDRANT_CONFIG


FAILED_BRAND_LOG = "logs/failed_brand_record.log"
FAILED_DATA_VECTORS_COLLECTION = "geo_vectors_cache"
BRAND_ALIASES_TABLE = "geo_brand_aliases"
BRAND_STANDARD_TABLE = "geo_standard_brand"
BRAND_COLLECTION = "geo_brand_aliases"

# Doris 连接配置
doris_config = {
    "host": DORIS_CONFIG["host"],
    "port": DORIS_CONFIG["port"],
    "user": DORIS_CONFIG["user"],
    "password": DORIS_CONFIG["password"],
    "database": DORIS_CONFIG["database"]
}

# Qdrant 连接配置
qdrant_config = {
        "host": QDRANT_CONFIG["host"],
        "port": QDRANT_CONFIG["port"]
    }

client = AsyncQdrantClient(
    url=QDRANT_CONFIG["host"],
    port=QDRANT_CONFIG["port"]
)


async def auto_insert_failed_brands():
    """
    自动读取前一天的失败品牌日志，归一后入库到 Doris
    """
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

    points, _ = await client.scroll(
        collection_name=FAILED_DATA_VECTORS_COLLECTION,
        with_payload=["brand"],
        limit=10000,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="date",
                    match=models.MatchValue(value=yesterday),
                ),
                models.FieldCondition(
                    key="type",
                    match=models.MatchValue(value="brand")
                )
            ]
        )
    )

    if not points:
        print(f"{yesterday} 无失败品牌记录")
        return

    records = []
    for point in points:
        payload = point.payload or {}
        brand = payload.get("brand")
        if brand:
            # 构造你原来 records 里需要的结构
            records.append({
                "type": "brand",
                "input_brand": brand,
                "point_id": point.id
            })

    # 输出查看
    print(f"找到 {len(records)} 条失败品牌记录")

    # # 读取日志文件
    # records = []
    # with open(f'{FAILED_BRAND_LOG}.{yesterday}', "r", encoding="utf-8") as f:
    #     for line in f:
    #         try:
    #             idx = line.find("{")
    #             if idx == -1:
    #                 continue
    #             json_part = line[idx:].strip()
    #             data = ast.literal_eval(json_part)
    #
    #             if data.get("type") == "brand":
    #                 records.append(data)
    #         except Exception as e:
    #             print(f"日志解析错误: {line}, {e}")
    #
    # if not records:
    #     print(f"{yesterday} 无失败品牌记录")
    #     return

    unique_records = {}
    for r in records:
        input_brand = r["input_brand"]
        if input_brand not in unique_records:
            unique_records[input_brand] = r

    print(f"准备处理 {len(unique_records)} 条归一失败的品牌记录")

    conn = pymysql.connect(**doris_config)
    cursor = conn.cursor()

    try:
        for input_brand, record in unique_records.items():
            # 先查询 alias_name 是否已存在
            check_sql = f"SELECT COUNT(*) FROM {BRAND_ALIASES_TABLE} WHERE alias_name = %s AND brand_id = %s"
            cursor.execute(check_sql, (input_brand, 0))
            exists = cursor.fetchone()[0]

            if exists > 0:
                print(f"[跳过] {input_brand} 已存在于 Doris，跳过归一和插入")
                continue

            try:
                # 1. 调用归一接口，拿到标准品牌名
                brand_top_res = await name_standard_local(
                    brand=input_brand,
                    brand_threshold=0.7,
                    production="",
                    log_failed=False,
                    if_store=False,
                    brand_code=0
                )
                speculated_brands = brand_top_res.get("brand_top_results", [])
                final_brand = await auto_standard_dify(input_brand, speculated_brands)

                if final_brand == "null":
                    print(f"[跳过] {input_brand} 自动生成标准品牌失败。")
                    continue

                # 2. 查询 Doris，是否已存在相同的 standard_name
                search_sql = f"""
                    SELECT uuid 
                    FROM {BRAND_STANDARD_TABLE}
                    WHERE standard_name = %s
                    LIMIT 1
                """
                cursor.execute(search_sql, (final_brand,))
                row = cursor.fetchone()

                # 3. 插入新数据、更新旧字段
                if row:
                    # 存在 → 复用已有的 standard_brand_id
                    standard_brand_id = row[0]
                    create_uuid = str(uuid.uuid4())
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    insert_standard_sql = f"""
                                        INSERT INTO {BRAND_ALIASES_TABLE}
                                        (uuid, alias_name, standard_name, keep_region, source, is_active, brand_id,
                                         standard_brand_id, create_time, update_time)
                                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                    """
                    cursor.execute(insert_standard_sql, (
                        create_uuid,  # aliases的uuid
                        input_brand,
                        final_brand,
                        0,
                        "自动",
                        1,
                        0,
                        standard_brand_id,
                        now,
                        now
                    ))
                    conn.commit()

                    # 更新映射表中is_new字段的内容
                    update_sql = f"""
                        UPDATE {BRAND_STANDARD_TABLE}
                        SET
                            is_new = 1,
                            update_time = NOW()
                        WHERE uuid = %s
                    """
                    cursor.execute(update_sql, (standard_brand_id,))
                    conn.commit()

                else:
                    # 不存在 → 生成新的 standard_brand_id
                    standard_brand_id = str(uuid.uuid4())
                    create_uuid = str(uuid.uuid4())
                    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    insert_standard_sql = f"""
                        INSERT INTO {BRAND_ALIASES_TABLE}
                        (uuid, alias_name, standard_name, keep_region, source, is_active, brand_id,
                         standard_brand_id, create_time, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                    cursor.execute(insert_standard_sql, (
                        create_uuid,  # aliases的uuid
                        input_brand,
                        final_brand,
                        0,
                        "自动",
                        1,
                        0,
                        standard_brand_id,
                        now,
                        now
                    ))
                    conn.commit()

                    # 插入 alias → standard 映射关系
                    insert_sql = f"""
                        INSERT INTO {BRAND_STANDARD_TABLE}
                        (uuid, standard_name, source, creator, create_time, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """
                    values = (
                        standard_brand_id,
                        final_brand,
                        "自动",
                        "自动",
                        now,
                        now
                    )
                    cursor.execute(insert_sql, values)
                    conn.commit()

                # 插入向量库（单条）
                await insert_vectors_from_doris(
                    doris_config,
                    table_name=BRAND_ALIASES_TABLE,
                    vector_collection=BRAND_COLLECTION,
                    qdrant_config=qdrant_config,
                    uuid=create_uuid
                )

                print(f"[成功] {input_brand} → {final_brand} 已写入 Doris 和 Qdrant")

            except Exception as e:
                print(f"[失败] 处理 {input_brand} 出错: {e}")

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    asyncio.run(auto_insert_failed_brands())