from cgi import print_environ
import asyncio
import re
from contextlib import nullcontext
from utils.get_vector import get_text_embedding

import httpx
import json

url = "http://10.0.32.225:10010/standardize"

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


async def name_standard_local(brand, production):
    brand = normalize_text(brand)
    production = normalize_text(production)
    brand_embed = get_text_embedding(brand)
    final_brand = 123
    production_embed = get_text_embedding(production)


    return brand, production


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
    print(asyncio.run(name_standard_local("抖音 asdD", "植发 ABC")))