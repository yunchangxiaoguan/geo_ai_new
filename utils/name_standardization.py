import asyncio
import hashlib
from datetime import datetime, timedelta

from utils.get_vector import get_text_embedding, compute_similarity_from_qdrant
from utils.normalize_all import normalize_text
from utils.logger import AppLogger
from config.config import QDRANT_CONFIG

from qdrant_client import AsyncQdrantClient
from qdrant_client.http.models import PointStruct


# 初始化品牌向量储存
# store_brand_vector = AsyncDailyVectorStore(
#     host= QDRANT_CONFIG['host'],
#     port= QDRANT_CONFIG['port'],
#     collection_name="geo_brand_vectors",
#     vector_size=768,
# )


url = "http://10.0.32.225:10010/standardize"

logger_brand = AppLogger("failed_brand_record")
logger_production = AppLogger("failed_product_record")


# async def log_failed_record(file, record: dict):
#     """异步记录失败样本到文件，带上时间"""
#     timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
#     record_with_time = {"time": timestamp, **record}
#     async with aiofiles.open(file, "a", encoding="utf-8") as f:
#         await f.write(json.dumps(record_with_time, ensure_ascii=False) + "\n")

client = AsyncQdrantClient(
    url=QDRANT_CONFIG["host"],
    port=QDRANT_CONFIG["port"],
)

FAILED_DATA_VECTORS_COLLECTION="geo_vectors_cache"

def brand_to_id(text: str) -> int:
    """根据 text 生成稳定唯一的 point_id"""
    h = hashlib.md5(text.encode("utf-8")).hexdigest()
    return int(h, 16) % (2 ** 63)


async def _save_vectors(vector: list, save_type: str, save_date: str, save_brand: str, save_product: str = None):
    if save_type == "brand":
        point_id = brand_to_id(save_brand)
        payload = {
            "type": save_type,
            "date": save_date,
            "brand": save_brand,
            "product": save_product
        }
    else:
        point_id = brand_to_id(f"{save_brand}  {save_product}")
        payload = {
            "type": save_type,
            "date": save_date,
            "brand": save_brand,
            "product": save_product
        }
    await client.upsert(
        collection_name=FAILED_DATA_VECTORS_COLLECTION,
        points=[PointStruct(id=point_id, vector=vector, payload=payload)]
    )

    return


async def name_standard_local(brand: str, production: str = "", brand_threshold: float = 0.9,
                              production_threshold: float = 0.87, log_failed: bool = True, if_store: bool = False,
                              limit: int = 3, brand_code: int = 0, ):
    # 初始化
    final_brand = brand or ""
    final_production = production or ""
    standard_brand_id = ""
    alias_brand_id, alias_product_id = "", ""
    confidence_brand, confidence_product = 0, 0
    brand_top_res, production_top_res = [], []

    # ================= 品牌名标准化 =================
    if not brand:
        return {
            "final_brand": "",
            "final_product": final_production,
            "brand_top_results": [],
            "product_top_results": [],
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "alias_brand_id": alias_brand_id,
            "alias_product_id": alias_product_id,
            "confidence_brand": confidence_brand,
            "confidence_product": confidence_product
        }

    brand_vector = await get_text_embedding(normalize_text(brand))
    brand_top_res = await compute_similarity_from_qdrant(
        vector=brand_vector,
        collection="geo_brand_aliases",
        top_k=limit,
        threshold=0.9,
        brand_code=brand_code)

    if not brand_top_res:
        if log_failed:
            logger_brand.info({"type": "brand", "input_brand": brand})
        if if_store:
            yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
            await _save_vectors(
                vector=brand_vector,
                save_type="brand",
                #save_date=datetime.today()-.strftime("%Y%m%d"),
                save_date=yesterday,
                save_brand=brand,
            )
        return {
            "final_brand": brand,
            "final_product": production,
            "brand_top_results": [],
            "product_top_results": [],
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "alias_brand_id": alias_brand_id,
            "alias_product_id": alias_product_id,
            "confidence_brand": confidence_brand,
            "confidence_product": confidence_product
        }

    confidence_brand = brand_top_res[0]["score"]
    final_brand = brand_top_res[0]["payload"]["standard_name"]
    standard_brand_id = brand_top_res[0]["payload"]["standard_id"]
    alias_brand_id = brand_top_res[0]["payload"]["alias_id"]

    # ================= 产品名标准化 =================
    if production:
        production_norm = f"{normalize_text(final_brand)} {normalize_text(production)}".strip()
        production_vector = await get_text_embedding(production_norm)
        production_top_res = await compute_similarity_from_qdrant(
            vector=production_vector,
            collection="geo_product_aliases",
            top_k=limit,
            threshold=0.87,
            brand_code=standard_brand_id
        )

        if production_top_res:
            final_production = production_top_res[0]["payload"]["standard_name"]
            alias_product_id =  production_top_res[0]["payload"]["alias_id"]
            confidence_product = production_top_res[0]["score"]
        else:
            confidence_product = 0
            if log_failed:
                logger_production.info({"type": "product", "input_brand": final_brand, "input_product": production})
            if if_store:
                await _save_vectors(
                    vector=production_vector,
                    save_type="product",
                    save_date=datetime.today().strftime("%Y%m%d"),
                    save_brand=brand,
                    save_product=final_production,
                )

    # ================= 返回 =================
    return {
        "final_brand": final_brand,
        "final_product": final_production,
        "brand_top_results": [i["payload"]["standard_name"] for i in brand_top_res[:3]],
        "product_top_results": [i["payload"]["standard_name"] for i in production_top_res[:3]],
        "is_standard_brand": int(confidence_brand >= brand_threshold),
        "is_standard_product": int(confidence_product >= production_threshold),
        "standard_brand_id": standard_brand_id,
        "alias_brand_id": alias_brand_id,
        "alias_product_id": alias_product_id,
        "confidence_brand": confidence_brand,
        "confidence_product": confidence_product,
    }


async def main(brand, production):
    brand_code = 0
    result = await name_standard_local(
            brand=brand, production=production,
            brand_code=brand_code,
            log_failed=False,
            if_store=True
        )

    print(result)

if __name__ == "__main__":
    brand= "传音"
    production = "Tecno Spark Slim"
    asyncio.run(main(brand, production))