# geo项目，对品牌进行行业分类

import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.normalize_all import map_industry

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def industry_classify(brand:str, company_id: str, token: Optional[str] = None):

    prompt = (f"""任务：
判断“{brand}”品牌所属的行业，从以下行业中选择：
["团餐供应","正餐火锅","快餐简餐","现制饮品","烘焙甜品","特色食品","潮流玩具","传统媒体","新媒体","营销传媒","家居","家装","家纺","直播电商","传统电商","新零售","跨境电商","二手交易","外卖服务","鞋服","箱包","厨房电器","白色电器","黑色电器","小家电","清洁电器","数码3C","物流运输","网约车","导航","汽车制造","汽车零部件","汽车智能化","商学教育","K12教育","兴趣教育","成人教育","银行","保险","证券基金","支付","消费金融","美妆护肤","日化个护","婴幼儿用品","婴幼儿食品","婴幼儿服饰","粮油调味","酒水饮料","乳品","保健食品","休闲零食","食品加工","医美保健","医疗健康服务","医院","医药制造","医疗耗材","旅游景点","旅游服务","酒店住宿","咨询服务","法律服务","公益服务","婚庆服务","宠物食品","宠物医疗","宠物用品","硬件","软件服务"]

输出：
1. 你只能输出最符合的行业，且只能选择一个进行输出；
2. 如果认识该品牌，但没有符合的行业类型，则可以输出为"其他"；
3. 如果不认识该品牌，需要更多资料，则输出为"more"；
4. 禁止输出其他多余内容。""")

    messages = [
        {"role": "system", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.3, max_tokens=5)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            if "more" in result:
                result = await industry_classify_ol(brand=brand, company_id=company_id, token=token)
            else:
                result = map_industry(result)
            return result
        else:
            logger.warning(f"response不正确，将返回其他")
            return "其他"
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('品牌行业分类失败') from e


async def industry_classify_ol(brand:str, company_id: str, token: Optional[str] = None):
    prompt = f"""查询品牌“{brand}”的主要产品、主营业务。然后根据这些信息判断所属行业，从以下行业中选择：
["团餐供应","正餐火锅","快餐简餐","现制饮品","烘焙甜品","特色食品","潮流玩具","传统媒体","新媒体","营销传媒","家居","家装","家纺","直播电商","传统电商","新零售","跨境电商","二手交易","外卖服务","鞋服","箱包","厨房电器","白色电器","黑色电器","小家电","清洁电器","数码3C","物流运输","网约车","导航","汽车制造","汽车零部件","汽车智能化","商学教育","K12教育","兴趣教育","成人教育","银行","保险","证券基金","支付","消费金融","美妆护肤","日化个护","婴幼儿用品","婴幼儿食品","婴幼儿服饰","粮油调味","酒水饮料","乳品","保健食品","休闲零食","食品加工","医美保健","医疗健康服务","医院","医药制造","医疗耗材","旅游景点","旅游服务","酒店住宿","咨询服务","法律服务","公益服务","婚庆服务","宠物食品","宠物医疗","宠物用品","硬件","软件服务"]

输出：
1. 你只能输出最符合的行业，且只能选择其中一个进行输出；
2. 禁止输出其他多余内容。"""
    messages = [
        {"role": "system", "content": prompt}
    ]
    try:
        response = await client.call_model("doubao-online", messages, temperature=0.3, max_tokens=50)
        if "choices" in response and response["choices"]:
            usage = {
                'prompt_tokens': response['bot_usage']['model_usage'][0]['prompt_tokens'],
                'total_tokens': response['bot_usage']['model_usage'][0]['total_tokens'],
                'completion_tokens': response['bot_usage']['model_usage'][0]['completion_tokens'],
            }
            record_tokens(
                task_type=40, task_id=response["id"],
                created=response["created"], model=response["model"],
                usage=usage, company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            result = map_industry(result)
            return result
        else:
            return "其他"
    except Exception as e:
        logger.warning(f"联网行业分类失败，错误: {e}")
        return "其他"


async def main():
    brand = "狮桥"
    company_id = "1442"
    result = await industry_classify(brand, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())