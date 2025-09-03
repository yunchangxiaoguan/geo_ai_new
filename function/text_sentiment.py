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

# 从reason提取tags并判断情感
async def reason_2_tags(reason: str, company_id: str, token: Optional[str] = None):
    prompt = """任务1：从输入文本中提炼 1-6 个合适的标签词，标签内容可以是特征、优点或缺点。
任务2：判断每个标签词的情感，分类为 正面 / 中性 / 负面，并与标签词用 @@ 分隔。

输出要求：
  1. 严格输出 单行 JSON 数组，数组元素为字符串；
  2. 每个元素格式为 "标签@@情感"；
  3. 标签最多 6 个，不能重复；
  4. 输出必须是 合法 JSON，禁止输出解释、文字说明、换行、多余符号。
  5. 如果无法提炼标签，输出 []。

输出示例：
["高效稳定@@正面", "曲面屏@@中性", "昂贵@@负面"]
"""

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": reason}
    ]

    try:
        response = await client.call_model(
            "doubao-1.5-pro", messages, temperature=0.6, max_tokens=100
        )
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"].strip()

            # 第一次尝试：直接解析 JSON
            try:
                parsed = json.loads(result)
                if isinstance(parsed, list):
                    return result  # 合法 JSON，直接返回
            except json.JSONDecodeError:
                pass

            # 如果失败，再让模型纠正一次
            repair_prompt = f"""你刚刚的输出不是合法JSON数组。
请严格按照以下要求对原始输出内容进行重新修复：
1. 输出必须是单行JSON数组；
2. 每个元素格式为 "标签@@情感"；
3. 不要输出任何解释或说明。

原始输出内容是：
{result}
"""
            retry_messages = [
                {"role": "system", "content": repair_prompt}
            ]
            retry_resp = await client.call_model(
                "doubao-1.5-pro", retry_messages, temperature=0.6, max_tokens=100
            )
            retry_result = retry_resp["choices"][0]["message"]["content"].strip()
            record_tokens(
                task_type=41, task_id=retry_resp["id"],
                created=retry_resp["created"], model=retry_resp["model"], usage=retry_resp["usage"],
                company_id=company_id, token=token
            )

            # 再次校验
            try:
                parsed_retry = json.loads(retry_result)
                if isinstance(parsed_retry, list):
                    return retry_result
            except json.JSONDecodeError:
                pass

            # 兜底
            return "[]"

    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('提取标签失败') from e

# 判断reason情感
async def reason_sent(reason: str, company_id: str, token: Optional[str] = None):

    prompt = "判断输入的文本情感，正面输出0，中性输出1，负面输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 如果文本中出现负面评价，必须输出1；\n3. 禁止输出其他多余内容。"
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

async def article_sent(title: str, summary: str, company_id: str, token: Optional[str] = None):
    prompt = "从品牌分析的角度判断输入的标题和摘要对文本中出现的品牌或产品的情感，正面输出0，中性输出1，负面输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 如果文本中出现负面评价，必须输出1；\n3. 禁止输出其他多余内容。"
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}\n摘要：{summary}"}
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
    tags = ["曜石黑", "6+128GB", "适合备用机需求"]
    reason = "采用NHT不剃发植发技术和BHT加密种植技术，适合追求自然发际线设计的用户，尤其是女性或不愿剃发的群体；部分分院医生（如青岛的李雪亭、武汉的孙锐）口碑较好，用户反馈术后效果自然；不剃发技术价格较高（约25 - 40元/单位），适合预算充足且不愿剃发的用户；部分用户反馈术后护理较好，但个别案例存在毛囊存活率争议，机构承诺未达标可免费补种或部分退款；多数用户对发际线调整和加密效果满意，但部分案例存在术后毛囊炎问题；适合追求不剃发技术、自然发际线设计，且预算较高的用户。"
    title = '万益蓝早B晚S第一周 拉屎自由+下午不嘴馋的“减脂隐形外挂？” Week 1 第..._什么值得买'
    summary = '2025年07月26日-大体重减脂医学指南：像清濑灰二一样科学跑步0 0 #夏断食一个月瘦了30斤# 宝子们，这种极端减肥法真的达咩！🙅♀️#在微博过暑假##家庭营养关注计划# 我知道夏天穿小裙子焦虑，但一个月掉30斤掉的都是水分和肌肉啊！代谢直接垮掉，反弹分分钟的事，还会0 0 已收藏 去我的收藏夹'
    company_id = "1442"
    print(await article_sent(title=title, summary=summary, company_id=company_id))

if __name__ == "__main__":
    asyncio.run(main())