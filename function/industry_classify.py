# geo项目，对品牌进行行业分类

import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def industry_classify(brand:str,  company_id: str, token: Optional[str] = None):

    prompt = (f"""任务：
判断输入品牌所属的行业，从以下行业中选择：
[""]

输出：
1. 你只能输出最符合的行业，且只能选择一个进行输出；
2. 如果没有符合的行业则可以输出为"null"；
3. 如果不认识该品牌，需要更多资料，则输出为"more"；
4. 禁止输出其他多余内容。""")

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"品牌：{brand}"}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.7, max_tokens=8)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            if result not in ["体验分享", "测评比较", "产品推荐", "排行榜", "攻略指南", "产品详解", "产品白皮书",
                          "商业分析", "消费投诉"]:
                result = "其他"
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('品牌行业分类失败') from e

async def main():
    brand = "vivo"
    company_id = "1442"
    result = await industry_classify(brand, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())