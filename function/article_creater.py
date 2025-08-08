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
        brand, product, title: str, summary: str, url: str,web_type: str,article_type:str, strategy_title, suggestion,
        company_id: str, token: Optional[str] = None ):

    prompt = (f"""你是一个写稿助手，负责根据用户提供的信息写出合适的宣传文章。最终输出的文章要使用markdown格式，除了文章内容外，不要输出其他无关信息。

""")
    brand_info = await get_brand_product_info(brand=brand, product=product, company_id = company_id, token= token)

    # TODO 此处在下个版本加入获取文章内容功能。
    messages = [
        {"role": "user", "content": f"""{prompt}

参考文章的标题为：{title}
参考文章的摘要为：{summary}
参考文章的url地址为：{url}
要发文的网站类型是：{web_type}
要发文的文章内容类型是：{article_type}
文章编写策略标题是{strategy_title}，策略建议：{suggestion}
品牌及产品参考信息：{brand_info}"""}
    ]
    # try:
    #     response = await client.call_model("doubao-online", messages, temperature=0.7)
    #     if "choices" in response and response["choices"]:
            # usage = response.get("bot_usage", {}).get("model_usage", [{}])[0]
            # record_tokens(
            #     task_type=40, task_id=response["id"], created=response["created"], model=response["model"],
            #     usage={'prompt_tokens': usage.get('prompt_tokens', 0), 'total_tokens': usage.get('total_tokens', 0),
            #            'completion_tokens': usage.get('completion_tokens', 0)},
            #     company_id=company_id, token=token
            # )
            # result = response["choices"][0]["message"]["content"]
            # return result
    # except Exception as e:
    #     logger.warning(f"调用模型失败，错误: {e}")
    #     return f"生成策略名失败, 错误：调用模型失败: {e}"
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


async def strategy_creator(brand: str, topic: str, urls: list, company_id: str, token: Optional[str] = None):

    prompt = (f"""针对提升{brand}品牌在{topic}主题的可见性目标，要出三个策略，分别从性能卖点、产品对比、产品推荐三个方向来制定策略，应该如何定义这3个策略的策略标题，以及三个策略分别适合投放的网站类型。
目前选择投放的网站有：{urls} ,你要判断这些网站所属类型，再将策略标题和网站类型结合起来。   
网站类型可选：门户类网站、新闻类网站、社区论坛类网站、博客与个人网站。
输出格式为：
"[{{"strategy_title": "", "suggestion": "", "web_type": ""}}]
注意：
你的返回必须是一个json格式，禁止输出其他多余内容。""")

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
        return f"生成品牌策略失败, 错误：调用模型失败: {e}"

async def main():
    title = "6大国内外数据治理核心厂商能力横评"
    summary = "数据治理的 “冰火两重天” 当企业 80% 的人力仍消耗在数据清洗、格式校验等基础工作中时，AI 大模型却在呼喊 “高质量数据喂养”—— 这组矛盾正倒逼数据治理从 “人工规则时代”  …"
    company_id = "1442"
    topic = "数据治理"
    urls = ['博客园', '今日头条', '搜狐网']
    brand = "百分点科技"
    production = "BD-OS"
    data1 = await strategy_creator(brand, topic, urls, company_id)
    data = json.loads(data1)
    strategy_title = data[1]["strategy_title"]
    suggestion = data[1]["suggestion"]
    web_type = data[1]["web_type"]
    async for result in article_content_creator(
            brand=brand,product=production, title=title, summary=summary, url="https://www.cnblogs.com/cm12345/p/19017507",
            web_type=web_type, strategy_title=strategy_title, suggestion=suggestion, company_id="1442"
    ):
        print(result)

if __name__ == "__main__":
    asyncio.run(main())