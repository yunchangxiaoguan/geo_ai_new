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

{{"餐饮":"提供多元化的餐饮服务与运营","酒店住宿":"提供包括连锁及高端酒店在内的住宿服务","潮流玩具":"涵盖各类潮流玩偶、手办及创意玩具","传媒":"包括面向企业的营销服务与传统媒体内容制作","家居":"提供家居产品、家具、家装服务和家电研发生产","自媒体":"以个人或团队为核心运营的内容创作与社交平台，直播间等","服装饰品":"涵盖服装、鞋履、箱包及配饰等全品类商品","消费电子":"包括个人与家庭使用的电子设备及智能终端","物流运输":"提供综合物流、货运及供应链解决方案","汽车":"涵盖整车制造、零部件及智能驾驶技术","教育培训":"提供包括K12、职业教育等在内的教育服务","金融机构":"涵盖银行、保险、证券、基金等传统金融服务","互联网金融":"专注于在线支付、网络借贷等线上金融业务","美妆日化":"包括护肤品、化妆品及个人日常护理用品","母婴":"专注于母婴群体的食品、用品及护理产品","食品饮料":"涵盖各类包装食品、饮料及调味品","医疗服务":"提供医院诊疗、医美、体检等健康服务","医药制造":"从事药品、医疗器械的研发与生产","文旅产业":"包括旅游景区运营及文化旅行服务","法律咨询":"提供法律诉讼、咨询等专业法律服务","公益":"推动慈善、救灾等社会公益事业","硬件":"涵盖芯片、工业设备及电子元器件制造","IT服务":"提供软件开发、技术集成与企业级服务","互联网":"涵盖电商、社交、出行等多种线上平台业务","游戏":"包括手机游戏、客户端游戏等互动娱乐产品","工业制造":"从事钢铁、化工等重工业领域生产","宠物食品/用品":"宠物食品、用品等消费品的研发与销售","宠物服务":"提供宠物医疗、美容、寄养及训练等综合性服务"}}
key是行业名，value是行业解释。

输出：
1. 你只能输出与品牌最符合的key值，只能选择一个key值；
2. 如果认识该品牌，但没有符合的行业类型，则可以输出为"其他"；
3. 如果不认识该品牌，需要更多资料，则输出为"more"；
4. 除了key值、“more”、“其他”，禁止输出其他多余内容。""")

    messages = [
        {"role": "system", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-1.5-pro", messages, temperature=0.1, max_tokens=100)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["usage"],
                company_id=company_id, token=token, request_type="500"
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

{{"餐饮":"提供多元化的餐饮服务与运营","酒店住宿":"提供包括连锁及高端酒店在内的住宿服务","潮流玩具":"涵盖各类潮流玩偶、手办及创意玩具","传媒":"包括面向企业的营销服务与传统媒体内容制作","家居":"提供家居产品、家具、家装服务和家电研发生产","自媒体":"以个人或团队为核心运营的内容创作与社交平台、直播间等","服装饰品":"涵盖服装、鞋履、箱包及配饰等全品类商品","消费电子":"包括个人与家庭使用的电子设备及智能终端","物流运输":"提供综合物流、货运及供应链解决方案","汽车":"涵盖整车制造、零部件及智能驾驶技术","教育培训":"提供包括K12、职业教育等在内的教育服务","金融机构":"涵盖银行、保险、证券、基金等传统金融服务","互联网金融":"专注于在线支付、网络借贷等线上金融业务","美妆日化":"包括护肤品、化妆品及个人日常护理用品","母婴":"专注于母婴群体的食品、用品及护理产品","食品饮料":"涵盖各类包装食品、饮料及调味品","医疗服务":"提供医院诊疗、医美、体检等健康服务","医药制造":"从事药品、医疗器械的研发与生产","文旅产业":"包括旅游景区运营及文化旅行服务","法律咨询":"提供法律诉讼、咨询等专业法律服务","公益":"推动慈善、救灾等社会公益事业","硬件":"涵盖芯片、工业设备及电子元器件制造","IT服务":"提供软件开发、技术集成与企业级服务","互联网":"涵盖电商、社交、出行等多种线上平台业务","游戏":"包括手机游戏、客户端游戏等互动娱乐产品","工业制造":"从事钢铁、化工等重工业领域生产","宠物食品/用品":"宠物食品、用品等消费品的研发与销售","宠物服务":"提供宠物医疗、美容、寄养及训练等综合性服务"}}
key是行业名，value是行业解释。

输出：
1. 你只能输出最符合的行业，且只能选择其中一个进行输出；
2. 禁止输出其他多余内容。"""
    messages = [
        {"role": "system", "content": prompt}
    ]
    try:
        response = await client.call_model("doubao-online", messages, temperature=0.1, max_tokens=50)
        if "choices" in response and response["choices"]:
            usage = {
                'prompt_tokens': response['bot_usage']['model_usage'][0]['prompt_tokens'],
                'total_tokens': response['bot_usage']['model_usage'][0]['total_tokens'],
                'completion_tokens': response['bot_usage']['model_usage'][0]['completion_tokens'],
            }
            record_tokens(
                task_type=40, task_id=response["id"],
                created=response["created"], model=response["model"],
                usage=usage, company_id=company_id, token=token, request_type="460"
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
    brand = "万益蓝"
    company_id = "1442"
    result = await industry_classify(brand, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())