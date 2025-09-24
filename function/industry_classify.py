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
["手机","电脑","酒店","文旅","餐饮","粮油","酒业","饮料饮品","保健食品","休闲零食","食品加工","公益","贸易","教育机构","教育平台","银行","保险","基金","证券","支付","金融贷","医美服务","体检机构","医院","医药","美妆护肤","日化个护","2B硬件","2B服务","2B软件","营销传媒","物流运输","商用车","乘用车","网约车","导航","数字阅读","播客","手游","社交软件","婚庆服务","潮流玩偶","儿童玩具","直播电商","厨卫电器","家居用品","咨询服务","母婴护理","法律服务","婴幼儿食品","信息技术","传统电商","相机","调味发酵品","外卖服务","医疗耗材","新零售","跨境电商"]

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
["手机","电脑","酒店","文旅","团餐","粮油","酒业","预包装饮料","保健食品","休闲零食","食品加工","公益","贸易","商学教育","K12教育","银行","保险","基金","证券","支付","金融贷","医美服务","体检机构","医院","医药","美妆护肤","日化个护","2B硬件","2B软件","营销传媒","物流运输","商用车","乘用车","网约车","导航","数字阅读","播客","游戏","社交软件","婚庆服务","潮流玩偶","直播电商","厨房电器","家居","咨询服务","母婴护理","法律服务","奶粉辅食","信息技术","传统电商","相机","调味发酵品","外卖服务","医疗耗材","新零售","跨境电商","鞋服","箱包","正餐","快餐","现制饮品","烘焙","兴趣教育","白色电器","黑色电器","小家电","清洁电器","家装","家纺","二手交易","乳品","成人教育","传统媒体","汽车零部件","智能驾驶"]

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