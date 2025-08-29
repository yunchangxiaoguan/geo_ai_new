# 答案打标-提取标签和标签情感判断

import asyncio
import json
import logging
import ast

from config.client import ModelClient
from utils.token_recorder import record_tokens
from typing import Optional


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
# 废弃，直接从reason提取tags并判断情感
async def tag_sent(tags: list, company_id: str, token: Optional[str] = None):

    prompt = "判断输入的列表中的短标签词情感，正面输出0，负面输出1，中性输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 返回也得是json列表且顺序对应；\n3. 禁止输出其他多余内容。"
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": json.dumps(tags, ensure_ascii=False)}
    ]
    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.2, max_tokens=20)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            result = result.replace("0", "'@@正'").replace("1", "'@@负'").replace("2", "'@@中'")
            result = ast.literal_eval(result)
            merged = [a + b for a, b in zip(tags, result)]
            return merged
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        # return f"打标失败: {e}"
        raise RuntimeError('标签情感判断失败') from e

# 从reason提取tags并判断情感
async def reason_2_tags(reason:str, company_id: str, token: Optional[str] = None):
    prompt = f"""任务1：从输入文本中提炼1-6个合适的标签词，标签内容可以是特征、优点、缺点,（数组，元素为字符串，最多6个，去重）；

任务2：判断每个标签词的情感属于`正面/中性/负面`哪一类词汇，并与标签词用`@@`分隔；

输出：
["tag1@@情感"]

要求：
1. 输出必须是一个单行json数组；
2. 禁止输出其他多余内容。
"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": reason}
    ]
    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.6 , max_tokens=100)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('提取标签失败') from e

# 判断reason情感
async def reason_sent(reason: str, company_id: str, token: Optional[str] = None):

    prompt = "判断输入的文本情感，正面输出0，负面输出1，中性输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 如果文本中出现负面评价，必须输出1；\n3. 禁止输出其他多余内容。"
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": reason}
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
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        # return f"提及理由情感判断失败: {e}"
        raise RuntimeError('提及理由情感判断失败') from e

async def main():
    tags = ["全网监测", "质量不好", "质量一般"]
    reason = "第三代骁龙8+AI优化，2亿像素主摄兼顾拍照，但价格较高"
    company_id = "1442"
    print(await reason_2_tags(reason, company_id))

if __name__ == "__main__":
    asyncio.run(main())