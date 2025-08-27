import asyncio
import json
import os
from datetime import datetime, timedelta
from utils.get_vector import get_text_embedding
from function.auto_standard import production_auto_standard
from utils.name_standardization import name_standard_local, normalize_text


FAILED_PRODUCT_LOG = "logs/failed_product_records.log"
PRODUCT_COLLECTION= "product_aliases_0827"


async def auto_insert_failed_products():
    """
    自动读取前一天的失败产品，归一后入库
    """
    # 计算前一天的日期字符串，例如 "2025-08-26"
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    if not os.path.exists(FAILED_PRODUCT_LOG):
        print(f"未找到日志文件 {FAILED_PRODUCT_LOG}")
        return

    # 读取日志文件
    records = []
    with open(FAILED_PRODUCT_LOG, "r", encoding="utf-8") as f:
        for line in f:
            try:
                data = json.loads(line.strip())
                if data.get("time", "").startswith(yesterday) and data.get("type") == "product":
                    records.append(data)
            except Exception as e:
                print(f"日志解析错误: {line}, {e}")

    if not records:
        print(f"{yesterday} 无归一失败产品记录")
        return

    unique_records = {}
    for r in records:
        key = (r["input_brand"], r["input_product"])
        if key not in unique_records:
            unique_records[key] = r

    print(f"准备处理 {len(unique_records)} 条归一失败的产品记录")
    for (input_brand, input_product), record in unique_records.items():
        speculated_products = [res["payload"]["standard_product"] for res in record.get("top_results", [])]
        try:
            # 调用归一接口，拿到标准品牌名
            if input_brand:
                temp = await name_standard_local(input_brand, production="")
                final_brand = temp["final_brand"]
                final_product = await production_auto_standard(final_brand, input_product, speculated_products)
                # 生成向量
                product_vector = await get_text_embedding(normalize_text(f"{final_brand} {final_product}"))
                # 写入向量库（input_brand 作为 alias, final_brand 作为标准名）
                payload = {
                    "brand": final_brand,
                    "standard_product": final_product,
                    "is_standard": 0
                }
                # await insert_into_qdrant(
                #     collection=BRAND_COLLECTION,
                #     vector=product_vector,
                #     payload=payload
                # )
                print(f"[成功] {input_product} → {final_product} 已入库")
            else:
                print(f"[跳过] 品牌字段为空")

        except Exception as e:
            print(f"[失败] 处理 {input_brand} 出错: {e}")


if __name__ == "__main__":
    asyncio.run(auto_insert_failed_products())