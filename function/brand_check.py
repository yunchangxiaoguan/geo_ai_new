# 检查用户输入是否是正确的品牌,还没启动

import asyncio
import logging

from config.client import ModelClient
from utils.token_recorder import record_tokens

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def check_brand_url(brand, url):

    prompt = "检查用户输入的品牌和url是否正确和有效，如果有效则返回1，如果错误或无效则返回0，你只能返回1或者0，不要返回其他内容。"
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"品牌：{brand}, url：{url}"}
    ]

    try:
        response = await client.call_model("doubao-online", messages, temperature=0.7, max_tokens=30)
        if "choices" in response and response["choices"]:
            result = response["choices"][0]["message"]["content"]
            print(result)
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        # return f"检查品牌及url有效性失败, 错误：调用模型失败: {e}"
        raise RuntimeError('查品牌及url有效性失败') from e

async def main():
    brand = "百分点科技集团"
    url = "www.percent.cn"
    await check_brand_url(brand, url)

if __name__ == "__main__":
    asyncio.run(main())