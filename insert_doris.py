import uuid
import pymysql
from datetime import datetime, timedelta


BRAND_TABLE = "geo_brand_aliases"
PRODUCT_TABLE = "geo_product_aliases"

# Doris 连接配置
doris_config = {
    "host": "192.168.67.140",
    "port": 9030,
    "user": "bfd_bmf_test",
    "password": "bfd_ibg_mf@168",
    "database": "bfd_geo_data_v1"
}
def insert_brand(aliases, standard_name):
    conn = pymysql.connect(**doris_config, charset="utf8mb4")
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    insert_sql = f"""
    INSERT INTO {BRAND_TABLE}
    (uuid, alias_name, standard_name, keep_region, source, is_active, create_time, update_time)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""
    create_uuid = str(uuid.uuid4())
    values = (
        create_uuid,
        aliases,
        standard_name,
        0,
        "自动",
        1,
        now,
        now
    )
    cursor.execute(insert_sql, values)
    conn.commit()
    print(f"插入完成! uuid:{create_uuid}, alias_name:{aliases}, standard_name:{standard_name}")
    cursor.close()
    conn.close()

if __name__ == "__main__":
    aliases = "云顶新耀医药科技有限公司（EVEREST MEDICINES）"
    standard_name = "云顶新耀"
    insert_brand(aliases, standard_name)