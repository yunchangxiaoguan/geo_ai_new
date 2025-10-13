# geo项目：对大模型的回答内容进行信息提取和打标-主服务

import asyncio
import json
import re
from json import JSONDecodeError
from typing import Any

from jinja2 import Template

from config.client import ModelClient
from utils.name_standardization import name_standard_local
from utils.normalize_all import normalize_tags, extract_brand, fill_brand_huirui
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
            self, brand: str, product: str | None, label_type: str, text: str,  company_id, token = None
    ) -> dict[Any, Any] | list | str:
        """根据预设标签对文本进行打标"""
        text = re.sub(r'\[\s*引用[^]]*]', '', text, flags=re.IGNORECASE).strip()  # 清洗掉答案文本中的[...]内容
        prompt_template = self.prompts.get("default")
        prompt = render_prompt(prompt_template, variables={"brand": brand, "product": product, "text": text})

        messages = [
            # {"role": "system", "content": prompt + " no_think"},  # 调用qwen3接口    使用这行。
            {"role": "system", "content": prompt},
            # {"role": "user", "content": f"回答文本：{text}"}
        ]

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
                print(result)
                result = await extract_json_array(result)
                # result = re.sub(r'<think>.*?</think>', '', result, flags=re.DOTALL).strip() ## 调用qwen3接口时要注意清除think标签
                # try:
                #     result = json.loads(result)
                # except json.JSONDecodeError:
                #     raise ValueError("返回内容不是合法的 JSON 格式")

                # 校验字段合法性
                if not isinstance(result, list):
                    raise ValueError("JSON 须为列表类型")

                result = merge_results(result)
                # 返回空值
                if not result:
                    result = {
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
                    return result

                result = fill_brand_huirui(result) # 辉瑞品牌特供
                for item in result:
                    brand = item.get("brand", "")
                    model = item.get("model", "")

                    # 品牌和型号判断
                    if ("未提及" in brand) or ("未明确" in brand) or (brand == "无"):
                        orig_brand = ""
                    else:
                        orig_brand = brand

                    if ("未提及" in model) or ("未明确" in model) or (model == "无"):
                        orig_model = ""
                    else:
                        orig_model = model

                    # 如果品牌和型号都为空，则清空 reason
                    if orig_brand == "" and orig_model == "":
                        item["reason"] = ""
                        item.update({
                            "original_brand": "",
                            "original_model": "",
                            "brand": "",
                            "model": "",
                            "is_standard_brand": 0,
                            "is_standard_product": 0,
                            "tags": [],
                            "sent": ""
                        })
                        break
                    # 名字归一处理
                    temp_brand_result = await name_standard_local(
                        brand=orig_brand,
                        production=orig_model,
                        if_store=True
                    )

                    temp_tags_result = await reason_2_tags(
                        temp_brand_result.get("final_brand", ""),
                        temp_brand_result.get("final_product", ""),
                        item['reason'], company_id, token
                    )

                    temp_reason_sent_result = await reason_sent(
                        temp_brand_result.get("final_brand", ""),
                        temp_brand_result.get("final_product", ""),
                        item['reason'], company_id, token)  # 提及理由情感分类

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
        # 使用 brand + product 作为 key
        key = (item["brand"], item["product"])
        if key not in merged:
            merged[key] = {
                "brand": item["brand"],
                "model": item["product"],   # product 改为 model
                "reason": [item["content"]] # content 改为 reason
            }
        else:
            merged[key]["reason"].append(item["content"])

    # 拼接 reason
    final_results = []
    for v in merged.values():
        v["reason"] = "；".join(v["reason"])
        final_results.append(v)

    return final_results


async def extract_json_array(text: str):
    match = re.search(r"\[.*]", text, re.S)  # re.S 允许跨行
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
    result = await searcher.text_label(brand, product,"999", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())