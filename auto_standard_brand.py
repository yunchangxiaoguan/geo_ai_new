import asyncio
import uuid
import pymysql
from datetime import datetime, timedelta
from function.auto_standard import auto_standard_dify
from qdrant_client import AsyncQdrantClient, models
from insert_brand_doris2qdrant import insert_vectors_from_doris
from utils.logger import AppLogger
from utils.name_standardization import name_standard_local
from config.config import DORIS_CONFIG, QDRANT_CONFIG

BRAND_ALIASES_TABLE = "geo_brand_aliases"
BRAND_STANDARD_TABLE = "geo_standard_brand"
FAILED_DATA_VECTORS_COLLECTION = "geo_vectors_cache"
BRAND_COLLECTION = QDRANT_CONFIG["brand_collection"]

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


# tools
def _brand_alias_exists(input_brand: str) -> bool:
    conn = pymysql.connect(**doris_config)
    try:
        with conn.cursor() as cursor:
            sql = f"""
                SELECT 1
                FROM {BRAND_ALIASES_TABLE}
                WHERE alias_name = %s AND brand_id = %s AND is_deleted = 0 AND is_active = 1
                LIMIT 1
            """
            cursor.execute(sql, (input_brand, 0))
            return cursor.fetchone() is not None
    finally:
        conn.close()


async def auto_insert_failed_brands():
    """
    自动读取前一天的失败品牌日志，归一后入库到 Doris
    """
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

    client = AsyncQdrantClient(
        url=QDRANT_CONFIG["host"],
        port=QDRANT_CONFIG["port"]
    )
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
            records.append({
                "type": "brand",
                "input_brand": brand,
                "point_id": point.id
            })

    print(f"找到 {len(records)} 条失败品牌记录")

    # 去重
    unique_records = {}
    for r in records:
        if r["input_brand"] not in unique_records:
            unique_records[r["input_brand"]] = r

    print(f"准备处理 {len(unique_records)} 条归一失败的品牌记录")

    for input_brand, record in unique_records.items():
        # ---------- 1. 检查 alias 是否已存在 ----------
        if _brand_alias_exists(input_brand):
            print(f"[跳过] {input_brand} 已存在")
            continue

        # ---------- 2. 品牌归一 ----------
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
            print(f"[跳过] {input_brand} 自动归一失败，输入非品牌")
            continue
        if '\n' in final_brand or '、' in final_brand:
            print(f"[跳过] {input_brand} 自动归一失败，含有顿号换行，疑似输出多个品牌")
            continue

        # ---------- 3. 查 standard_brand ----------
        conn = pymysql.connect(**doris_config)
        try:
            with conn.cursor() as cursor:
                print("1.搜索存在")
                search_sql = f"""
                    SELECT uuid 
                    FROM {BRAND_STANDARD_TABLE}
                    WHERE standard_name = %s AND brand_id = %s
                    LIMIT 1
                """
                cursor.execute(search_sql, (final_brand, 0))
                row = cursor.fetchone()

                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                alias_uuid = str(uuid.uuid4())

                # ---------- 4. 写 Doris（一个事务） ----------
                if row:
                    print("2.存在")
                    standard_brand_id = row[0]
                    update_sql = f"""
                        UPDATE {BRAND_STANDARD_TABLE}
                        SET
                            is_new = 1,
                            update_time = %s
                        WHERE uuid = %s
                    """
                    cursor.execute(update_sql, (now, standard_brand_id,))
                else:
                    print("2.不存在")
                    standard_brand_id = str(uuid.uuid4())
                    insert_standard_sql = f"""
                        INSERT INTO {BRAND_STANDARD_TABLE}
                        (uuid, standard_name, source, creator, create_time, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """
                    cursor.execute(insert_standard_sql, (
                        standard_brand_id,
                        final_brand,
                        "自动",
                        "自动",
                        now,
                        now
                    ))

                insert_alias_sql = f"""
                    INSERT INTO {BRAND_ALIASES_TABLE}
                    (uuid, alias_name, standard_name, keep_region, source, is_active,
                     brand_id, standard_brand_id, create_time, update_time)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
                print("3.插入")
                cursor.execute(insert_alias_sql, (
                    alias_uuid,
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

        except Exception as e:
            conn.rollback()
            print(f"[失败] 处理 {input_brand} 出错: {e}")
            continue

        finally:
            conn.close()

        # 插入向量库（单条）
        try:
            await insert_vectors_from_doris(
                doris_config=doris_config,
                table_name=BRAND_ALIASES_TABLE,
                vector_collection=BRAND_COLLECTION,
                qdrant_config=qdrant_config,
                uuid=alias_uuid
            )
            print(f"[成功] {input_brand} → {final_brand}")
        except Exception as e:
            print(f"[错误] 向量写入失败 {input_brand}: {e}")


if __name__ == "__main__":
    asyncio.run(auto_insert_failed_brands())