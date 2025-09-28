# geo项目：对大模型的回答内容进行信息提取和打标-主服务

import asyncio
import json
import re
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
        prompt = render_prompt(prompt_template, variables={"brand": brand, "product": product})

        messages = [
            # {"role": "system", "content": prompt + " no_think"},  # 调用qwen3接口    使用这行。
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"回答文本：{text}"}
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
                # result = re.sub(r'<think>.*?</think>', '', result, flags=re.DOTALL).strip() ## 调用qwen3接口时要注意清除think标签
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    raise ValueError("返回内容不是合法的 JSON 格式")

                # 校验字段合法性
                if not isinstance(result, list):
                    raise ValueError("JSON 须为列表类型")

                result = merge_results(result)
                result = fill_brand_huirui(result) # 辉瑞品牌特供
                for item in result:
                    orig_brand = "" if "未提及" in item.get("brand") else item.get("brand", "")
                    orig_model = "" if "未提及" in item.get("model") else item.get("model", "")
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


async def main():
    searcher = TextLabeler()
    brand = "万益蓝"
    product = "早B晚S益生菌"
    company_id = "1442"
    text = "以下是综合多款热门益生菌的推荐分析，结合适用场景和产品特点供参考：\n\n### 1. **合生元婴儿双歧杆菌益生元（奶味）**\n   - **特点**：含双歧杆菌和益生元，主打肠胃呵护，适合婴幼儿及肠道敏感人群。20袋装售价188元，京东旗舰店有满减活动[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=3078926144999458294] 需注意奶味款不适合牛奶蛋白过敏或乳糖不耐受的宝宝[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=3078926144999458294]    - **优势**：大品牌口碑好，活菌存活率高，临床验证对乳糖不耐受改善明显[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261] \n\n### 2. **Life Space儿童益生菌粉（3-12岁）**\n   - **特点**：澳洲进口，100亿活菌/瓶，含多种菌株组合，适合儿童肠道调理。60g装售价228元，京东自营旗舰店有95折券[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261]    - **优势**：菌株温和，适配儿童肠道需求，便携包装方便服用[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261] [引用：http://haokan.baidu.com/v?pd=wisenatural&vid=3008380465264356018] \n\n### 3. **拜奥（BioGaia）罗伊氏乳杆菌滴剂**\n   - **特点**：瑞典进口滴剂，针对肠胀气和绞痛，0-3岁可用。10ml装售价598元，但性价比偏低[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=3078926144999458294] [引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=9239465581398398475]  - **优势**：罗伊氏乳杆菌对幽门螺旋杆菌和口臭问题有辅助效果[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=9239465581398398475] ### 4. **妈咪爱活性益生菌滴剂**\n   - **特点**：含M-16V菌株，每5滴约40亿活菌，适合婴幼儿。10ml装183元，京东自营提供7天价保[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261]    - **优势**：针对湿疹、过敏体质效果显著，临床反馈良好[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=9239465581398398475] \n\n### 5. **万益蓝（WONDERLAB）儿童益生菌小黄瓶**\n   - **特点**：礼盒装含90瓶，双歧杆菌配方，主打皮肤敏感调理。售价897元，适合长期调理[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261] [引用：http://haokan.baidu.com/v?pd=wisenatural&vid=11765174163098646838]    - **优势**：不添加致敏成分，明敏体质适用[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=11765174163098646838] ---\n\n### 选购建议：\n- **婴幼儿**：优先考虑合生元或拜奥滴剂，菌株温和且针对性强[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=3078926144999458294] [引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=9239465581398398475] - **儿童/成人**：Life Space或万益蓝的多元菌株组合更全面[引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261] [引用：http://haokan.baidu.com/v?pd=wisenatural&vid=3008380465264356018]  **性价比**：妈咪爱和合生元的基础款更实惠，且常有促销活动[引用：http://quanmin.baidu.com/sv?source=share-h5&pd=qm_share_search&vid=3078926144999458294] [引用：http://haokan.baidu.com/v?pd=wisenatural&vid=14347664311869405261] "
    result = await searcher.text_label(brand, product,"1", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())