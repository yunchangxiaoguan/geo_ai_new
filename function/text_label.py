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
                for item in result:
                    temp_result = await name_stand_from_ol(item["brand"], item["model"])
                    item["brand"] = temp_result['final_brand']
                    item["model"] = temp_result['final_product']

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
    text = "1. 华为P60Pro，拍照强，性价比高，很好用；2. samsung s24 ultra, 理由：外观好看，拍照行业第一，省电"
    result = await searcher.text_label("default", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())