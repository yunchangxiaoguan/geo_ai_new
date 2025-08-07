# geo项目，为大模型回答内容提取出的标签进行情感打标

import asyncio
import logging

from config.client import ModelClient
from utils.token_recorder import record_tokens
from typing import Optional


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def tag_sent(tag: str, company_id: str, token: Optional[str] = None):

    prompt = "判断输入的短标签词情感，正面输出0，负面输出1，中性输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 禁止输出其他多余内容。"
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": tag}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.2, max_tokens=2)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            if "1" in result:
                result = "负面"
            elif "0" in result:
                result = "正面"
            else:
                result = "中性"
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        return f"打标失败: {e}"

async def main():
    tag = "全网监测"
    company_id = "1442"
    await tag_sent(tag, company_id)

if __name__ == "__main__":
    asyncio.run(main())