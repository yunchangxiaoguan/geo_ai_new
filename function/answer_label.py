# geo：对大模型的回答内容进行信息提取和打标-主服务
import asyncio
import json
import re
from typing import Any
from json_repair import repair_json


from jinja2 import Template

from utils.logger import AppLogger
from config.client import ModelClient
from utils.name_standardization import name_standard_local
from utils.normalize_all import fill_brand_base_model
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens
from function.text_sentiment import reason_2_tags, reason_sent


logger = AppLogger("answer_label")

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
            self, brand: str, product: str | None, label_type: str, text: str, company_id, brand_id, token=None
    ) -> dict[Any, Any] | list | str:
        """根据预设标签对文本进行打标"""
        text = re.sub(r'\[\s*引用[^]]*]', '', text, flags=re.IGNORECASE).strip()  # 清洗掉答案文本中的[...]内容
        prompt_template = self.prompts.get("default")
        prompt = render_prompt(prompt_template, variables={"brand": brand, "product": product, "text": text})
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"给定文本：\n{text}"},
        ]
        try:
            response = await self.client.call_model(self.MODEL_NAME, messages, temperature=0.3)
        except Exception as e:
            logger.error(f"调用模型失败，错误：{e}")
            raise RuntimeError(f"调用模型失败: {e}")

        if "choices" not in response and response["choices"]:
            logger.error(f"接口返回不包含choices，格式错误：response={response}")
            raise RuntimeError(f"接口返回格式错误！")

        try:
            record_tokens(
                    task_type=41, task_id=response["id"],
                    created=response["created"], model=response["model"], usage=response["usage"],
                    company_id=company_id, token=token, request_type= "220"
                )
            original_result = response["choices"][0]["message"]["content"]
            cleaned_result = extract_json_array(original_result)
            merged_result = merge_results_and_add_rank(cleaned_result)

            if not merged_result:
                logger.info(f"未提取出有效结果，输入内容为：brand: {brand}, product: {product}, text: {text}")
                return {
                    "brand": "",
                    "model": "",
                    "reason": "",
                    "original_brand": "",
                    "original_model": "",
                    "is_standard_brand": 0,
                    "is_standard_product": 0,
                    "tags": [],
                    "sent": "",
                    "brand_rank": "" # 新增品牌rank字段
                }

            filled_result = fill_brand_base_model(merged_result)  # 根据产品填充品牌
            async def process_single_item(item):
                brand = item.get("brand", "")
                model = item.get("model", "")
                reason = item.get("reason", "")
                brand_rank = item.get("brand_rank", "")

                orig_brand = "" if ("未提及" in brand or "未明确" in brand or "无提及" in brand
                                    or "无明确" in brand or brand == "无") else brand
                orig_model = "" if ("未提及" in model or "未明确" in model or "无提及" in model
                                    or "无明确" in model or model == "无") else model
                # if ("未提及" in reason or "未明确" in reason or "无提及" in reason or "无明确" in reason
                #         or re.search(r"未.*描述", reason) or reason == "无"):
                #     orig_brand = ""
                #     orig_model = ""

                # 如果品牌与型号都为空
                if not orig_brand and not orig_model:
                    logger.info(f"本条原始品牌产品名均为空，输入内容为：brand: {brand}, product: {product}, reason: {reason}")
                    return None

                # 第一步：品牌与产品名字归一
                temp_brand_result = await name_standard_local(
                    brand=orig_brand,
                    production=orig_model,
                    brand_code=int(brand_id),
                    if_store=True,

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
                    "sent": temp_reason_sent_result,
                    "brand_rank": brand_rank
                })
                return item

            # 并发执行所有 item 处理
            tasks = [asyncio.create_task(process_single_item(item)) for item in filled_result]
            result = await asyncio.gather(*tasks)

            # 过滤掉 None 的项
            result = [r for r in result if r is not None]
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
                    "sent": "",
                    "brand_rank": ""
                }
            logger.info(f"本条提取完成，input：brand: \"{brand}\", product: \"{product}\", text: \"{repr(text)}\", "
                        f"\noutput：{result}")
            return result

        except Exception as e:
            raise RuntimeError("数据打标失败。") from e


def merge_results_and_add_rank(results):
    merged = {}
    if isinstance(results, str):
        results = json.loads(results)

    for item in results:
        brand = item.get("brand", "")
        product = item.get("product", "")
        content = item.get("content", "")
        key = (brand, product)
        merged.setdefault(key, {"brand": brand, "model": product, "reason": []})
        merged[key]["reason"].append(content)

    # 合并后的结果转为列表，并拼接reason
    merged_results = []
    for v in merged.values():
        v["reason"] = "；".join(v["reason"])
        merged_results.append(v)

    # 增加品牌排排名
    brand_rank = {}
    current_rank = 1
    ranked_results = []

    for item in merged_results:
        brand = item.get("brand", "")
        if brand not in brand_rank:
            brand_rank[brand] = current_rank
            current_rank += 1
        item["brand_rank"] = brand_rank[brand]
        ranked_results.append(item)
    return ranked_results


def extract_json_array(text: str):
    match = re.search(r"\[.*]", text, re.S)
    if not match:
        return []
    try:
        json_str = repair_json(match.group(0))
        result = [item for item in json.loads(json_str) if item.get("content")]
        return result
    except RuntimeError as e:
        raise RuntimeError("JSON解析失败") from e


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