import uuid
import pymysql
from datetime import datetime, timedelta
from qdrant_client import QdrantClient
from qdrant_client.http.models import VectorParams, Distance, PayloadSchemaType


# client = QdrantClient("192.168.67.131", port=6333)

BRAND_TABLE = "geo_brand_aliases"
PRODUCT_TABLE = "geo_product_aliases"

doris_config = {
    "host": "192.168.67.140",
    "port": 9030,
    "user": "bfd_bmf_test",
    "password": "bfd_ibg_mf@168",
    "database": "bfd_geo_data_v1"
}
def insert_brand(aliases, standard_name, brand_id: int = 0):
    conn = pymysql.connect(**doris_config, charset="utf8mb4")
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    insert_sql = f"""
    INSERT INTO {BRAND_TABLE}
    (uuid, alias_name, standard_name, keep_region, source, is_active, brand_id, create_time, update_time)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
"""
    create_uuid = str(uuid.uuid4())
    values = (
        create_uuid,
        aliases,
        standard_name,
        0,
        "手动",
        1,
        brand_id,
        now,
        now
    )
    cursor.execute(insert_sql, values)
    conn.commit()
    print(f"插入完成! uuid:{create_uuid}, alias_name:{aliases}, standard_name:{standard_name}")
    cursor.close()
    conn.close()

def insert_product(brand_name, aliases, standard_name, brand_id: int = 0):
    conn = pymysql.connect(**doris_config, charset="utf8mb4")
    cursor = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    insert_sql = f"""
                    INSERT INTO {PRODUCT_TABLE}
                    (uuid, brand_name, alias_name, standard_name, source, is_active, brand_id, create_time, update_time)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """
    create_uuid = str(uuid.uuid4())
    values = (
        create_uuid,
        brand_name,
        aliases,
        standard_name,
        "手动",
        1,
        brand_id,
        now,
        now
    )
    cursor.execute(insert_sql, values)
    conn.commit()
    print(f"插入完成! uuid:{create_uuid}, alias_name:{aliases}, standard_name:{standard_name}")
    cursor.close()
    conn.close()

if __name__ == "__main__":
    input_list = [
        "中智关爱通EAP",
        "中智 (中智德慧)",
    ]
    for input_item in input_list:
        brand_id = 0
        brand_name1 = "九号公司（Ninebot）"
        aliases1 = input_item
        standard_name1 = "中智"
        # insert_product(brand_name=brand_name1, aliases=aliases1, standard_name=standard_name1, brand_id=brand_id)
        insert_brand(aliases=aliases1, standard_name=standard_name1, brand_id=brand_id)