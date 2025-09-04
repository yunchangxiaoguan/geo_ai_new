# geo项目：对大模型的回答内容进行信息提取和打标-主服务

import asyncio
import json
import re
from typing import Any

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
                    orig_brand = "" if "未提及" in item.get("brand") else item.get("brand", "")
                    orig_model = "" if "未提及" in item.get("model") else item.get("model", "")
                    # 名字归一处理
                    temp_brand_result = await name_standard_local(brand=orig_brand, production=orig_model)
                    temp_tags_result = await reason_2_tags(temp_brand_result.get("final_brand", ""),
                                                           temp_brand_result.get("final_product", ""),
                                                           item['reason'], company_id, token)
                    # if '@@负' in temp_tags_result:
                    #     temp_reason_sent_result = 2
                    # else:
                    #     temp_reason_sent_result =  await reason_sent(item['reason'], company_id, token) # 提及理由情感分类
                    temp_reason_sent_result = await reason_sent(temp_brand_result.get("final_brand", ""),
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
    text = "优先选择 “旗舰 / 电竞向机型 + 大电池 + 强散热 + 高刷直屏”，重度玩家建议上游戏手机；预算有限或想要兼顾日用拍照，可选全能旗舰或性价比电竞机型。 \n  \n 核心选购要点 \n  \n 性能与稳定性：骁龙 8 Gen3/8 Gen3 领先版 / 8 至尊版，搭配 LPDDR5X/5T+UFS4.0，确保长时间高负载不降频。 \n 屏幕：优先 1.5K/2K+120–144Hz 高刷、低触控延迟、高频 PWM / 类 DC 调光的直屏，观感与操作更稳。 \n 散热与续航：大面积 VC + 石墨烯等立体散热，配合 5800–7050mAh 电池与 100–120W 快充，保证持久满帧。 \n 网络与外设：Wi‑Fi 7 / 增强天线、侧边充电口、物理肩键 / 触控肩键，外设生态更友好。 \n  \n  \n 按需求直给清单 \n 需求推荐机型关键配置适合人群极致电竞、续航优先红魔 10 Pro+骁龙 8 至尊版；1.5K 144Hz；7050mAh+120W；强散热重度《原神》《崩坏：星穹铁道》玩家全能旗舰、手感均衡iQOO 13骁龙 8 至尊版；2K 144Hz；6150mAh+120W想要游戏稳又兼顾拍照 / 日用性价比电竞一加 Ace 5 Pro骁龙 8 至尊版；1.5K 120Hz；6100mAh+100W；Wi‑Fi 7 芯片预算有限但要高帧长时稳游戏手机生态ROG 9 Pro AI骁龙 8 至尊版；高刷电竞屏；5800mAh+65W；肩键 / 侧边充需要肩键 / 外设与系统定制想要更大电池真我 GT7 Pro 竞速版骁龙 8 至尊版；1.5K 120Hz；6500mAh+120W续航焦虑重、长时间对战 \n  \n 实用设置建议 \n  \n 画质 / 帧率策略：优先开高帧与抗锯齿，必要时降一档分辨率换更稳帧。 \n 散热与续航：使用散热背夹，避免边充边玩；开启高性能模式与高刷新率。 \n 网络优化：优先 Wi‑Fi 7/6E，或高品质 5G，关闭不必要的后台。 \n  \n  \n 告诉我你的预算、常玩游戏类型（如原神、吃鸡、MOBA）、是否看重肩键 / 拍照 / 手感，我可给出更精确的 1–2 款推荐与存储版本建议。🎮 \n 6 篇资料"
    result = await searcher.text_label("default", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())