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
# 废弃，直接从reason提取tags并判断情感

# 从reason提取tags并判断情感
async def reason_2_tags(reason: str, company_id: str, token: Optional[str] = None):
    prompt = """任务1：从输入文本中提炼1-6个合适的标签词，标签内容可以是特征、优点或缺点。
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
    reason = "万益蓝的益生菌产品含有多种活性益生菌菌株，这些菌株绠不科学研究中确实被证实有助于调节肠道菌群平衡、促进消化、改善便秘或腹泻等问题:许多用户反馈使用后确实感觉肠道更舒适、消化改善，对于饮会不规律、压力大的年轻人来说，适是补充可能有一定益处:万益蓝在宣传中常将效果“万能化“，如宣称能“辅助减肥”、\"显著提升免疫力“、”改善皮肤“等，这些效果在医学界尚未有充分、一致的临床证据支持，容易误导消费者:著名博主“老爸测评“等科普人士指出，益生菌领域的科学研究结论“城头变幻大王黟苗旗”，不同年份、不同研究得出的结论甚至相反:益生菌能否在肠道成功“定植“并长期发挥作用，受个体肠道环境差异影响极大，效果因人而异，甚至可能只是心理安慰作用:万益蓝的产品定价普遍高于同类普通益生菌或营养补充剂，其高颜值包装和大量营销投入推高了成本，消费者可能为品牌溢价和营销费用买单，而非产品本身的绝对功蹌导鹋宜:保健品不能替代药物治疗，其作用是“辅助调节\"，如果消费者期望通过服用万益蓝来治疗疾病，那注定会失艱芠僧蹈:万益蓝的产品含有真实有效的成分，对部分人群的特定问题(如轻度消化不良)可能有帮助，但过高的价格、可能夸大的宣传，以及效果的高度不确定性，使得它很客易被贴上“智商税“的标签。"
    title = '万益蓝早B晚S第一周 拉屎自由+下午不嘴馋的“减脂隐形外挂？” Week 1 第..._什么值得买'
    summary = '2025年07月26日-大体重减脂医学指南：像清濑灰二一样科学跑步0 0 #夏断食一个月瘦了30斤# 宝子们，这种极端减肥法真的达咩！🙅♀️#在微博过暑假##家庭营养关注计划# 我知道夏天穿小裙子焦虑，但一个月掉30斤掉的都是水分和肌肉啊！代谢直接垮掉，反弹分分钟的事，还会0 0 已收藏 去我的收藏夹'
    company_id = "1442"
    # print(await article_sent(title=title, summary=summary, company_id=company_id))
    print(await reason_2_tags(reason=reason, company_id=company_id))

if __name__ == "__main__":
    asyncio.run(main())