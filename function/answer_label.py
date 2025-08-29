# geo项目：对大模型的回答内容进行信息提取和打标-主服务

import asyncio
import json
import re
from typing import Any
import time

from config.client import ModelClient
from utils.name_standardization import name_standard_local
from utils.normalize_all import normalize_tags, extract_brand
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens
from function.text_sentiment import reason_2_tags, reason_sent


class TextLabeler:
    """答案文本打标"""
    MODEL_NAME = "doubao-1.5-pro"

    def __init__(self):
        self.client = ModelClient()
        self.prompts = load_prompts("label")

    async def text_label(self, label_type, text: str,  company_id, token = None) -> dict[Any, Any] | list | str:
        """根据预设标签对文本进行打标"""
        prompt = self.prompts.get(label_type)
        text = re.sub(r"\[.*?\]", "", text)  # 清洗掉答案文本中的[...]内容
        messages = [
            # {"role": "system", "content": prompt + " no_think"},  # 调用qwen3接口    使用这行。
            {"role": "system", "content": prompt},
            {"role": "user", "content": text}
        ]

        try:
            response = await self.client.call_model(self.MODEL_NAME, messages, temperature=0.3)
        except Exception as e:
            return f"{text}, 调用模型失败: {e}"

        try:
            if "choices" in response and response["choices"]:
                record_tokens(
                    task_type=41, task_id=response["id"],
                    created=response["created"], model=response["model"], usage=response["usage"],
                    company_id=company_id, token=token
                )
                result = response["choices"][0]["message"]["content"]
                # result = re.sub(r'<think>.*?</think>', '', result, flags=re.DOTALL).strip() ## 调用qwen3接口时要注意清除think标签
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    raise ValueError("返回内容不是合法的 JSON 格式")

                # 校验字段合法性
                if not isinstance(result, list):
                    raise ValueError("JSON 须为列表类型")

                result = merge_results(result)
                for item in result:
                    print(time.time())
                    orig_brand = "" if "未提及" in item.get("brand") else item.get("brand", "")
                    orig_model = "" if "未提及" in item.get("model") else item.get("model", "")
                    # 名字归一处理
                    temp_brand_result = await name_standard_local(brand=orig_brand, production=orig_model)
                    temp_tags_result = await reason_2_tags(item['reason'], company_id, token)
                    if '@@负' in temp_tags_result:
                        temp_reason_sent_result = 1
                    else:
                        temp_reason_sent_result =  await reason_sent(item['reason'], company_id, token) # 提及理由情感分类

                    item.update({
                        "original_brand": orig_brand,
                        "original_model": orig_model,
                        "brand": temp_brand_result["final_brand"],
                        "model": temp_brand_result["final_product"],
                        "is_standard_brand": temp_brand_result.get("is_standard_brand", False),
                        "is_standard_product": temp_brand_result.get("is_standard_product", False),
                        "tags": json.loads(temp_tags_result),
                        "sent": temp_reason_sent_result
                    })

                if label_type == "telephone":
                    for item in result:
                        if "tags" in item and isinstance(item["tags"], list):
                            item["tags"] = normalize_tags(item["tags"])
                else:
                    for item in result:
                        item["brand"] = extract_brand(item["brand"], brand_type="default")

                return result
            else:
                return {}
        except Exception as e:
            raise RuntimeError("数据打标失败。") from e


def merge_results(results):
    merged = {}
    for item in results:
        key = (item["brand"], item["model"])
        if key not in merged:
            merged[key] = {
                "brand": item["brand"],
                "model": item["model"],
                "reason": [item["reason"]]
            }
        else:
            merged[key]["reason"].append(item["reason"])

    # 拼接 reason
    final_results = []
    for v in merged.values():
        v["reason"] = "；".join(v["reason"])
        final_results.append(v)

    return final_results


async def main():
    searcher = TextLabeler()
    company_id = "1442"
    text = "支持多场景聚合支付的企业众多，它们通过提供集成多种支付方式的服务，帮助商家简化收款流程，提升顾客的支付体验。以下是一些在行业内较为知名的聚合支付企业：\n\n1. **汇收钱科技股份有限公司**：汇收钱不仅为商户们提供了强大的聚合支付产品，还围绕聚合支付提供智慧解决方案和增值服务，满足客户全场景解决方案的需求[引用：https://m.sohu.com/a/607715443_120099889/?pvid=000115_3w_a]。其产品设备涵盖了银联支付、云闪付支付、微信支付、支付宝支付等多种传统支付产品，并结合了科技创新如语音播报招财猫等支付设备。\n\n2. **武汉利楚商务服务有限公司（扫呗）**：作为聚合支付领域的龙头企业之一，利楚商服深耕支付赛道超过十年，已经成长为拥有丰富经验和雄厚技术研发能力的公司，在聚合支付五大产品体系的基础上，开发了创新增值业务，迅速获得了广大商户的认可与青睐[引用：https://zhuanlan.zhihu.com/p/507338340]。\n\n3. **上海收钱吧互联网科技股份有限公司**：收钱吧是中国领先的数字化门店综合服务商，服务网络覆盖全国660个城市，服务于400万线下实体商家，提供包括“收钱吧扫码王”在内的全场景智能收款设备，并开创了中国移动支付市场的“一站式收款”时代[引用：https://zhuanlan.zhihu.com/p/507338340]。\n\n4. **杭州首展科技有限公司（付呗）**：付呗是为商家打造的移动支付应用客户端，除了基础的支付功能外，还包括会员营销、财务管理、卡券核销和金融服务等功能，致力于为商家提供合理的移动支付解决方案[引用：https://zhuanlan.zhihu.com/p/507338340]。\n\n5. **深圳盒子信息科技有限公司（好哒）**：好哒是盒子科技旗下的商家收款平台，提供慧Pos、扫码通、语音王等一系列智慧收款产品，专注于提高商家的管店效率和服务质量[引用：https://zhuanlan.zhihu.com/p/620834950]。\n\n6. **Ping++**：Ping++支持微信、支付宝、银行卡等支付方式，能够为企业提供定制化的在线支付解决方案，特别适合需要跨境支付或处理复杂支付场景的企业[引用：https://m.toutiao.com/article/7128786698607084043/?wid=1659861429769]。\n\n7. **合利宝及其小利掌柜品牌**：合利宝推出的“小利掌柜”聚合支付品牌，旨在构建“支付+SaaS”的全链路服务生态，深度覆盖零售、餐饮、教育、文旅等多个行业，帮助企业实现一站式数字化转型[引用：https://k.sina.cn/article_2109032275_7db54753001017vyk.html]。\n\n8. **广力云**：广力云以其极简申请流程和全场景覆盖而闻名，支持包括微信、支付宝、信用卡、花呗、云闪付等在内的十多种支付方式，适用于小微商户和大型连锁品牌[引用：https://m.sohu.com/a/902652399_100181265/?pvid=000115_3w_a]。\n\n9. **其他知名聚合支付平台**：还有诸如富掌柜、星POS、乐惠、美团等，这些平台也都在各自的领域内提供了丰富的聚合支付服务，帮助商家降低接入成本，提高运营效率[引用：https://zhuanlan.zhihu.com/p/620834950]。\n\n综上所述，随着聚合支付行业的快速发展，市场上出现了许多专业的聚合支付服务商，它们通过技术创新和服务优化，不断推动着支付行业的进步和发展。无论是大型连锁品牌还是小型个体经营者，都可以找到适合自己需求的聚合支付解决方案。选择合适的聚合支付平台时，商家应考虑费率透明度、服务稳定性、售后响应速度等因素，以确保资金安全并提高运营效率。此外，随着央行对“一机一码”政策的推进，聚合收款码逐渐成为小微商户的主流收银工具，这进一步促进了聚合支付市场的发展[引用：https://m.sohu.com/a/902652399_100181265/?pvid=000115_3w_a]。"
    result = await searcher.text_label("default", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())