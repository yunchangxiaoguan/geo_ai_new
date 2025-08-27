import asyncio
import json
import re
from datetime import datetime

import aiofiles
import httpx

from utils.get_vector import get_text_embedding, compute_similarity_from_qdrant

url = "http://10.0.32.225:10010/standardize"
BRAND_LOG_FILE = "../logs/failed_brand_records.log"
PRODUCT_LOG_FILE = "../logs/failed_product_records.log"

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
    production_threshold: float = 0.85
):
    # ============== 品牌标准化 ==============
    brand = normalize_text(brand)
    brand_vector = await get_text_embedding(brand)
    brand_top_res = await compute_similarity_from_qdrant(
        brand_vector,
        "brand_aliases_0821",
        top_k=3
    )
    print(brand_top_res)

    final_brand = brand  # 默认是输入
    brand_passed = False

    if brand_top_res:
        top_score = brand_top_res[0]["score"]

        if top_score >= brand_threshold:
            final_brand = brand_top_res[0]["payload"]["standard_brand"]
            brand_passed = True

        elif top_score >= 0.85:
            candidate_brands = [res["payload"].get("standard_brand") for res in brand_top_res]
            if len(set(candidate_brands)) == 1:
                final_brand = candidate_brands[0]
                brand_passed = True

    if not brand_passed:
        await log_failed_record(BRAND_LOG_FILE, {
            "type": "brand",
            "input_brand": brand,
            "top_results": brand_top_res
        })

    # ============== 产品标准化 ==============
    final_production = production
    production = normalize_text(f"{final_brand} {production}")
    production_vector = await get_text_embedding(production)
    production_top_res = await compute_similarity_from_qdrant(
        production_vector,
        "brand_products1_0821"
    )
    print(production_top_res)

    if production_top_res and production_top_res[0]['score'] >= production_threshold:
        final_production = production_top_res[0]['payload']["standard_product"]
        product_passed = True
    else:
        product_passed = False

    if not product_passed:
        await log_failed_record(PRODUCT_LOG_FILE, {
            "type": "product",
            "input_brand": final_brand,
            "input_product": production,
            "top_results": production_top_res
        })

    return {
        "final_brand": final_brand,
        "final_product": final_production,
        "confidence_brand": brand_top_res[0]["score"] if brand_top_res else None,
        "confidence_product": production_top_res[0]["score"] if production_top_res else None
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
    print(asyncio.run(name_standard_local("西安大麦", "不剃发植发 ")))