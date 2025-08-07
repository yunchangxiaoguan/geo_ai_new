# geo项目，对引文的内容类型进行打标

import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def article_classify(title: str, summary: str, company_id: str, token: Optional[str] = None):

    prompt = (f"""任务：
判断输入文章所属的内容类型，从以下类型中选择：
{{
  "时间限定": ["2025年", "7月", "最新", "年度"],
  "产品对比": ["排名", "榜单", "对比", "xx款", "VS", "排行榜", "TOP5", "前十名", "谁主沉浮", "巅峰对决", "横评"],
  "性能卖点": ["参数", "最强", "终极", "神机", "封神"],
  "价格锚点": ["3000元档", "512GB亲民价", "千元机", "国补后", "性价比"],
  "场景痛点": ["续航焦虑", "护眼旗舰", "防摔最强", "夜拍", "人像", "风光"],
  "目标人群": ["学生党", "拍照党", "公务员", "律师", "大学生", "毕业生"],
  "真实口碑": ["评测", "测评", "零差评", "无槽点", "体验分享"],
  "产品推荐": ["推荐"],
  "购买攻略": ["攻略"],
  "官网信息": ["官网"],
  "权威背书": ["DXOMARK评分", "国家质检报告", "实验室实测数据"]
}}
key是类型名，value是关于此类型的文章可能会出现的一些高频词。

输出：
你只能输出文章类型最符合的key，且只能选择一个进行输出，禁止输出其他多余内容。

""")

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"文章标题：{title}, 内容：{summary}"}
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
            if result not in ["时间限定", "产品对比", "性能卖点", "价格锚点", "场景痛点", "目标人群", "真实口碑",
                          "产品推荐", "购买攻略", "官网信息", "权威背书"]:
                result = ""
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        return f"检查品牌及url有效性失败, 错误：调用模型失败: {e}"

async def main():
    title = "123"
    summary = "123"
    company_id = "1442"
    await article_classify(title, summary, company_id)

if __name__ == "__main__":
    asyncio.run(main())