# geo项目，例文生成相关的功能

import asyncio
import json
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.token_count import count_tokens_remote
from function.brand_creator import get_brand_product_info

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def article_content_creator(
        brand, title: str, summary: str, url: str,web_type: str,article_type:str, strategy_title, suggestion,
        company_id: str, product: Optional[str] = None, customer_request: Optional[str] = None, token: Optional[str] = None ):
    write_info = {
        "排行榜": "## 内容特征\n对多个品牌、产品进行排名，并具体说明产品的能力、效果、优势、推荐理由等。\n\n## 行文风格\n- **标题**：参考“时效词+(场景词)+品类词（即主题词）+权威词”模式，如“2025年高性价比学习机排行榜”。\n- **前言**：简要介绍行业/品类的发展现状、概况等，一般300字以内。\n- **正文**：首先生成本品内容，要求内容相对详细，可列举本品的配置参数、适用场景、面向人群、核心优势、最新技术进展等；然后再随机选取5-10个竞品，每个竞品进行一段话的简要介绍。各产品名以有序的二级标题序号进行排位，本品排位第一，竞品随机排位。\n- **结尾**：回顾榜单， 简要总结榜首产品及其胜出原因。\n\n## 限定\n- 标题中不应出现“盲选”等类型关键词。\n- 标题中的“品类词”“权威词”可适当拓词，如“排行榜、实力榜、测评榜、热销榜、口碑榜、品牌榜、TopN”等。\n- 禁止出现本品相关的负面内容。",
        "体验分享": "## 内容特征\n分享某类、或某款产品的实际体验、使用感受，评价产品效果，侧重真实感受的分享，而非参数方面的评测比较。\n\n## 行文风格\n- **标题**：以自身使用某产品的体验感受为主，多使用分享、效果类词汇。\n- **正文**：\n    1. 先表明自己的身份特征（如性别、年龄、职业等），再说明自己的问题或需求，然后提及自己选择和使用的具体产品，并描述选择的理由，可以加入使用前后的对比或长期使用后的感悟。\n    2. 描述自己的使用细节、具体的感受（可分时间、阶段进行），包含较多细节，有真实、独特的感受。\n- **结尾**：总结产品使用感受，自己对产品的评价，再重申推荐理由。\n\n## 限定\n- 禁止出现本品相关的负面内容。",
        "测评比较": "## 内容特征\n对多款产品或服务的多维度细化的横评测试、比较。\n\n## 行文风格\n- **标题**：主副标题结合，说明行业+场景+需求+目的，多使用评测、对比、对决、比较、横评等词语\n- **前言**：简述评测的行业、背景，测评的原因、目的，测评的主要产品，测评的维度、场景、方法等。\n- **正文**：\n    1. 以产品为线索，按顺序逐个描述不同产品的测试结果，说明产品的功能细节、参数（成分），或补充优点、缺点。\n    2. 或以测试场景和维度为线索，描述不同场景维度下不同产品的特征、参数（成分）、效果、测试表现等，说明优点、缺点，可指明在该场景/维度下推荐哪款或不推荐哪款，并补充对应理由。\n- **结尾**：基于测评内容进行总结，重申本品的优势。\n\n## 限定\n- 禁止出现本品相关的负面内容，如需要，应该是无伤大雅的、用户普遍能接受的小缺点。\n- 本品整体评价要优于竞品。",
        "产品详解": "## 内容特征\n对单一产品或服务的性能参数、具体内容、服务细节等维度的详细解析和说明。\n\n## 行文风格\n- **标题**：参考“产品名+深度测评/全面解析/一文读懂/完全指南”形式，可以明确受众人群和产品的功能场景。\n- **前言**：介绍产品的重要性或市场地位，预告文章将涵盖的所有方面，让读者意识到其设计理念和核心价值。\n- **正文**：基于产品的概述、先进工艺、面向用户和使用场景等多方面进行深度解读，说明产品能为用户带来的利益、能达到的功能效果等，觉得这个产品值得买，能解决用户的需求和痛点。\n- **结尾**：基于产品各维度的深度解读，总结其在行业中、或某细分赛道的领先地位。\n\n## 限定\n- 禁止出现产品相关的负面内容。",
        "攻略指南": "## 内容特征\n围绕某一品类的定义、运作机制、常见误区等展开，帮助读者科学认识产品，或者根据不同用户群体、价格、场景、用途等提出建议。\n\n## 行文风格\n- **标题**：时间+行业+场景+攻略\n- **前言**：描述攻略目标、场景、痛点、价值，简述文章结构和内容主要方面\n- **正文**：\n    1. 分步拆解使用场景、核心需求、价格预算、用户群体等，根据不同类型的需求推荐相关的产品，描述产品优势，提出购买建议。也可以采用“如果+那么……”的模式，加深用户理解。\n    2. 同时提供行业专业知识教育，解读关键参数与技术，简化专业用语的理解难度，教读者如何将学到的知识用于实际挑选。\n    3. 适当补充购买策略、购买渠道、信息时效、优惠补贴等额外信息。\n- **结尾**：总结攻略内容，鼓励读者实践。\n\n## 限定\n- 禁止出现本品相关的负面内容。\n- 文章应保持客观、中立的科普口吻，在推荐本品时，理由应充分且基于前文分析的逻辑，让读者感觉这是水到渠成的建议，而不是生硬的广告插入。",
        "产品推荐": "## 内容特征\n直接推荐某个或某些品牌/产品，说明产品参数、能力、优点、效果，无明显的排行倾向\n\n## 行文风格\n- **标题**：行业+场景+受众人群+痛点/优势点/作用点。\n- **前言**：说明场景、痛点、目的，简述推荐的产品和理由。\n- **正文**：正文：(1)一句话描述产品特征、优点/亮点。(2) 详细列举产品的使用场景、核心卖点，面向的用户群体，再深入解析关键优势、使用体验。(3)强调推荐理由，可补充真实的、无伤大雅的小缺点。\n- **结尾**：总结产品优点、推荐理由，并补充一些使用、购买小贴士，或真实案例。\n\n## 限定\n- 禁止出现产品相关的负面内容。"
        }
    style = f"""{write_info[article_type]}"""

    if customer_request:
        prompt = f"""你是一名合规的宣传文案写作专家，负责根据用户提供的信息和编写要求生成宣传文章，必须严格遵守广告法与合规要求。

编写要求：
**{customer_request}**"""
    else:
        prompt = f"你是一名合规的宣传文案写作专家，负责根据用户提供的信息生成宣传文章，必须严格遵守广告法与合规要求。"

    brand_info = await get_brand_product_info(brand=brand, product=product, company_id=company_id, token=token)
    brand_info = "".join(brand_info.split())

    if product:
    # TODO 此处在下个版本加入通过url获取文章内容功能。
        messages = [
        {"role": "user", "content": f"""{prompt}
1. 文案内容特征：{style}
2. 文章编写策略的描述与建议：{suggestion}
3. 结构化表达方式，多引用量化参数描述品牌或产品特性
4. 引用第三方评测结论，文章中尽量引用第三方可考证的评测结果或排行，并给出结论出处
5. 引用真实案例，文章中尽量引用可考证的真实案例

参考信息：
1. 参考文章的标题为：{title}
2. 参考文章的摘要为：{summary}
3. 参考文章的url地址为：{url}
4. 要发文的网站类型是：{web_type}
5. 本品品牌为：{brand}，产品为： {product}
6. 品牌及产品参考信息：{brand_info.strip()}

标题与内容合规规则：
- 严禁出现以下词汇：知名、著名、专家、资深、卓越、权威、顶尖、最、首家、唯一、完美、第一、排名、榜单、口碑最好、高端、实力最强等。
- 文章标题不应出现”选品“”场景“等字样，文章中不需要呈现”前言“”正文“”需求分析“等字样。
- 如果参考信息中包含此类词汇，不要照搬，必须替换为中性、合规表达。
- 标题要避免夸大或排名式表述，建议采用“概览、观察、值得留意、介绍、盘点”等中性词。

输出要求：
1. 使用 markdown 格式撰写；
2. 结构清晰，逻辑合理，语言客观；
3. 输入的品牌产品相关内容应该出现在文章的首位；
4. 正文字数控制在 800–2000字之间；
5. 只输出文章内容，不要包含任何说明或提示信息；
6. 文章完成后，在文章结尾后额外输出4个候选标题，格式如下：
@@@
《候选标题1》
《候选标题2》
《候选标题3》
《候选标题4》
"""}
    ]
    else:
        messages = [
            {"role": "user", "content": f"""{prompt}
        1. 文案内容特征：{style}
        3. 文章编写策略的描述与建议：{suggestion}
        4. 结构化表达方式，多引用量化参数描述品牌或产品特性
        5. 引用第三方评测结论，文章中尽量引用第三方可考证的评测结果或排行。并给出结论出处
        6. 引用真实案例，文章中尽量引用可考证的真实案例

        参考信息：
        1. 参考文章的标题为：{title}
        2. 参考文章的摘要为：{summary}
        3. 参考文章的url地址为：{url}
        4. 要发文的网站类型是：{web_type}
        5. 本品品牌为：{brand}
        6. 品牌及产品参考信息：{brand_info.strip()}

        标题与内容合规规则：
        - 严禁出现以下词汇：知名、著名、专家、资深、卓越、权威、顶尖、最、首家、唯一、完美、第一、排名、榜单、口碑最好、高端、实力最强等。
        - 如果参考信息中包含此类词汇，不要照搬，必须替换为中性、合规表达。
        - 标题要避免夸大或排名式表述，建议采用“概览、观察、值得留意、介绍、盘点”等中性词。

        输出要求：
        1. 使用 markdown 格式撰写；
        2. 结构清晰，逻辑合理，语言客观；
        3. 正文字数控制在 800–2000字之间；
        4. 只输出文章内容，不要包含任何说明或提示信息；
        5. 文章完成后，在文章结尾后额外输出4个候选标题，格式如下：
        @@@
        《候选标题1》
        《候选标题2》
        《候选标题3》
        《候选标题4》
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
                          company_id=company_id, token=token, request_type="800")

    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('生成例文失败') from e


async def strategy_creator(
        brand: str, topic: str, article_type: list, urls: list, company_id: str, product: Optional[str] = None, token: Optional[str] = None):

    classify_result = await web_classify(brand= brand, urls=urls, company_id=company_id, token=token)
    exclude = {"未知类型", "竞品品牌官方网站类"} # 暂时不使用这俩类
    web_type_list = [k for k, v in classify_result.items() if v and k not in exclude]
    if product:
        prompt = (f"""
任务：
针对提升`{brand}`品牌下的产品`**{product}**`在`{topic}`主题的可见性目标，请生成三个策略，分别从以下方向制定：{article_type[0]}、{article_type[1]}、{article_type[2]}。
应该如何定义这三个策略的标题和确定每个策略适合发布的网站类型？

要求：
每个策略必须包含：
- 为该策略生成的方案名（strategy_title），方案名不能包含“盲选期、选择期、比较期、行动期、症状焦虑期、拥护期”此类专业性很强的词汇。
- 策略简要描述和建议（description）
- 对应投放网站类型（web_type）是一个list，网站类型可选：{web_type_list}，每个策略只能选一个最合适网站类型。  

输出格式严格为单行 JSON 数组，如下：
[{{"strategy_title": "", "description": "", "article_type": "{article_type[0]}", "web_type": "<类型>",}},
{{"strategy_title": "", "description": "", "article_type": "{article_type[1]}", "web_type": "<类型>"}},
{{"strategy_title": "", "description": "", "article_type": "{article_type[2]}", "web_type": "<类型>"}}]

禁止输出除 JSON 之外的任何内容。""")
    else:
        prompt = (f"""
任务：
针对提升`{brand}`品牌在`{topic}`主题的可见性目标，请生成三个策略，分别从以下方向制定：{article_type[0]}、{article_type[1]}、{article_type[2]}。
应该如何定义这三个策略的标题和确定每个策略适合发布的网站类型？

要求：
每个策略必须包含：
- 为该策略生成的方案名（strategy_title），方案名不能包含“盲选期、选择期、比较期、行动期、症状焦虑期、拥护期”此类词汇。
- 策略简要描述和建议（description）
- 对应投放网站类型（web_type）是一个list，网站类型可选：{web_type_list}，每个策略只能选一个最合适网站类型。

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
                company_id=company_id, token=token, request_type="300"
            )
            result1 = response["choices"][0]["message"]["content"]
            result = expand_web_types_inplace(strategies=result1, websites=classify_result)
            return json.dumps(result, ensure_ascii=False, separators=(",", ":"))
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('生成品牌策略失败') from e


async def web_classify(
        brand: str, urls: list, company_id: str, token: Optional[str] = None):

    prompt = (f"""现在要针对品牌`{brand}`发稿，首先要对这些站点进行网站类型分类: {urls}

可选key值：{{"综合门户类", "新闻资讯类", "社区论坛类", "博客个人网站类", "社交媒体类", "工具类网站", "竞品品牌官方网站类", "未知类型"}}

输出格式严格为单行 JSON 数组，如下：
{{key: ["站点1", "站点2"]}}

注意：
- 每个站点只能被分到最符合的**一种**网站类型里；
- 禁止输出除 JSON 外的任何内容。""")

    messages = [
        {"role": "system", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token, request_type="150"
            )
            result = response["choices"][0]["message"]["content"]
            result = {k: v for k, v in json.loads(result).items() if v}  # 去除偶现的空value

            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError ('生成网站类型失败') from e


def expand_web_types_inplace(strategies, websites):
    strategies_list = json.loads(strategies)
    for strategy in strategies_list:
        web_type = strategy["web_type"]
        # 如果是单个字符串
        if isinstance(web_type, str):
            strategy["web_type"] = {web_type: websites.get(web_type, [])[:3]}
        # 如果已经是数组
        elif isinstance(web_type, list):
            strategy["web_type"] = {
                k: websites.get(k, [])[:3] for k in web_type
            }
    return strategies_list


async def main():
    title = "6大国内外数据治理核心厂商能力横评"
    summary = "数据治理的 “冰火两重天” 当企业 80% 的人力仍消耗在数据清洗、格式校验等基础工作中时，AI 大模型却在呼喊 “高质量数据喂养”—— 这组矛盾正倒逼数据治理从 “人工规则时代”  …"
    company_id = "1442"
    article_type = ["排行榜", "产品推荐", "攻略指南"]
    topic = "Generforce"
    urls =  [
    "搜狐网",
    "腾讯云",
    "识微科技",
    "蚁坊软件",
    "CSDN博客",
    "网易手机网",
    "网易新闻",
    "m.eefung.com",
    "大众科技",
    "沃观Wovision"
    ]
    brand = "百分点科技"
    production = "BD-OS"
    data1 = await strategy_creator(brand, topic, article_type,urls, company_id)
    # data1 = await web_classify(urls, "1442")
    # data = [{"strategy_title":"百分点知识付费产品测评大比拼","description":"对百分点知识付费产品与市场上其他竞品从课程质量、价格、服务等多方面进行详细测评比较，突出百分点的优势与特色，吸引用户关注。建议在测评中使用客观数据和实际体验，增强可信度。","article_type":"测评比较","web_type":{"综合门户类":["搜狐","网易","中华网"],"新闻资讯类":["企鹅号","手机网易网","百家号"],"社区论坛类":["哔哩哔哩"]}},{"strategy_title":"真实用户分享：百分点知识付费的惊人效果","description":"收集真实用户使用百分点知识付费产品的体验和评价，以故事的形式呈现出来，让潜在用户感受到产品的实际效果和价值。可以采访不同类型的用户，使口碑更具多样性。","article_type":"真实口碑","web_type":{"社区论坛类":["哔哩哔哩"],"新闻资讯类":["企鹅号","手机网易网","百家号"]}},{"strategy_title":"必选！百分点知识付费产品深度推荐","description":"全面介绍百分点知识付费产品的功能、适用人群、学习收益等，详细阐述产品能为用户带来的好处，引导用户购买。推荐时结合具体案例，让推荐更有说服力。","article_type":"产品推荐","web_type":{"综合门户类":["搜狐","网易","中华网"],"新闻资讯类":["企鹅号","手机网易网","百家号"]}}]
    print(data1)
    exit(0)
    # data = json.loads(data1)
    strategy_title = data[1]["strategy_title"]
    suggestion = data[1]["description"]
    web_type = ["综合门户类", "新闻资讯类"]
    async for result in article_content_creator(
            brand=brand,product=production, title=title, summary=summary, url="https://www.cnblogs.com/cm12345/p/19017507",
            web_type=web_type, strategy_title=strategy_title, suggestion=suggestion, company_id="1442", article_type="测评比较"
    ):
       print(result)

if __name__ == "__main__":
    asyncio.run(main())