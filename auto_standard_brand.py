import asyncio
import json
import os
import uuid
import pymysql
from datetime import datetime, timedelta
from function.auto_standard import auto_standard_dify
from insert_brand_doris2qdrant import insert_vectors_from_doris
from utils.name_standardization import name_standard_local

FAILED_BRAND_LOG = "logs/failed_brand_records.log"

BRAND_TABLE = "geo_brand_aliases"

# Doris 连接配置
doris_config = {
    "host": "192.168.67.140",
    "port": 9030,
    "user": "bfd_bmf_test",
    "password": "bfd_ibg_mf@168",
    "database": "bfd_geo_data_v1"
}

# doris_config = {
#     "host": "192.168.67.140",
#     "port": 9030,
#     "user": "bfd_geo_normal",
#     "password": "bfd_geo@data",
#     "database": "mf_data_product_test"
# }

# Qdrant 连接配置
qdrant_config = {
        "host": "192.168.67.132",
        "port": 6333
    }


async def auto_insert_failed_brands():
    """
    自动读取前一天的失败品牌日志，归一后入库到 Doris
    """
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    if not os.path.exists(FAILED_BRAND_LOG):
        print(f"未找到日志文件 {FAILED_BRAND_LOG}")
        return

    # 读取日志文件
    records = []
    with open(FAILED_BRAND_LOG, "r", encoding="utf-8") as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                if data.get("time", "").startswith(yesterday) and data.get("type") == "brand":
                    records.append(data)
            except Exception as e:
                print(f"日志解析错误: {line}, {e}")

    if not records:
        print(f"{yesterday} 无失败品牌记录")
        return

    unique_records = {}
    for r in records:
        input_brand = r["input_brand"]
        if input_brand not in unique_records:
            unique_records[input_brand] = r

    print(f"准备处理 {len(unique_records)} 条归一失败的品牌记录")

    conn = pymysql.connect(**doris_config)
    cursor = conn.cursor()

    for input_brand, record in unique_records.items():
        # 先查询 alias_name 是否已存在
        check_sql = f"SELECT COUNT(*) FROM {BRAND_TABLE} WHERE alias_name = %s AND brand_code = %s"
        cursor.execute(check_sql, (input_brand, 0))
        exists = cursor.fetchone()[0]

        if exists > 0:
            print(f"[跳过] {input_brand} 已存在于 Doris，跳过归一和插入")
            continue  # 已存在，直接跳过

        try:
            # 调用归一接口，拿到标准品牌名
            brand_top_res = await name_standard_local(input_brand, production="", log_failed=False, if_store= False, brand_code=0)
            speculated_brands = brand_top_res.get("brand_top_results", [])
            final_brand = await auto_standard_dify(input_brand, speculated_brands)

            if final_brand == "null":
                print(f"[跳过] {input_brand} 自动生成标准品牌失败。")
                continue

            # Doris 插入数据
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            insert_sql = f"""
                INSERT INTO {BRAND_TABLE}
                (uuid, alias_name, standard_name, keep_region, source, is_active, brand_code, create_time, update_time)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            create_uuid = str(uuid.uuid4())
            values = (
                create_uuid,
                input_brand,
                final_brand,
                0,
                "自动",
                1,
                0,
                now,
                now
            )
            cursor.execute(insert_sql, values)
            conn.commit()

            # 插入向量库（单条）
            await insert_vectors_from_doris(
                doris_config,
                table_name=BRAND_TABLE,
                vector_collection="geo_brand_aliases",
                qdrant_config=qdrant_config,
                uuid=create_uuid
            )

            print(f"[成功] {input_brand} → {final_brand} 已写入 Doris 和 Qdrant")

        except Exception as e:
            print(f"[失败] 处理 {input_brand} 出错: {e}")


    cursor.close()
    conn.close()




if __name__ == "__main__":
    asyncio.run(auto_insert_failed_brands())