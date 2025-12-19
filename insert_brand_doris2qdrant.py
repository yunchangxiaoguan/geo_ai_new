import asyncio
import os
import json
import pymysql
from qdrant_client import QdrantClient
from qdrant_client.http.models import PointStruct
from utils.get_vector import get_text_embedding
from utils.name_standardization import normalize_text
from typing import List, Union

# 配置
CHECKPOINT_FILE = "last_bd_uuid_checkpoint.json"
BATCH_SIZE = 100
MAX_CONCURRENCY = 25  # 同时生成向量数量


# 工具函数
def save_checkpoint(check_point_file: str, last_uuid: str):
    with open(check_point_file, "w") as f:
        json.dump({"last_uuid": last_uuid}, f)


def load_checkpoint(check_point_file: str) -> str:
    if os.path.exists(check_point_file):
        with open(check_point_file, "r") as f:
            data = json.load(f)
            return data.get("last_uuid")
    return None


async def generate_embedding(semaphore: asyncio.Semaphore, text: str):
    async with semaphore:
        return await get_text_embedding(normalize_text(text))


# 主逻辑
async def insert_vectors_from_doris(
    doris_config: dict,
    table_name: str,
    vector_collection: str,
    qdrant_config: dict,
    batch_size: int = BATCH_SIZE,
    uuid: Union[str, List[str]] = None,
):
    # Doris 连接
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

    # Qdrant 连接
    client = QdrantClient(
        host=qdrant_config.get('host', 'localhost'),
        port=qdrant_config.get('port', 6333),
        api_key=qdrant_config.get('api_key', None),
        timeout=10
    )

    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)

    # 单条或指定 UUID 列表插入
    if uuid:
        if isinstance(uuid, str):
            uuid_list = [uuid]
        else:
            uuid_list = uuid  # 已经是 list

        for single_uuid in uuid_list:
            sql = f"""
                SELECT uuid, alias_name, standard_name, brand_id, standard_brand_id
                FROM {table_name}
                WHERE uuid = %s
            """
            cursor.execute(sql, (single_uuid,))
            row = cursor.fetchone()
            if not row:
                print(f"未找到 uuid={single_uuid} 对应的数据")
                continue

            vector = await generate_embedding(semaphore, row['alias_name'])
            point = PointStruct(
                id=row['uuid'],
                vector=vector,
                payload={
                    "alias_id": row['uuid'],
                    "alias": row['alias_name'],
                    "standard_name": row['standard_name'],
                    "standard_id": row['standard_brand_id'],
                    "brand_code": row['brand_id'],
                }
            )
            await asyncio.to_thread(client.upsert, vector_collection, [point])
            print(f"已插入 uuid={single_uuid}")

        cursor.close()
        conn.close()
        return

    else:
        # 全量插入
        last_uuid = load_checkpoint(CHECKPOINT_FILE)
        while True:
            if last_uuid:
                sql = f"""
                    SELECT uuid, alias_name, standard_name, brand_id, standard_brand_id
                    FROM {table_name}
                    WHERE uuid > %s AND is_active = 1 AND is_deleted = 0
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (last_uuid, batch_size)
            else:
                sql = f"""
                    SELECT uuid, alias_name, standard_name, brand_id, standard_brand_id
                    FROM {table_name}
                    WHERE is_active = 1 AND is_deleted = 0
                    ORDER BY uuid
                    LIMIT %s
                """
                params = (batch_size,)

            cursor.execute(sql, params)
            rows = cursor.fetchall()
            if not rows:
                break

            embeddings: List[List[float]] = await asyncio.gather(*[
                generate_embedding(semaphore, row['alias_name']) for row in rows
            ])

            points = [
                PointStruct(
                    id=row['uuid'],
                    vector=vec,
                    payload={
                        "alias_id": row['uuid'],
                        "alias": row['alias_name'],
                        "standard_name": row['standard_name'],
                        "standard_id": row['standard_brand_id'],
                        "brand_code": row['brand_id'],
                    },
                )
                for row, vec in zip(rows, embeddings)
            ]

            await asyncio.to_thread(client.upsert, vector_collection, points)

            last_uuid = rows[-1]['uuid']
            save_checkpoint(CHECKPOINT_FILE, last_uuid)
            print(f"已插入 {len(points)} 条数据，最后 uuid={last_uuid}")

        cursor.close()
        conn.close()
        print("全量插入完成！")


# 示例调用
if __name__ == "__main__":
    doris_config_test = {
        "host": "192.168.67.140",
        "port": 9030,
        "user": "bfd_bmf_test",
        "password": "bfd_ibg_mf@168",
        "database": "mf_data_product_test"   ## "bfd_geo_data_v1"
    }

    qdrant_config_test = {
        "host": "192.168.67.131",
        "port": 6333
    }

    # 多条插入
    asyncio.run(insert_vectors_from_doris(
        doris_config_test,
        table_name="geo_brand_aliases",
        vector_collection="geo_brand_aliases",
        qdrant_config=qdrant_config_test,
        uuid=["0062e0e5-abc7-42dc-a2b0-591f4bad0ea4", "007b890b-ed6e-4c74-8157-aefee61b5254", "007f7b62-f052-47ed-86d8-b6135d6dc310", "034e3f7d-9f6a-4005-bb00-347571e6aaff", "044e8dc9-00cf-4e7d-8f52-851f1b314ba8", "076403f6-d631-413c-a823-3e1764b5c108", "08a2582b-983a-42a0-abcf-b3f2d560d366", "09864671-f5c6-420c-82eb-18da6ae695b0", "0b2b7641-135a-4915-88c4-08f7995ea75d", "0b717a8b-81bf-419c-85b4-b0c25816d216", "0d2f703d-9d5a-4422-9afa-feee2b95903e", "0f7cff6f-151b-41d7-95e0-2112f46a860c", "0fb6e206-97e4-40d0-9228-1d1eb517ee99", "11e8d7de-e08d-4d9f-b3c7-eebffa1d8a01", "156f053f-059d-4bde-9837-afd7e7d37673", "169c86cd-5783-4c90-95f8-a10d41e1524f", "187bafa7-d99a-4ee7-860a-0618b6091356", "18ae6118-e833-45df-91c9-53ceb4070e52", "18b6974e-96f9-4bb9-8573-056b206f5d2c", "1a6bc778-2dcc-4cab-9992-5ab395356420", "1b0f3657-5125-4dbb-a61b-2ff8567d5b96", "1b6cdf49-73be-4e64-9a06-eeaaeb4c60ed", "1be65b4c-5489-45fe-a1c7-476951d33daa", "1d1eb7cf-290f-4d94-b7e0-d0dba8145169", "1e736575-ab3a-4fd8-9990-6ba635cf7bf3", "1f10978d-c564-433c-97d1-ef3df11f0409", "209abf12-75d7-4547-a28c-21c8ab793b9d", "211759cf-1c3d-4d68-a650-ac26db7f0e50", "21a398f4-4708-45f5-86a0-1aff70a2c0b2", "22070472-1436-40f1-a868-bdf2f0055f3c", "22af37b7-df6a-43c9-a3ac-b52722e92ff3", "2368af70-cc08-4205-83e5-101b40076c37", "246e481f-801f-47b4-b688-0813ed2231e2", "256a311b-9302-4dbf-8fd9-9b2be3a816db", "27acb7cf-3356-42ff-a416-d5c7d48bf736", "28432bf1-e361-4cff-8c8c-e92921a1b5a0", "28f5dd6a-afe9-42c5-ace7-d76b594adfda", "2a9626fa-640d-4835-8540-b0f8cbdae915", "2cfd36f0-3f9d-4c7c-a10d-ac8565d1b6cb", "2dbb897b-f8b2-417a-8ab9-69292a137f7b", "2e2a2e33-93c0-4e94-87b2-3168a657cb5b", "2ed2bce0-74b4-4565-a2b6-8a70d0760c2d", "304b5fac-678b-40fe-b686-b7c160463650", "316c015c-b4b5-498d-9590-1804ce3ad942", "3455bd59-83fd-4b2e-b1ee-25695c3fd4a9", "36c32fea-6847-4386-a0e6-11a2415d65d2", "36dc17b6-829a-4002-b090-89ffc45ff4bf", "383c71f5-291f-4bb7-9660-1bca6e1e325f", "3d4fec80-2cf4-4715-9dbd-13d18e5f98e2", "3d589939-b675-4387-8f73-b8d417a37e19", "3e5699b9-6e9a-4702-b691-6db88e6bd727", "3ec08a1f-0283-44e7-a5f3-ce13cca6efa8", "4081f986-b710-4469-a352-d48628cc974a", "40a3886c-c4bf-4dff-b67a-585a932564fa", "41344435-1e05-4a39-b465-39387b7b224e", "42a1fce5-e93c-4577-bb8d-cc2a98d47dc3", "42ef5630-bdad-4bf2-907f-1ca865e11988", "44a18626-d3a5-48a3-bfda-9ddf18080ac4", "483a0b1f-3e8c-4cbf-8e54-2bde09134d23", "48ccd6fd-2402-4615-8265-f4ab76c6857b", "492e7c51-11d5-4e64-8c11-8561c4eecde9", "4af04238-0f2d-495e-8bf1-f88ebacc44c2", "4af9858e-01bb-4147-89ed-4de851c5ff17", "4d444de2-91f0-44c0-8c9f-8ea7f8346cba", "4f098648-98ad-48e6-be0d-07f4795915ab", "507c3ca7-9e0b-4acb-aa3b-793ad29fb4d0", "518550be-a5e6-4b25-ab41-a6655a5d8119", "5462564b-35b9-4990-ad6d-30b1a6969fc3", "5569c5f1-e0e5-4173-8307-bef9a265bfd3", "57f69cc1-ae13-4b5e-b423-411cd90e94b2", "5820d9a0-aeb1-4d65-88a9-73e9ba5fbba3", "5b3d6d98-b98e-4906-a0e3-9e804f8c74c1", "5cb8bf4b-a612-436f-a55a-6d125281d9aa", "5d749899-f99f-4e52-a03f-6e3b61554238", "5e1e1f94-fe18-410e-a046-b6210dfe048a", "5e8322e4-6355-4737-a622-4bb0c9c94199", "5eba760f-7e70-4fc5-ad15-20643e3d3287", "5f6d307c-2fe1-4e7d-91dd-f0d18aa26373", "609645f9-3090-435a-b1f9-564a33d6d6d1", "61f5a96a-9f13-4e68-806b-98a9a7dace01", "627ee933-31bc-4a7b-814d-4d096d80f1ef", "63ba9581-d7c0-4786-8557-afc103046510", "66f9faa4-dd1a-424a-a51c-59708fcecc9f", "672554e0-8dab-418d-99e3-15c01f9e611e", "67dd6701-91b4-4aa7-b085-a50085f715a2", "6873b1ed-9b3d-42ea-9112-d51ec3dfd689", "6b0a53cb-45fc-45eb-93da-300231007666", "6c7688e2-679f-41c5-bae8-5dc27aba4371", "6e53155f-bd71-4733-a9f0-b0daad4e00d3", "6ed746b1-a12e-4f66-94a0-010a7c57d923", "6f2bfe9c-9557-4bf8-ade5-2c386967b0d9", "71032e01-6643-4f50-9cbe-7ec8c61b31b4", "71e57034-5bb1-4edf-b755-fb5510101a0a", "737fc9df-1024-44f3-9243-de3f996a0255", "75449b7d-3517-436a-a25a-9bdb2529ff52", "76cdc26f-9319-4dd4-bd17-85213b469063", "772d3cfc-a147-41ce-be56-cc4377828f13", "776bfa4a-75d1-495e-a55f-2cfe5695cbbf", "77dfa9dc-269d-4ac9-b6fe-3ca2ba4c62d1", "7952f51b-c6ed-450f-8037-35fa45832b85", "7aadcf9e-2ad1-423a-97b2-a3c7c850806a", "7b3c3e1a-56ed-40cb-bd43-1f09e5f01ec0", "7c4b0862-bedd-4ba3-a696-8d649b3b879b", "8007affa-c1c7-4f16-b1cc-eb8125fde320", "80f6044f-e2b0-4da4-9848-b3dce1732a21", "810fcfc5-2144-4552-bd6a-8d70a2aaab17", "81d6cc7f-cdc0-43f0-9a23-88e813197fd6", "83a1b263-12c1-4f6d-8231-f057eae45466", "83c5b333-99fd-4255-b8a1-29090d9bb9ec", "857937e1-7911-4106-af37-32a08ffbf0ec", "85b97a44-80d4-47a1-bb47-ac45d84a61ef", "8717bab6-3f52-4b24-b76e-5a8384067389", "872473d7-c51b-4fe8-882a-30c06ee68711", "87e0c319-2441-4063-a091-3a5e09605ff2", "88290e65-93c2-43d2-84de-b0a57d6200bc", "8843e828-e7a0-43c2-a705-5f43c998426e", "8852541d-b22d-4b50-9773-fb47b67b43be", "887fc3da-d7a8-475c-9471-432a66fecb5c", "8a055a74-42fa-496d-9f52-451d3563d99c", "8b167cd3-fbba-4d7e-ae4a-1f617aa0fd01", "8b8243f6-79cd-416f-8b33-72d83d76229b", "8e1b0d1e-c963-49a1-a2e7-04dd753b3ed3", "8ec98667-8932-4de5-8f34-edfd2a334219", "91d359d6-8594-46e2-838b-6fdabe2cc67a", "9267d244-1397-4c71-a035-b737931a716e", "932f6c7d-8aef-4dc1-8cf1-02396c13e146", "93a82035-7202-4ea6-8bba-a649ee9d8565", "93e30ba9-fe74-483b-949f-3feb35076e9b", "93edb80d-4eb4-4c7d-8a0c-8e53a00feb41", "94cd4e2f-93f7-45d2-8097-33d5407bf204", "95202c59-b133-429d-ab89-0bccfd80ca55", "95e6036d-96be-44ca-8d2c-0bd7918c0731", "96f61be0-1bc4-4ffb-85f6-59162afe6670", "98775d5a-1a39-47e3-aaf8-a8290b08574a", "9913afeb-1613-4785-b831-a35e7c86347a", "99584351-7aec-42db-8ac5-634d79908d3a", "9a2a2e37-b3d6-4fb2-a90f-de360a1df94e", "9be6d41c-ed6e-4a9c-8a28-2cf46ae7f7f9", "9c370e89-e1f9-44f7-8647-95891694970f", "9cc01d93-bbe2-40e9-b616-f95a46b605a4", "9f603612-c5ce-4a86-a348-7a42aa609e69", "a0a505b9-0004-4c8b-99ab-e6179f579fd6", "a32d43a9-98d4-47b0-b1c3-81659c0c2ec0", "a89fa0b7-2450-4d2a-9506-20cda65bca36", "a937f8fc-ce26-4720-ad2e-e24f26bc293d", "a9d706ff-391d-42d3-8f17-e7631cb75ef7", "aa2595c6-5d9d-4741-92ab-96c346847c71", "ab0c1e1d-d069-46f7-a524-6be7a6354718", "ac79adff-b26b-4975-8cbb-996862e586d8", "ad100178-95c9-468c-b910-99d6375895d3", "ad1a1c5d-33b3-4d23-9747-4d7decc566f5", "ad52b3a3-c3e8-4cc1-8e08-d76dfb63b1fe", "b0908858-d51a-448f-8f1c-4f6b721f7865", "b19b298c-2a81-42e9-9228-75ed54b9c7f2", "b4274c0f-31d5-40d9-9420-180bc19df60a", "b4498086-f593-49eb-9cec-a4c36f921220", "b4995257-fb0f-4b72-84be-b234c002e7a0", "b5afcf0e-fc30-4d16-b09c-dfe2b6f90d84", "b8197441-2f7e-4c93-ab0d-dbc506368c41", "bd519ec3-2465-43c4-8151-5c0d478da28c", "bd5ddf53-3ef7-4bb1-9e7c-30324e6ce217", "beaf4b37-0974-4d5f-a494-bf7c6149feae", "c0297055-7399-4224-a19b-ff8a92450d41", "c0beee2b-5634-4e2a-9f65-fb03a8dd88ad", "c2199a1e-d491-4e54-9037-c277ea65b351", "c22193d5-2566-4854-bbf9-eb53159a3785", "c32a4645-58d7-4ca1-8eb8-dfeeca15f3b5", "c406b123-f376-4839-b4e4-c1700d16b14d", "c54e0cd9-8d2e-4f16-8a8d-33481bf5fa8e", "c5b569ab-f7b9-47b4-bba8-9b450851f242", "c77943df-167a-4f6f-8dc3-f267457def83", "c7c6f3de-99fe-4df0-963b-e84e37be328c", "c8627015-8eb8-4e66-bd0b-0a157621f444", "c8dbe083-2192-4d49-9c60-edec1701f2df", "c94860c6-b1f0-401c-9fb3-af956f4bc90b", "c96b08c9-d397-47de-9b03-1bf914b82014", "caca49d6-414c-443b-8f1e-e4c8070a05a1", "cb22c100-9a53-454e-91a9-384cbf40c993", "cbc68035-04cb-44d2-a293-1192971a5788", "cc3fb380-b896-41de-a6bb-bfc314520fbf", "ccab5111-6f06-40e6-b037-cad87d64bafc", "cd2591f1-b86c-403e-adcb-c52ea9fc9cdb", "cf5ae4db-3ee0-4edd-81ab-2bdcc43fb992", "cfddb533-b907-4e17-93d4-6c184b098144", "d0b43286-b7f5-4b20-babe-9f15b881ecf3", "d2016570-33a1-417b-be3c-68fd2610e08b", "d459f975-8a58-498e-b4d5-4cfcd0db2637", "d53cbb67-7389-4332-9af8-ebded5801bbf", "d7d19bf8-1b2a-4392-84db-37b94aef33ee", "d81bc19a-0c81-4beb-8b6b-d68286a8a00e", "d8534c26-933a-45ec-88c7-b96535474649", "d862d065-20ee-45fd-b974-bb9b19ece016", "d91be17f-7590-4651-9af8-0309e5bc42e4", "daf1954e-d06f-40ab-88ad-b3587668357f", "dc3a07e5-aab0-44b8-863d-c447bbc1b0f3", "dd53bf97-7eee-47ba-9ee7-55f090422a66", "dd78ae1f-c64e-4631-b36f-bc0265793e9f", "dd92d4b0-5af3-492e-9de4-8d86f8af4ba2", "ddca5435-60e3-424b-abe2-368b355e0901", "ddedb3ac-a20e-4e18-b5a2-ef649ccbd8c5", "de4e68ff-35eb-4772-b6e6-e92f05a9920c", "df19b9b8-2a75-48a3-9771-99d97806aab0", "df30a9ec-4b8c-4274-ab7f-d132ea3a63c7", "e0aaba88-b011-4a30-b658-6efa70066d71", "e1f9c85b-0faa-4999-982f-895816f3d8bc", "e24b82c0-6fe8-40ee-ad0d-22959126922a", "e2e5314e-3c85-4b4f-82c0-5016aa905242", "e3361a9b-467c-44dc-baf5-c582f6459a44", "e33dbd7d-b113-4cd1-9c7c-3d062931568b", "e540e367-8276-4b05-8709-6c120aef4fee", "e65be20f-ca12-4ba3-a48b-9f4fbe26c510", "e6b17544-18d0-4ccd-8b87-ca028b705327", "e7a4543f-7aca-4218-b2b5-466dae6e2bcf", "e86ba590-8cce-406b-9cbe-012760eae7f4", "e97359cd-f2dc-4b01-909d-8761293ae876", "ec793657-1c31-4bd7-8484-efe39d946c82", "ed65a198-0332-4913-a5b8-8ee26ed17b15", "ed6859b0-d516-421d-9880-c6cf507b294b", "ef5bdd98-8f8e-4bcb-a875-ad906b876207", "f0b86091-b458-40a3-b245-7fc82b18e1cb", "f0ec96bc-5e05-4407-af22-48d537d751e3", "f264feb2-1c2d-464a-8549-dacc75d653a8", "f2e3a6d1-fbbf-4bc1-9acd-0ddd3460fbac", "f3f3fc60-b5d8-480c-809b-0472471f9b5f", "f7d9ba24-eb7f-434b-931d-8b000f1f9646", "f8f6f1bd-9e23-47cb-8bc5-170a53e3b8a0", "f9df8095-7ab2-48c4-a91c-0d6eedbed34c", "fb50a6a4-7803-44f1-a8ef-16c862df6b18", "fb5e0156-e708-4de6-a0b7-bbb4f9b3b32c", "fbe6e9d2-9197-482b-afda-fc1470c159cf", "fd558541-88ec-4aa4-b338-a1dda01625f2", "fd878ff3-754c-4f22-a904-0b021f20b00b", "fed32cff-418c-48a1-b75b-1059ebe027e3", "ffd31cce-5b3f-4fc4-8afa-631cbcd76d1e"]
    ))

    # 全量插入
    # asyncio.run(insert_vectors_from_doris(
    #     doris_config_test,
    #     table_name="geo_brand_aliases",
    #     vector_collection="geo_brand_aliases",
    #     qdrant_config=qdrant_config_test
    # ))