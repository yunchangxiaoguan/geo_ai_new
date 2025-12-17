import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.name_standardization import name_standard_local
from utils.prompt_loader import load_prompts, render_prompt
from utils.normalize_all import map_sent, map_article_type


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def article_classify(brand: str, title: str, summary: str, company_id: str, token: Optional[str] = None):
    template = load_prompts(prompt_type="article")
    prompt = render_prompt(template.get("article_classify"), variables={})
#     prompt = f"""### 任务说明
#
# 请根据输入的文章标题和文章摘要内容，从以下类型中判断其最符合的内容类型：
#
# ---
#
# ### **排行榜**
# - 标题中包含如“这六款”“Top6”“十大品牌”“五大旗舰手机”“三款推荐”“最强XXX推荐”“五大XXX推荐”“推荐排行”“XX排名”“品牌推荐”“XX排行榜”“最新榜单”“推荐榜”“十佳品牌”“好评榜”等关键词。
# - 正文以“第一、第二、第三”或“1.XX品牌、2.XX品牌、3.XX品牌”等格式逐个介绍产品，即使未强调排名依据，也会按品牌亮点介绍，或为每款产品提供简要说明。
# - 对多个品牌或产品进行从高到低的排名，并阐述产品能力、优势、推荐理由，有时包含评分。
#
# ---
#
# ### **体验分享**
# - 分享使用经历或试用感受，评价产品实际效果，重点在真实体验，而非参数或专业测评。
#
# ---
#
# ### **测评比较**
# - 针对多款产品或服务，从多个维度细化的横评测试，如从产品配置、性能参数、功能场景、用户体验等各层面的对比、解析或说明；
# - 文章标题中可能会同时列举多款品牌名或产品名；
# - 文章标题中可能会存在“横评”“对比测评”等类型关键词的文章。
#
# ---
#
# ### **产品详解**
# - 针对单一产品或服务的全方位、多角度的剖析解读，通常包括产品配置、性能参数、适用对象、服务细节等的方面的解析和说明；
# - 文章标题可能会直接提及产品名。
#
# ---
#
# ### **攻略指南**
# - 围绕某一品类的定义、运作机制、常见误区等展开，帮助读者科学认识产品，或者根据不同用户群体、价格、场景、用途等提出建议；
# - 文章标题中包含、形如“XX有没有效”“对于XX的人，哪种XX更适合”“某类人群应该如何选择某种产品”“哪种产品适合某类人群”的文章；
# - 标题中不涉及具体品牌名、产品名，但可能包含“攻略”“指南”“选购要点”“如何选购”“避雷”“避坑”等类型关键词的文章。
#
# ---
#
# ### **商业分析**
# - 针对品牌或企业经营状况的内容，例如财报、盈利、IPO、上市、高管动态等分析。
# - 标题含“XX分析报告”“调研报告”等形式。
#
# ---
#
# ### **消费投诉**
# - 投诉类信息。
#
# ---
#
# ### **品牌宣发**
# - 标题包含明确品牌名称，并涉及品牌获奖、产品荣誉等相关报道。
# - 官方发布的产品说明文档，详述产品参数、关键技术、服务方案、应用场景等内容。
#
# ---
#
# ### **百科词条**
# - 标题中必须包含“百科”, “baike”字样。
#
# ---
#
# ### 输出要求
# 你只能选择一个与文本最匹配的类型（key）。
# 如果没有符合的类型，可输出为 **其他**。
# 禁止输出任何额外内容。"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}, 摘要：{summary}"}
    ]

    try:
        response = await client.call_model(
            model_name="qwen3-4b-Instruct",
            messages=messages,
            temperature=0.7,
            top_k=20,
            top_p=0.8,
            max_tokens=50
        )

        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            first_article_type = response["choices"][0]["message"]["content"]
            final_article_type = map_article_type(first_article_type)
            if final_article_type == "其他":
                article_sent = await _article_sent(brand, title, summary, company_id)
                brand_result = "无"
            else:
                brand_result = await _article_brand_extract(title, summary, final_article_type, company_id)
                article_sent = await _article_sent(brand, title, summary, company_id)
            return {
                "type": final_article_type,
                "brand": brand_result,
                "sent": article_sent
            }
    except Exception as e:
        logger.error(f"文章类型判断调用模型失败，错误: {e}")
        return {
        "type": "其他",
        "brand": "无",
        "sent": "1"
    }


async def _article_brand_extract(
        title: str, summary: str, article_type: str, company_id: str, token: Optional[str] = None
):
    article_type_map = {
"排行榜": "提取首个出现的品牌名",
"体验分享": "提取首个出现的品牌名",
"测评比较": "提取首个出现的品牌名",
"产品详解": "提取产品对应的品牌名",
"攻略指南": "提取首个出现的品牌名",
"商业分析": "提取首个出现的品牌名",
"消费投诉": "提取首个出现的品牌名",
"品牌宣发": "提取首个出现的品牌名",
"百科词条": "提取首个出现的品牌名"
}

    template = load_prompts(prompt_type="article")
    prompt = render_prompt(template.get("article_brand_extract"), variables={"article_type": article_type_map[article_type]})

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}, 摘要：{summary}"}
    ]

    try:
        response = await client.call_model(
            model_name="qwen3-4b-Instruct",
            messages=messages,
            temperature=0.7,
            top_k=20,
            top_p=0.8,
            max_tokens=50
        )

        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            result = response["choices"][0]["message"]["content"]
            if result == "无":
                final_result = result
                return final_result

            # 对提取结果的检查
            check_prompt = f"""品牌名定义：品牌名是明确具体、唯一、可指认的商业品牌实体，通常对应某一家公司或某一明确的商品/商品系列。
合格的品牌名要求：
1. 不能是产品名；
2. 要保证脱离文本只看名字就能和品牌实体对应起来。
            
基于以上定义和要求，请分析判断从以下内容中提取到的品牌名是否正确：
标题：{title}
摘要：{summary}
提取到的品牌名：“{result}”

先说“是”或“否”再给理由"""
            messages = [
                {"role": "system", "content": check_prompt},
            ]

            check_response = await client.call_model(
                model_name="qwen3-4b-Instruct",
                messages=messages,
                temperature=0.7,
                top_k=20,
                top_p=0.8,
                max_tokens=2
            )

            if "否" in check_response["choices"][0]["message"]["content"]:
                final_result = "无"
            else:
                # TODO 此处计划新增 brand_code
                standardized_result = await name_standard_local(result)
                final_result = standardized_result.get("final_brand", "")
            return final_result
    except Exception as e:
        logger.error(f"文章提取品牌调用模型失败，错误: {e}")
        return "无"


async def _article_sent(brand: str, title: str, summary: str, company_id: str, token: Optional[str] = None):
    prompt = f"""从品牌传播分析的角度判断输入的标题和摘要对品牌主体`{brand}`的情感，正面输出0，未提及品牌主体/中性输出1，负面输出2。
要求：
1. 你只能从0、1、2三个数字中选择一个数字输出；
2. 如果文本中出现关于品牌主体`{brand}`的负面评价，必须输出2；
3. 禁止输出其他多余内容。
"""

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}\n摘要：{summary}\n分析品牌主体{brand}"}
    ]
    try:
        response = await client.call_model("qwen3-4b-Instruct", messages,
                                           temperature=0.7, top_k=20, top_p=0.8, max_tokens=2)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="100"
            # )
            result = response["choices"][0]["message"]["content"]
            print(result)
            result = map_sent(result)
            return result
    except Exception as e:
        logger.error(f"文章情感判断调用模型失败，错误: {e}")
        return "1"


async def main():
    brand = "美的"
    title = "从平价到顶级——保姆级面霜攻略"
    summary = f"""
"
 预告了好久的面霜合集终于被我码出来了，可能是这几年写的合集太多，林林总总攒下来不少产品，所以也是没想到一总结居然出来这么多，虽然很多都是写过的，但里边我还是放了很多新品跟超级冷门的彩蛋等大家去发掘，那废话就不多说，直接开始吧~ 
 
 
 平价篇 
 
 BM肌活糙米焕活柔肤霜 
 关键词：轻质保湿、抗氧化 
 保湿度：★★★☆ 
 推荐指数：★★★★ 
 难得有一款专门给油皮设计的面霜。 
 其实油皮排斥面霜除了本身可能会带来的过润感之外，大部分面霜中的高"
"""
    company_id = "1442"
    result = await article_classify(brand, title, summary, company_id)
    # result2 = await article_brand_extract(title, summary, result, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())