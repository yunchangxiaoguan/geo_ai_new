# geo项目：对大模型的回答内容进行信息提取和打标

import asyncio
import json
from typing import Any

from config.client import ModelClient
from utils.name_standardization import name_stand_from_ol
from utils.normalize_tags import normalize_tags, extract_brand
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens


class TextLabeler:
    """文本打标"""
    MODEL_NAME = "doubao-1.5-pro"

    def __init__(self):
        self.client = ModelClient()
        self.prompts = load_prompts("label")

    async def text_label(self, label_type, text: str,  company_id, token = None) -> dict[Any, Any] | list | str:
        """根据预设标签对文本进行打标"""
        prompt = self.prompts.get(label_type)
        messages = [
            # {"role": "system", "content": prompt + " no_think"},  ## 调用qwen3接口    使用这行。
            {"role": "system", "content": prompt},
            {"role": "user", "content": text}
        ]

        try:
            response = await self.client.call_model(self.MODEL_NAME, messages, temperature=0.6)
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
                # 品牌/产品名归一化
                # for item in result:
                #     temp_result = await name_stand_from_ol(item["brand"], item["model"])
                #     item["brand"] = temp_result['final_brand']
                #     item["model"] = temp_result['final_product']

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


async def main():
    searcher = TextLabeler()
    company_id = "1442"
    text = "代理销售保险公司的列表非常广泛，包括了各类人寿保险公司、财产保险公司、健康保险公司等。这些公司通常会通过保险代理机构或个人代理人来推广和销售它们的产品。以下是一些在中国市场上较为知名的保险公司，它们的产品常常通过代理渠道进行销售：\n\n1. 中国人寿保险股份有限公司\n2. 中国平安人寿保险股份有限公司\n3. 中国太平洋人寿保险股份有限公司\n4. 泰康人寿保险股份有限公司\n5. 新华人寿保险股份有限公司\n6. 太平人寿保险有限公司\n7. 中华联合财产保险股份有限公司\n8. 中国人民财产保险股份有限公司\n9. 中国太平洋财产保险股份有限公司\n10. 安邦财产保险股份有限公司\n\n此外，还有一些专门从事保险代理业务的公司，如泛华保险服务集团、大童保险销售服务有限公司、明亚保险经纪有限公司等，它们不仅代理上述大型保险公司的产品，还可能代理其他中小保险公司的产品。\n\n值得注意的是，保险代理公司和保险经纪公司在法律地位和服务方式上有所不同。保险代理公司代表保险公司的利益，而保险经纪公司则是站在客户的立场，帮助客户挑选合适的保险产品。同时，一些银行和金融机构也会提供保险产品的代理销售服务，比如中国工商银行、中国建设银行等。\n\n由于市场情况不断变化，具体的代理销售保险公司名单可能会有所变动，并且不同的代理机构所合作的保险公司也可能不同。因此，如果你想要了解最新的代理销售保险公司信息，建议直接咨询相关的保险代理公司或查阅最新的行业报告。"
    result = await searcher.text_label("default", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())