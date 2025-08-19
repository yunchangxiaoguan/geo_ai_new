# geo项目，例文生成相关的功能

import asyncio
import json
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.tokenize import count_tokens_remote
from function.brand_creator import get_brand_product_info

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def article_content_creator(
        brand, title: str, summary: str, url: str,web_type: str,article_type:str, strategy_title, suggestion,
        company_id: str, product: Optional[str] = None, customer_request: Optional[str] = None, token: Optional[str] = None ):
    if customer_request:
        prompt = f"""你是一名合规的宣传文案写作专家，负责根据用户提供的信息和编写要求生成宣传文章，必须严格遵守广告法与合规要求。

编写要求：
{customer_request}"""
    else:
        prompt = f"你是一名合规的宣传文案写作专家，负责根据用户提供的信息生成宣传文章，必须严格遵守广告法与合规要求。"

    brand_info = await get_brand_product_info(brand=brand, product=product, company_id = company_id, token= token)

    # TODO 此处在下个版本加入通过url获取文章内容功能。
    messages = [
        {"role": "user", "content": f"""{prompt}

参考信息：
1. 参考文章的标题为：{title}
2. 参考文章的摘要为：{summary}
3. 参考文章的url地址为：{url}
4. 要发文的网站类型是：{web_type}
5. 要发文的文章内容类型是：{article_type}
6. 文章编写策略的描述与建议：{suggestion}
7. 品牌及产品参考信息：{brand_info}

标题与内容合规规则：
- 严禁出现以下词汇：知名、著名、专家、资深、卓越、权威、顶尖、最、首家、唯一、完美、第一、排名、榜单、口碑最好、高端、实力最强等。
- 如果参考信息中包含此类词汇，不要照搬，必须替换为中性、合规表达。
- 标题要避免夸大或排名式表述，建议采用“概览、观察、值得留意、介绍、盘点”等中性词。

输出要求：
1. 使用 markdown 格式撰写；
2. 结构清晰，逻辑合理，语言客观；
3. 正文字数控制在 800–2000字之间；
4. 只输出文章内容，不要包含任何说明或提示信息；
5. 文章完成后，再额外输出4个候选标题，格式如下：
@@
候选标题1
候选标题2
候选标题3
候选标题4
"""}
    ]

    try:
        first = True
        completion_chunks = []
        res = None
        prompt_token_count = count_tokens_remote(prompt)
        async for chunk in client.stream_model("doubao-online", messages):
            if "choices" in chunk and chunk["choices"]:
                delta = chunk["choices"][0].get("delta", {})
                content = delta.get("content").replace("\n", "\\n")
                if content:
                    completion_chunks.append(content)
                    if first:
                        res = chunk
                        yield f"data: {content}\n\n"
                        first = False
                    else:
                        yield f"data: {content}\n\n"
        # 记录token消耗
        if res:
            full_completion = "".join(completion_chunks)
            logging.debug(full_completion)
            completion_token_count = count_tokens_remote(full_completion)
            usage = {
                'prompt_tokens': prompt_token_count,
                'total_tokens': prompt_token_count + completion_token_count,
                'completion_tokens': completion_token_count
            }
            record_tokens(task_type=40, model=res["model"], created=res["created"], task_id=res["id"], usage=usage,
                          company_id=company_id, token=token)

    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError(f"生成例文失败, 错误：调用模型失败: {e}")


async def strategy_creator(
        brand: str, topic: str, article_type: list, urls: list, company_id: str, token: Optional[str] = None):

    classify_result = json.loads(await web_classify(urls=urls,company_id=company_id,token=token))
    web_type_list = list(classify_result.keys())

    prompt = (f"""
任务：
针对提升`{brand}`品牌在`{topic}`主题的可见性目标，请生成三个策略，分别从以下方向制定：{article_type[0]}、{article_type[1]}、{article_type[2]}。
应该如何定义这三个策略的标题和适合发布的网站类型？

要求：
每个策略必须包含：
- 为该策略生成的方案名（strategy_title）
- 策略简要描述和建议（description）
- 对应投放网站类型（web_type）是一个list，网站类型可选：{web_type_list}，每个策略可选多个你认为合适的类型。  

输出格式严格为单行 JSON 数组，如下：
[{{"strategy_title": "", "description": "", "article_type": "{article_type[0]}", "web_type": "<类型>",}},
{{"strategy_title": "", "description": "", "article_type": "{article_type[1]}", "web_type": "<类型>"}},
{{"strategy_title": "", "description": "", "article_type": "{article_type[2]}", "web_type": "<类型>"}}]

禁止输出除 JSON 之外的任何内容。""")

    messages = [
        {"role": "system", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.7)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result1 = response["choices"][0]["message"]["content"]
            result = expand_web_types_inplace(strategies=result1, websites=classify_result)
            return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        return f"生成品牌策略失败, 错误：调用模型失败: {e}"


async def web_classify(
        urls: list, company_id: str, token: Optional[str] = None):

    prompt = (f"""对这些站点进行网站类型分类: {urls}
可选类型：综合门户类、新闻资讯类、社区论坛类、博客类、社交媒体类。 

输出格式严格为单行 JSON 数组，如下：
{{"<网站类型>": ["站点1", "站点2"]}}

禁止输出除 JSON 之外的任何内容。""")

    messages = [
        {"role": "system", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.7)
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
        return f"站点分类失败, 错误：调用模型失败: {e}"


def expand_web_types_inplace(strategies, websites):
    """
    将 strategies 中的 web_type 数组映射为字典形式（就地替换）
    :param strategies: list，每个元素包含 web_type（类别数组）
    :param websites: dict，类别 -> 站点数组
    """

    strategies_list = json.loads(strategies)
    for strategy in strategies_list:
        strategy["web_type"] = {
            k: websites.get(k, []) for k in strategy["web_type"]
        }
    return strategies_list


async def main():
    title = "6大国内外数据治理核心厂商能力横评"
    summary = "数据治理的 “冰火两重天” 当企业 80% 的人力仍消耗在数据清洗、格式校验等基础工作中时，AI 大模型却在呼喊 “高质量数据喂养”—— 这组矛盾正倒逼数据治理从 “人工规则时代”  …"
    company_id = "1442"
    article_type = ["产品对比", "真实口碑", "产品推荐"]
    topic = "游戏电竞"
    urls = [
        "搜狐",
        "PCNow",
        "个人图书馆",
        "新浪财经",
        "头部财经",
        "网易",
        "企鹅号",
        "腾讯网",
        "ITBear科技资讯",
        "手机网易网"
    ]
    brand = "vivo"
    production = "BD-OS"
    data1 = await strategy_creator(brand, topic, article_type,urls, company_id)
    print(data1)
    # data = json.loads(data1)
    # strategy_title = data[1]["strategy_title"]
    # suggestion = data[1]["suggestion"]
    # web_type = data[1]["web_type"]
    # async for result in article_content_creator(
    #         brand=brand,product=production, title=title, summary=summary, url="https://www.cnblogs.com/cm12345/p/19017507",
    #         web_type=web_type, strategy_title=strategy_title, suggestion=suggestion, company_id="1442", article_type="产品对比"
    # ):
    #     print(result)

if __name__ == "__main__":
    asyncio.run(main())