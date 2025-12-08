import asyncio
import json
from datetime import datetime
from pathlib import Path

import aiofiles
import httpx

from utils.get_vector import get_text_embedding, compute_similarity_from_qdrant
from utils.normalize_all import normalize_text
from utils.logger import AppLogger
from tools.qdrant_service import AsyncDailyVectorStore
from config.config import QDRANT_CONFIG

# 初始化品牌向量储存
store_brand_vector = AsyncDailyVectorStore(
    host= QDRANT_CONFIG['host'],
    port= QDRANT_CONFIG['port'],
    collection_name="geo_brand_vectors",
    vector_size=768,
)


url = "http://10.0.32.225:10010/standardize"

BASE_DIR = Path(__file__).resolve().parent.parent  # main.py 的上一级作为根目录
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)  # 没有就创建

BRAND_LOG_FILE = LOG_DIR / "failed_brand_records.log"
PRODUCT_LOG_FILE = LOG_DIR / "failed_product_records.log"
logger_brand = AppLogger("failed_brand_record")
logger_production = AppLogger("failed_product_records")

async def name_standard_from_ol(brand, production):
    headers = {"Content-Type": "application/json"}
    payload = {
        "brand": brand,
        "product": production
    }
    async with httpx.AsyncClient(timeout=20) as client:
        try:
            response = await client.post(url, headers=headers, json=payload)
            data = response.json()
            result = {
                "final_brand": data["final_brand"],
                "final_product": data["final_product"],
                "is_standard_brand": "1" if data["confidence_brand"] > 0
                                            and data["final_brand"] != brand else "0",
                "is_standard_product": "1" if data["confidence_product"] > 0
                                              and data["confidence_product"] != production else "0",
                "confidence_brand": data["confidence_brand"],
                "confidence_product": data["confidence_product"]
            }
            return result
        except (httpx.HTTPError, json.JSONDecodeError):
            result = {
                "final_brand": brand,
                "final_product": production,
                "is_standard_brand": "0",
                "is_standard_product": "0"
            }
            return result


async def log_failed_record(file, record: dict):
    """异步记录失败样本到文件，带上时间"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    record_with_time = {"time": timestamp, **record}
    async with aiofiles.open(file, "a", encoding="utf-8") as f:
        await f.write(json.dumps(record_with_time, ensure_ascii=False) + "\n")


async def name_standard_local(brand: str, production: str = "", brand_threshold: float = 0.9,
                              production_threshold: float = 0.87, log_failed: bool = True, if_store: bool = False,
                              limit: int = 3, brand_code: int = 0, ):
    # 初始化
    final_brand = brand or ""
    final_production = production or ""
    standard_brand_id = ""
    # standard_product_id = ""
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
            # "standard_brand_id": "",
            # "standard_product_id": "",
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
        threshold=0.7,
        brand_code=brand_code)

    if not brand_top_res:
        if log_failed:
            logger_brand.info({"type": "brand", "input_brand": brand, "top_results": []})
            # await log_failed_record(BRAND_LOG_FILE, {"type": "brand", "input_brand": brand, "top_results": []})
        return {
            "final_brand": brand,
            "final_product": production,
            "brand_top_results": [],
            "product_top_results": [],
            "is_standard_brand": 0,
            "is_standard_product": 0,
            # "standard_brand_id": "",
            # "standard_product_id": "",
            "alias_brand_id": alias_brand_id,
            "alias_product_id": alias_product_id,
            "confidence_brand": confidence_brand,
            "confidence_product": confidence_product
        }

    top_score = brand_top_res[0]["score"]
    brand_passed = top_score >= brand_threshold

    if brand_passed:
        confidence_brand = top_score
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
                threshold=0.7,
                brand_code=standard_brand_id
            )

            if production_top_res and production_top_res[0]["score"] >= production_threshold:
                final_production = production_top_res[0]["payload"]["standard_name"]
                alias_product_id =  production_top_res[0]["payload"]["alias_id"]
                confidence_product = production_top_res[0]["score"]
            else:
                confidence_product = 0
                if log_failed:
                    logger_production.info({"type": "product", "input_brand": final_brand, "input_product": production, "top_results": [i["payload"]["standard_name"] for i in production_top_res[:3]]})
                    await log_failed_record(PRODUCT_LOG_FILE, {
                        "type": "product",
                        "input_brand": final_brand,
                        "input_product": production,
                        "top_results": production_top_res
                    })
    else:
        confidence_brand = 0
        if log_failed:
            logger_brand.info({"type": "brand", "input_brand": brand, "top_results": [i["payload"]["standard_name"] for i in brand_top_res[:3]]})
            await log_failed_record(BRAND_LOG_FILE, {"type": "brand", "input_brand": brand, "top_results": brand_top_res})
        if if_store:
            await store_brand_vector.save_vector(brand, brand_vector)

    # ================= 返回 =================
    return {
        "final_brand": final_brand,
        "final_product": final_production,
        "brand_top_results": [i["payload"]["standard_name"] for i in brand_top_res[:3]],
        "product_top_results": [i["payload"]["standard_name"] for i in production_top_res[:3]],
        "is_standard_brand": int(confidence_brand >= brand_threshold),
        "is_standard_product": int(confidence_product >= production_threshold),
        # "standard_brand_id": standard_brand_id,
        # "standard_product_id": standard_product_id,
        "alias_brand_id": alias_brand_id,
        "alias_product_id": alias_product_id,
        "confidence_brand": confidence_brand,
        "confidence_product": confidence_product,
    }



if __name__ == "__main__":
    brand_code = 0
    result = asyncio.run(name_standard_local(
        "万益蓝益生菌测评：4款推荐，不踩雷！", "",
        brand_code=brand_code, log_failed=True, if_store=False))
    print(result)
