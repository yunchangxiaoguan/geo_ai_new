import asyncio
import json
import re
from datetime import datetime
from pathlib import Path

import aiofiles
import httpx

from utils.get_vector import get_text_embedding, compute_similarity_from_qdrant

url = "http://10.0.32.225:10010/standardize"

BASE_DIR = Path(__file__).resolve().parent.parent  # main.py 的上一级作为根目录
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)  # 没有就创建

BRAND_LOG_FILE = LOG_DIR / "failed_brand_records.log"
PRODUCT_LOG_FILE = LOG_DIR / "failed_product_records.log"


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


async def name_standard_local(
    brand,
    production,
    brand_threshold: float = 0.9,
    production_threshold: float = 0.87,
    log_failed: bool = True  # 是否记录失败日志
):
    # ================= 品牌标准化 =================
    if brand:
        brand_norm = normalize_text(brand)
        brand_vector = await get_text_embedding(brand_norm)
        brand_top_res = await compute_similarity_from_qdrant(
            brand_vector,"geo_brand_aliases", top_k=3
        )

        final_brand = brand  # 默认是输入
        brand_passed = False

        top_score = brand_top_res[0]["score"]
        confidence_brand = top_score

        if top_score >= brand_threshold:
            final_brand = brand_top_res[0]["payload"]["standard_name"]
            brand_passed = True

        # elif top_score >= 0.85:
        #     candidate_brands = [res["payload"].get("standard_name") for res in brand_top_res]
        #     if len(set(candidate_brands)) == 1:
        #         final_brand = candidate_brands[0]
        #         brand_passed = True

        else:
            final_brand = brand
            confidence_brand = 0

        if not brand_passed and brand and log_failed:
            await log_failed_record(BRAND_LOG_FILE, {
                "type": "brand",
                "input_brand": brand,
                "top_results": brand_top_res
            })
    else:
        final_brand = ""
        brand_top_res = []
        confidence_brand = 0

    # ================= 产品标准化 =================
    final_production = production if production else ""

    if production:
        production_norm = normalize_text(final_brand) + " " + normalize_text(production)
        production_vector = await get_text_embedding(production_norm)
        production_top_res = await compute_similarity_from_qdrant(
            production_vector,
            "geo_product_aliases"
        )
        # print(production_top_res)

        if production_top_res and production_top_res[0]['score'] >= production_threshold:
            final_production = production_top_res[0]['payload']["standard_name"]
            confidence_product = production_top_res[0]['score']
            product_passed = True
        else:
            product_passed = False
            confidence_product = 0

        if not product_passed and production and log_failed:
            await log_failed_record(PRODUCT_LOG_FILE, {
                "type": "product",
                "input_brand": final_brand,
                "input_product": production,
                "top_results": production_top_res
            })
    else:
        final_production = ""
        confidence_product = 0
        production_top_res = []

    return {
        "final_brand": final_brand,
        "final_product": final_production,
        "brand_top_results": [item["payload"]["standard_name"] for item in brand_top_res[:3]],
        "product_top_results": [item["payload"]["standard_name"] for item in production_top_res[:3]],
        "is_standard_brand": 1 if (final_brand != brand or confidence_brand >= brand_threshold) else 0,
        "is_standard_product": 1 if (final_production != production or confidence_product >= production_threshold) else 0,
        "confidence_brand": confidence_brand,
        "confidence_product": confidence_product
    }


def normalize_text(text: str) -> str:
    # 数字到汉字的映射表
    num_map = {
        '0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
        '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'
    }

    # 1. 替换数字
    def replace_num(match):
        return ''.join(num_map[ch] for ch in match.group())

    text = re.sub(r'\d+', replace_num, text)

    # 2. 英文统一转小写
    text = text.lower()

    # 3. 去掉所有空格
    text = text.replace(" ", "")

    return text



if __name__ == "__main__":
    result = asyncio.run(name_standard_local("百分点", "百分点AI搜索洞察系统(Generforce)", log_failed=False))
    print(result)
    # print(asyncio.run(name_standard_from_ol("北京中德植发", "植发")))
