# geo项目，品牌和产品的自动归一入库中的大模型接口
import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def brand_auto_standard(original_brand, speculated_brands):

    prompt = (f"""你是一位对各行各业品牌知识都非常了解的人，现在给你一个原始的品牌名和推测的top3标准品牌名。
任务：
- 先判断推测的三个标准品牌名中是否有适合的标准品牌名，如果有，则输出你认为合适的标准品牌名，如果不合适，则联网搜索并给出你认为合适的标准品牌名；
- 原始品牌名也可以作为标准品牌名输出；
- 如果输入的不是一个品牌名，则必须输出为`null`。

输出：
只能输出一个标准品牌名，禁止输出其他多余内容或者原因。

原始品牌名：{original_brand}, 推测的标准品牌名：{speculated_brands}
""")

    messages = [
        {"role": "system", "content": prompt},
        # {"role": "user", "content": f"原始品牌名：{original_brand}, 推测的标准品牌名：{speculated_brand}"}
    ]

    try:
        response = await client.call_model("doubao-online", messages, temperature=0.7, max_tokens=100)
        # if "choices" in response and response["choices"]:
        #     record_tokens(
        #         task_type=41, task_id=response["id"],
        #         created=response["created"], model=response["model"], usage=response["usage"],
        #         company_id=company_id, token=token
        #     )
        #     result = response["choices"][0]["message"]["content"]
        #     if result not in ["体验分享", "测评比较", "产品推荐", "排行榜", "攻略指南", "产品详解", "产品白皮书",
        #                   "商业分析", "消费投诉"]:
        #         result = ""
        #     return result
        if response["choices"][0]["message"]["content"] == "null":
            logger.warning(f"品牌：`{original_brand}` 自动归一失败，")
            return None
        result = response["choices"][0]["message"]["content"]
        return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        return f"自动归一失败, 失败原因：调用模型失败: {e}"


async def production_auto_standard(original_brand,original_production, speculated_brand):

    prompt = (f"""你是一位对各行各业品牌知识都非常了解的人，现在给你一个原始的品牌名、原始产品名和推测的top3标准产品名。
任务：
- 先判断推测的三个标准产品名中是否有适合作为原始产品的标准产品名，如果合适，则输出其中你认为合适的标准产品名，如果不合适，则联网搜索并给出你认为合适的标准产品名；
- 原始产品名也可以作为标准产品名输出；
- 如果输入的不是一个产品名，则必须输出为`null`。

输出：
只能输出一个标准产品名，禁止输出其他多余内容或者原因。

品牌名：{original_brand}, 原始产品名：{original_production}，推测的标准品牌名：{speculated_brand}""")

    messages = [
        {"role": "system", "content": prompt},
        # {"role": "user", "content": f"原始品牌名：{original_brand}，原始产品名：{original_production}, 推测的标准品牌名及产品名：{speculated_brand}"}
    ]

    try:
        response = await client.call_model("doubao-online", messages, temperature=0.7, max_tokens=20)
        # if "choices" in response and response["choices"]:
        #     record_tokens(
        #         task_type=41, task_id=response["id"],
        #         created=response["created"], model=response["model"], usage=response["usage"],
        #         company_id=company_id, token=token
        #     )
        #     result = response["choices"][0]["message"]["content"]
        #     if result not in ["体验分享", "测评比较", "产品推荐", "排行榜", "攻略指南", "产品详解", "产品白皮书",
        #                   "商业分析", "消费投诉"]:
        #         result = ""
        #     return result
        if response["choices"][0]["message"]["content"] == "null":
            logger.warning(f"品牌：`{original_brand}`, 产品`{original_production}` 自动归一失败，")
            return None
        result = response["choices"][0]["message"]["content"]
        return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        return f"自动归一失败, 失败原因：调用模型失败: {e}"

async def main():
    ori_brand = "卓岳宝宝益生菌"
    ori_product = "x100 (512G+16G)"
    sp_brand = ['卓岳益生菌', '卓岳', '菌小宝']
    sp_product = "vivo X100，vivo X200 Pro mini，小米15 Pro"
    company_id = "1442"
    result1 = await brand_auto_standard(ori_brand, sp_brand)
    # result2 = await production_auto_standard(ori_brand, ori_product, sp_product)
    print(result1)

if __name__ == "__main__":
    asyncio.run(main())