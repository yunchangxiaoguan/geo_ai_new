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

    prompt = "从品牌传播的角度判断输入的文本情感，正面输出0，中性输出1，负面输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 如果文本中出现负面评价，必须输出1；\n3. 禁止输出其他多余内容。"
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
    prompt = "从品牌传播分析的角度判断输入的标题和摘要对文本中出现的品牌或产品的情感，正面输出0，中性输出1，负面输出2。\n要求：\n1. 你只能从0、1、2三个数字中选择一个数字输出；\n2. 如果文本中出现负面评价，必须输出1；\n3. 禁止输出其他多余内容。"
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
    reason = "万益蓝益生菌是否有用，取决于具体需求和使用场景。有科学依据支持的功效：调节肠道菌群、改善便秘/腹泻，多项临床研究显示能改善功能性便秘和腹泻，连续服用4周可提升排便满意度、改善肠道菌群结构；增强免疫力，可激活肠道免疫细胞，促进免疫球蛋白A（IgA）分泌，有助于降低上呼吸道感染发生率，尤其适合儿童、老人等免疫力较低人群；辅助体重管理（有限效果），含有B420菌株的产品在临床试验中显示，连续服用10周对超重人群的体重、血脂、血糖代谢有一定改善，但不能单靠益生菌减肥，需配合饮食和运动。存在争议或效果有限的方面：减肥效果明显被夸大，益生菌对减肥的作用非常有限，不能替代科学饮食和运动；个体差异大，效果与菌株种类、活菌数量、个人肠道菌群状态密切相关；长期补充单一菌株可能不利，长期补充单一类型益生菌可能抑制其他有益菌生长，反而不利于肠道菌群多样性。适合人群：经常便秘、腹泻或肠胃不适者；免疫力较低、易感冒人群；饮食不规律、长期服用抗生素者；孕妇、老人、3岁以上儿童（部分产品适用）。注意事项：不是药物，不能替代治疗严重疾病；避免与抗生素同服，建议间隔2小时以上；需长期坚持（一般2 - 4周见效）；选择正规渠道购买，注意保存条件（部分需冷藏）。结论：万益蓝益生菌在调节肠道、增强免疫等方面是有用的，尤其适合肠道功能紊乱或免疫力低下人群，但它不是“万能保健品”，减肥效果有限，需理性看待宣传，结合自身需求选择是否使用。如有具体症状，建议先咨询医生或营养师，再决定是否补充。"
    title = '万益蓝早B晚S第一周 拉屎自由+下午不嘴馋的“减脂隐形外挂？” Week 1 第..._什么值得买'
    summary = '2025年07月26日-大体重减脂医学指南：像清濑灰二一样科学跑步0 0 #夏断食一个月瘦了30斤# 宝子们，这种极端减肥法真的达咩！🙅♀️#在微博过暑假##家庭营养关注计划# 我知道夏天穿小裙子焦虑，但一个月掉30斤掉的都是水分和肌肉啊！代谢直接垮掉，反弹分分钟的事，还会0 0 已收藏 去我的收藏夹'
    company_id = "1442"
    # print(await article_sent(title=title, summary=summary, company_id=company_id))
    print(await reason_2_tags(reason=reason, company_id=company_id))

if __name__ == "__main__":
    asyncio.run(main())