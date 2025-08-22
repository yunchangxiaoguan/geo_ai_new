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

    prompt1 = (f"""任务：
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
  "权威背书": ["DXOMARK评分", "国家质检报告", "实验室实测数据"],
  
  "体验分享
  "测评比较
  "产品推荐
  "排行榜
  "攻略指南
  "产品详解
  "官方信息
  "商业分析
  "消费投诉
}}
key是类型名，value是关于此类型的文章可能会出现的一些高频词。

输出：
你只能输出文章类型最符合的key，且只能选择一个进行输出，禁止输出其他多余内容。

""")
    # 暂时去掉  "消费投诉" : "1. 消费者投诉，来自投诉网站；2. 媒体对消费者投诉的汇总、投诉案例的报道"
    prompt = (f"""任务：
判断输入文章所属的内容类型，从以下类型中选择：
{{
  "体验分享" : "分享实际体验、试用感受，评价产品效果，侧重真实感受的分享，而非参数方面的评测比较"
  "测评比较" : "1. 单一产品深度测评，说明细节功能点、效果；2. 多产品多维度细化的横评测试、比较"
  "产品推荐" : "直接推荐某个或某些品牌/产品，说明产品参数、能力、优点、效果，无明显的排行倾向"
  "排行榜" : "对多个品牌、产品进行从高到低排名，并具体说明产品的能力、效果、优势、推荐理由等，篇幅较长，部分会带有产品评分"
  "攻略指南" : "1. 一般聚焦多款产品，往往会根据不同用户群体、价格、场景、用途等提出购买建议等，侧重教学怎么挑选并推荐对应产品，内容全面，篇幅较长；2. 避雷、避坑指南"
  "产品详解" : "针对单一产品或服务的性能参数、具体内容、服务细节等的非常详细、多角度、多方面的解析和说明，多为官方软文通稿的转载传播"
  "产品白皮书" : "1. 由官方编写的关于产品的说明文档，细化解释产品参数、关键技术、服务方案、应用场景等，更为技术化、官方化2. 多来源于品牌/产品官方网站，官方公众号、微博账号等3. 标题多包含品牌名称、品牌官网名称"
  "商业分析" : "针对某品牌/企业的经营状况的分析，涉及财报、盈利、IPO、上市、高管等多方面的内容分析"
}}
key是类型名，value是关于此类型的文章的一些解释说明和定义。

输出：
你只能输出文章类型最符合的key，且只能选择一个进行输出，如果没有符合的文章类型则可以输出为空值。禁止输出其他多余内容。""")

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
            if result not in ["体验分享", "测评比较", "产品推荐", "排行榜", "攻略指南", "产品详解", "产品白皮书",
                          "商业分析", "消费投诉"]:
                result = ""
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        return f"检查品牌及url有效性失败, 错误：调用模型失败: {e}"

async def main():
    title = "拍人好看的拍照手机排行榜：2025年用户真实口碑"
    summary = "在当今社交媒体时代,手机拍照能力(CamMark)已成为消费者选购设备的重要标准。尤其对于追求人像摄影的用户而言,如何选择一台“拍人好看”的手机至关重要。本文从2025年热门机型中筛选出同价位段表现突出的拍照手机,结合人像摄影核心功能进行横向评测,为你推荐最适合的拍照神器。  1. 荣耀400 Pro:人像摄影的全能王者  在本次榜单中,荣耀400 Pro以绝对优势登顶。其人像摄影能力不仅体现在硬"
    company_id = "1442"
    result = await article_classify(title, summary, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())