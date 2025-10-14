# geo：对大模型的回答内容进行信息提取和打标-主服务
import asyncio
import json
import re
from json import JSONDecodeError
from typing import Any

from jinja2 import Template

from config.client import ModelClient
from utils.name_standardization import name_standard_local
from utils.normalize_all import normalize_tags, extract_brand, fill_brand_base_product
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens
from function.text_sentiment import reason_2_tags, reason_sent


def render_prompt(template_str: str, variables: dict) -> str:
    """模板渲染"""
    try:
        template = Template(template_str)
        return template.render(**variables)
    except Exception as e:
        raise ValueError(f"Prompt 渲染失败：{e}")


class TextLabeler:
    """答案文本打标"""
    MODEL_NAME = "doubao-1.5-pro"

    def __init__(self):
        self.client = ModelClient()
        self.prompts = load_prompts("label")

    async def text_label(
            self, brand: str, product: str | None, label_type: str, text: str, company_id, token=None
    ) -> dict[Any, Any] | list | str:
        """根据预设标签对文本进行打标"""
        text = re.sub(r'\[\s*引用[^]]*]', '', text, flags=re.IGNORECASE).strip()  # 清洗掉答案文本中的[...]内容
        prompt_template = self.prompts.get("default")
        prompt = render_prompt(prompt_template, variables={"brand": brand, "product": product, "text": text})

        messages = [{"role": "system", "content": prompt}]
        try:
            response = await self.client.call_model(self.MODEL_NAME, messages, temperature=0.3)
        except Exception as e:
            raise RuntimeError(f"调用模型失败: {e}")

        try:
            if "choices" in response and response["choices"]:
                record_tokens(
                    task_type=41, task_id=response["id"],
                    created=response["created"], model=response["model"], usage=response["usage"],
                    company_id=company_id, token=token
                )
                result = response["choices"][0]["message"]["content"]
                result = await extract_json_array(result)

                if not isinstance(result, list):
                    raise ValueError("JSON 须为列表类型")

                result = merge_results(result)
                if not result:
                    return {
                        "brand": "",
                        "model": "",
                        "reason": "",
                        "original_brand": "",
                        "original_model": "",
                        "is_standard_brand": 0,
                        "is_standard_product": 0,
                        "tags": [],
                        "sent": ""
                    }

                result = fill_brand_base_product(result)  # 辉瑞品牌特供

                async def process_single_item(item):
                    brand = item.get("brand", "")
                    model = item.get("model", "")

                    orig_brand = "" if ("未提及" in brand or "未明确" in brand or "无提及" in brand
                                        or "无明确" in brand or brand == "无") else brand
                    orig_model = "" if ("未提及" in model or "未明确" in model or "无提及" in model
                                        or "无明确" in model or model == "无") else model

                    # 如果品牌与型号都为空
                    if not orig_brand and not orig_model:
                        item.update({
                            "reason": "",
                            "original_brand": "",
                            "original_model": "",
                            "brand": "",
                            "model": "",
                            "is_standard_brand": 0,
                            "is_standard_product": 0,
                            "tags": [],
                            "sent": ""
                        })
                        return item

                    # 第一步：品牌与产品名字归一
                    temp_brand_result = await name_standard_local(
                        brand=orig_brand,
                        production=orig_model,
                        if_store=True
                    )

                    # 并发执行标签提取与情感分类
                    tags_task = asyncio.create_task(reason_2_tags(
                        temp_brand_result.get("final_brand", ""),
                        temp_brand_result.get("final_product", ""),
                        item["reason"], company_id, token
                    ))
                    sent_task = asyncio.create_task(reason_sent(
                        temp_brand_result.get("final_brand", ""),
                        temp_brand_result.get("final_product", ""),
                        item["reason"], company_id, token
                    ))

                    temp_tags_result, temp_reason_sent_result = await asyncio.gather(tags_task, sent_task)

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
                    return item

                # 并发执行所有 item 处理
                tasks = [asyncio.create_task(process_single_item(item)) for item in result]
                result = await asyncio.gather(*tasks)
                # ------------------------- 异步并发重构部分结束 -------------------------

                # 标签后处理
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
        key = (item["brand"], item["product"])
        if key not in merged:
            merged[key] = {
                "brand": item["brand"],
                "model": item["product"],
                "reason": [item["content"]]
            }
        else:
            merged[key]["reason"].append(item["content"])

    final_results = []
    for v in merged.values():
        v["reason"] = "；".join(v["reason"])
        final_results.append(v)
    return final_results


async def extract_json_array(text: str):
    match = re.search(r"\[.*]", text, re.S)
    if not match:
        return []
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        raise JSONDecodeError


async def main():
    searcher = TextLabeler()
    brand = "万益蓝"
    product = "早B晚S益生菌"
    company_id = "1442"
    text = "肠道菌群失衡可以通过多种方法解决，"
    result = await searcher.text_label(brand, product, "999", text, company_id)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())