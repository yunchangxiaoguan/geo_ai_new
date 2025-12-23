import pymysql
from qdrant_client import QdrantClient

BATCH_SIZE = 1000


# Doris 连接
def get_doris_conn(doris_config):
    return pymysql.connect(
        host=doris_config["host"],
        port=doris_config["port"],
        user=doris_config["user"],
        password=doris_config["password"],
        database=doris_config["database"],
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


# Doris：按 uuid 游标读取
def fetch_doris_uuids(conn, table_name: str, last_uuid, batch_size: int):
    if last_uuid is None:
        sql = f"""
            SELECT uuid
            FROM {table_name}
            WHERE is_active = 1 AND is_deleted = 0
            ORDER BY uuid
            LIMIT %s
        """
        params = (batch_size,)
    else:
        sql = f"""
            SELECT uuid
            FROM {table_name}
            WHERE uuid > %s AND is_active = 1 AND is_deleted = 0
            ORDER BY uuid
            LIMIT %s
        """
        params = (last_uuid, batch_size)

    with conn.cursor() as cursor:
        cursor.execute(sql, params)
        rows = cursor.fetchall()

    return [str(row["uuid"]) for row in rows]


# Qdrant：过滤不存在的 uuid
def filter_not_in_qdrant(
    client: QdrantClient,
    collection_name: str,
    uuids: list[str],
):
    if not uuids:
        return []

    points = client.retrieve(
        collection_name=collection_name,
        ids=uuids,
        with_vectors=False,
        with_payload=False,
    )

    exist_ids = {str(p.id) for p in points}
    return [u for u in uuids if u not in exist_ids]


# 主逻辑
def main(doris_config, table_name: str, qdrant_config, collection_name: str):
    doris_conn = get_doris_conn(doris_config)

    qdrant_client = QdrantClient(
        host=qdrant_config["host"],
        port=qdrant_config["port"],
    )

    last_uuid = None
    missing_uuids = []
    scanned = 0

    while True:
        doris_uuids = fetch_doris_uuids(
            doris_conn,
            table_name,
            last_uuid,
            BATCH_SIZE,
        )

        if not doris_uuids:
            break

        scanned += len(doris_uuids)

        not_in_qdrant = filter_not_in_qdrant(
            qdrant_client,
            collection_name,
            doris_uuids,
        )

        if not_in_qdrant:
            missing_uuids.extend(not_in_qdrant)

        last_uuid = doris_uuids[-1]

        print(
            f"扫描 {scanned} 条，"
            f"当前批缺失 {len(not_in_qdrant)} 条，"
            f"累计缺失 {len(missing_uuids)} 条"
        )

    doris_conn.close()

    print("\n====== 最终结果 ======")
    print(f"Doris 存在但 Qdrant 不存在的 uuid 数量: {len(missing_uuids)}")
    print(missing_uuids)


if __name__ == "__main__":
    doris_config_test = {
        "host": "192.168.67.140",
        "port": 9030,
        "user": "bfd_bmf_test",
        "password": "bfd_ibg_mf@168",
        "database": "mf_data_product_test",
    }

    qdrant_config_test = {
        "host": "192.168.67.131",
        "port": 6333,
    }

    table_name = "geo_brand_aliases"
    collection_name = "geo_brand_aliases_master"

    main(doris_config_test, table_name, qdrant_config_test, collection_name)