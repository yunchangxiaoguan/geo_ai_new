# 答案打标-提取标签和标签情感判断

import asyncio
import json
import logging
import ast
from idlelib.window import add_windows_to_menu

from config.client import ModelClient
from utils.token_recorder import record_tokens
from typing import Optional


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()

# 从reason提取tags并判断情感
async def reason_2_tags(brand: str, product: str, reason: str, company_id: str, token: Optional[str] = None):
    prompt = """任务1：从输入文本中提炼1-6个合适的与品牌产品相关的标签词，标签内容可以是特征、优点或缺点。
任务2：从品牌传播的角度，判断每个标签词的情感，分类为 正/中/负，并与标签词用 @@ 分隔。

情感判断规则：
  1.从品牌传播的角度分析标签的情感是正面、中性还是负面。
  2.如标签明确表达对品牌或产品积极正面态度，判定为正。如 “推荐购买”“使用体验极佳”“质量远超预期” 等。
  3.如标签中表达明确不满、吐槽、抱怨等负面情绪，判断为负。如“故障率高”““夸大宣传”“效果不好”等。
  4.如果标签为客观陈述事实、无明显情感偏向，则判定为中。

输出要求：
  1. 严格输出单行JSON 数组，数组元素为字符串；
  2. 每个元素格式为 "标签@@情感"；
  3. 标签最多6个，不能重复；
  4. 如果文本中有负面内容，必须保证负面标签被提取出来。
  5. 输出必须是合法JSON，禁止输出解释、文字说明、换行、多余符号。
  6. 如果无法提炼标签，输出 []。

输出示例：
["高效稳定@@正", "曲面屏@@中", "昂贵@@负"]
"""

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"品牌产品：`{brand} {product}`, 提及理由：`{reason}`"}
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
2. 每个元素格式为 "标签@@情感"，情感有正/中/负；
3. 不要输出任何解释或说明。

输出示例：
["高效稳定@@正", "曲面屏@@中", "昂贵@@负"]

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
async def reason_sent(brand: str, product: str, reason: str, company_id: str, token: Optional[str] = None):

    prompt = f"""从品牌传播的角度判断输入的提及理由情感，正面输出0，中性输出1，负面输出2。
情感判断规则：
  1.从品牌传播的角度分析提及理由的情感是正面、中性还是负面。
  2.如提及理由明确表达对品牌或产品积极正面态度，判定为正。
  3.如提及理由中表达明确不满、吐槽、抱怨等负面情绪，判断为负。如“故障率高”““夸大宣传”“效果不好”等。
  4.如果提及理由为客观陈述事实、无明显情感偏向，则判定为中。
    
要求：
  1. 你只能从0、1、2三个数字中选择一个数字输出；
  2. 如果提及理由中出现负面评价，必须输出2；
  3. 禁止输出其他多余内容。"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"品牌产品：`{brand} {product}`, 它的提及理由：`{reason}`"}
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
            result = map_sent(result)
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        # return f"提及理由情感判断失败: {e}"
        raise RuntimeError('提及理由情感判断失败') from e

async def article_sent(title: str, summary: str, company_id: str, token: Optional[str] = None):
    prompt = f"""从品牌传播分析的角度判断输入的标题和摘要对文本中出现的品牌或产品的情感，正面输出0，中性输出1，负面输出2。
要求：
1. 你只能从0、1、2三个数字中选择一个数字输出；
2. 如果文本中出现负面评价，必须输出2；
3. 禁止输出其他多余内容。"""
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
            result = map_sent(result)
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('提及理由情感判断失败') from e


def map_sent(text):
    if "0" in text:
        return "0"
    if "1" in text:
        return "1"
    if "2" in text:
        return "2"
    else:
        return "1"


async def main():
    tags = ["曜石黑", "6+128GB", "适合备用机需求"]
    reason = "它是一款热销的益生菌及相关健康产品，但其实际效果和营销方式引发了一些讨论。支持观点（非智商税）：核心功效宣称调节肠道菌群平衡、缓解便秘/腹泻、辅助减肥（如减少脂肪吸收、促进代谢）；成分与技术含特定益生菌株（如乳双岐杆菌B420）、利体素、白芸豆提取物（α - 淀粉酶抑制剂）；不少用户反馈改善了肠道问题（如便秘）、食用方便；与营养师、医生等合作进行科普；国产知名品牌，销量巨大（如益生菌系列全网销量破6亿瓶）。争议与质疑（智商税嫌疑）：减肥效果存疑，部分用户反馈体重无变化甚至增加，专家指出证据等级弱；“控卡”是注册商标而非功效承诺；白芸豆提取物的实际效果缺乏统一标准；益生菌减肥效果的科学证据强度和普适性受质疑；白芸豆提取物在实际应用中的活性、含量和最终效果受多种因素影响；效果不一，部分用户反馈无效、甚至出现胀气、便秘、腹泻等不良反应；价格较高；精准营销，主打“不运动不节食也能瘦”，利用明星和达人种草，可能放大焦虑；曾因广告违法行为受罚；引用数据被指经不起推敲；高销量未必直接证明产品功效，可能反映了其营销能力和击中了消费者的需求（或焦虑）。"
    title = '万益蓝早B晚S第一周 拉屎自由+下午不嘴馋的“减脂隐形外挂？” Week 1 第..._什么值得买'
    summary = '2025年07月26日-大体重减脂医学指南：像清濑灰二一样科学跑步0 0 #夏断食一个月瘦了30斤# 宝子们，这种极端减肥法真的达咩！🙅♀️#在微博过暑假##家庭营养关注计划# 我知道夏天穿小裙子焦虑，但一个月掉30斤掉的都是水分和肌肉啊！代谢直接垮掉，反弹分分钟的事，还会0 0 已收藏 去我的收藏夹'
    company_id = "1442"
    # print(await article_sent(title=title, summary=summary, company_id=company_id))
    print(await reason_2_tags(brand= "万益蓝", product="", reason=reason, company_id=company_id))

if __name__ == "__main__":
    asyncio.run(main())