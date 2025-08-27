import asyncio
import json
import os
from datetime import datetime, timedelta
from utils.get_vector import get_text_embedding
from function.auto_standard import brand_auto_standard
from utils.name_standardization import name_standard_local, normalize_text

FAILED_BRAND_LOG = "logs/failed_brand_records.log"
BRAND_COLLECTION = "brand_aliases_0827"


async def auto_insert_failed_brands():
    """
    自动读取前一天的失败品牌日志，归一后入库
    """
    # 计算前一天的日期字符串，例如 "2025-08-26"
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
                print(data)
                # 筛选前一天的记录 + type == "brand"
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

    # 逐条处理
    for input_brand, record in unique_records.items():
        speculated_brands = [res["payload"]["standard_brand"] for res in record.get("top_results", [])]

        try:
            # 调用归一接口，拿到标准品牌名
            final_brand = await brand_auto_standard(input_brand, speculated_brands)

            # 生成向量
            brand_vector = await get_text_embedding(normalize_text(f"{final_brand}"))

            # 写入向量库（input_brand 作为 alias, final_brand 作为标准名）
            payload = {
                "alias": input_brand,
                "standard_brand": final_brand,
                "is_standard": 0
            }
            # await insert_into_qdrant(
            #     collection=BRAND_COLLECTION,
            #     vector=brand_vector,
            #     payload=payload
            # )
            print(input_brand, final_brand)
            print(f"[成功] {input_brand} → {final_brand} 已入库")

        except Exception as e:
            print(f"[失败] 处理 {input_brand} 出错: {e}")


if __name__ == "__main__":
    asyncio.run(auto_insert_failed_brands())