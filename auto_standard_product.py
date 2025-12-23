import asyncio
import uuid
import pymysql
from datetime import datetime, timedelta
from function.auto_standard import production_auto_standard
from qdrant_client import AsyncQdrantClient, models
from utils.name_standardization import name_standard_local
from insert_product_doris2qdrant import insert_vectors_from_doris
from config.config import DORIS_CONFIG, QDRANT_CONFIG

PRODUCT_ALIASES_TABLE = "geo_product_aliases"
PRODUCT_STANDARD_TABLE = "geo_standard_product"
FAILED_DATA_VECTORS_COLLECTION = "geo_vectors_cache"
PRODUCT_COLLECTION = QDRANT_CONFIG["product_collection"]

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


def _product_alias_exists(input_product: str) -> bool:
    conn = pymysql.connect(**doris_config)
    try:
        with conn.cursor() as cursor:
            sql = f"""
                SELECT 1
                FROM {PRODUCT_ALIASES_TABLE}
                WHERE alias_name = %s AND brand_id = %s AND is_deleted = 0 AND is_active = 1
                LIMIT 1
            """
            cursor.execute(sql, (input_product, 0))
            return cursor.fetchone() is not None
    finally:
        conn.close()


async def auto_insert_failed_products():
    """
    自动读取前一天的失败产品，归一后入库
    """
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

    client = AsyncQdrantClient(
        url=QDRANT_CONFIG["host"],
        port=QDRANT_CONFIG["port"]
    )
    points, _ = await client.scroll(
        collection_name=FAILED_DATA_VECTORS_COLLECTION,
        with_payload=["brand", "product"],
        limit=10000,
        scroll_filter=models.Filter(
            must=[
                models.FieldCondition(
                    key="date",
                    match=models.MatchValue(value=yesterday)
                ),
                models.FieldCondition(
                    key="type",
                    match=models.MatchValue(value="product")
                )
            ]
        )
    )

    if not points:
        print(f"{yesterday} 无失败产品记录")
        return

    records = []
    for point in points:
        payload = point.payload or {}
        brand = payload.get("brand")
        product = payload.get("product")
        if brand:
            # 构造你原来 records 里需要的结构
            records.append({
                "type": "product",
                "input_brand": brand,
                "input_product": product,
                "point_id": point.id
            })

    # 输出查看
    print(f"找到 {len(records)} 条失败产品记录")

    unique_records = {}
    for r in records:
        key = (r["input_brand"], r["input_product"])
        if key not in unique_records:
            unique_records[key] = r

    print(f"准备处理 {len(unique_records)} 条归一失败的产品记录")

    for (input_brand, input_product), record in unique_records.items():
        # 跳过空品牌或空产品
        if not input_brand or not input_product:
            print(f"[跳过] 品牌或产品字段为空: brand='{input_brand}', product='{input_product}'")
            continue

        # 先检查 alias_name 是否已存在
        if _product_alias_exists(input_product):
            print(f"[跳过] {input_product} 已存在于 Doris，跳过归一和插入")
            continue

        # 1. 调用归一接口获取标准品牌和产品
        product_top_res = await name_standard_local(
            brand=input_brand,
            production=input_product,
            production_threshold=0.7,
            log_failed=False,
            if_store=False,
            brand_code=0
        )
        if product_top_res.get("is_standard_brand", "") == 1:
            speculated_products = product_top_res.get("product_top_results", [])
            final_brand = product_top_res.get("final_brand", "")
            standard_brand_id = product_top_res.get("standard_brand_id")
        else:
            print(f"[跳过] 第一步品牌归一失败: 原品牌='{input_brand}', 原产品='{input_product}'，结束本条产品归一。")
            continue

        if not final_brand:
            print(f"[跳过] 归一后品牌为空: 原品牌='{input_brand}'，原产品='{input_product}'，结束本条产品归一。")
            continue
        try:
            final_product = await production_auto_standard(final_brand, input_product, speculated_products)
            if final_product == "null":
                print(f"[跳过] {input_product} 自动归一失败，输入非品牌")
                continue
            if '\n' in final_product or '、' in final_brand:
                print(f"[跳过] {input_product} 自动归一失败，含有顿号换行，疑似输出多个品牌")
                continue
        except Exception as e:
            print(f"[错误] 产品归一失败，原因{e}")
            continue
        if final_product == "null":
            print(f"[跳过] 原品牌='{input_brand}'，原产品='{input_product}' 自动生成标准产品名失败。")
            continue

        # 2. 查询 Doris，是否已存在相同的 standard_name
        conn = pymysql.connect(**doris_config)
        try:
            with conn.cursor() as cursor:
                print("1.搜索存在")
                search_sql = f"""
                    SELECT uuid 
                    FROM {PRODUCT_STANDARD_TABLE}
                    WHERE standard_name = %s AND standard_brand_id = %s
                    LIMIT 1
                """
                cursor.execute(search_sql, (final_product, standard_brand_id))
                row = cursor.fetchone()

                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                alias_product_id = str(uuid.uuid4())

                # 3. 插入新数据、更新旧字段
                conn.begin()

                if row:
                    print("2.存在")
                    standard_product_id = row[0]
                    update_sql = f"""
                        UPDATE {PRODUCT_STANDARD_TABLE}
                        SET 
                            is_new = 1,
                            update_time = %s
                        WHERE uuid = %s
                    """
                    cursor.execute(update_sql, (now, standard_product_id))

                else:
                    print("2.不存在")
                    standard_product_id = str(uuid.uuid4())
                    insert_standard_sql = f"""
                        INSERT INTO {PRODUCT_STANDARD_TABLE}
                        (uuid, standard_brand_id, standard_name, source, creator, create_time, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """
                    cursor.execute(insert_standard_sql, (
                        standard_product_id,
                        standard_brand_id,
                        final_product,
                        "自动",
                        "自动",
                        now,
                        now
                    ))
                print("3.插入")
                insert_alias_sql = f"""
                        INSERT INTO {PRODUCT_ALIASES_TABLE}
                        (uuid, brand_name, alias_name, standard_name, source, is_active, brand_id,
                        standard_brand_id, standard_product_id, create_time, update_time)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                cursor.execute(insert_alias_sql, (
                    alias_product_id,  # aliases的uuid
                    final_brand,
                    input_product,
                    final_product,
                    "自动",
                    1,
                    0,
                    standard_brand_id,
                    standard_product_id,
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
                table_name=PRODUCT_ALIASES_TABLE,
                vector_collection=PRODUCT_COLLECTION,
                qdrant_config=qdrant_config,
                uuid=alias_product_id
            )

            print(f"[成功] {input_product} → {final_product}")
        except Exception as e:
            print(f"[错误] 向量写入失败 {input_brand}: {e}")


if __name__ == "__main__":
    asyncio.run(auto_insert_failed_products())