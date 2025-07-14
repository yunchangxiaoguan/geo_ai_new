import asyncio
import json
from typing import Any

from config.client import OpenAIClient
from utils.normalize_tags import normalize_tags
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens


class TextLabeler:
    """文本打标"""
    MODEL_NAME = "doubao-1.5-pro"

    def __init__(self):
        self.client = OpenAIClient()
        self.prompts = load_prompts("label")

    async def text_label(self, label_type, text: str) -> dict[Any, Any] | list | str:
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
                    created=response["created"], model=response["model"], usage=response["usage"]
                )
                result = response["choices"][0]["message"]["content"].strip()
                # result = re.sub(r'<think>.*?</think>', '', result, flags=re.DOTALL).strip() ## 调用qwen3接口时要注意清除think标签
                try:
                    result = json.loads(result)
                except json.JSONDecodeError:
                    raise ValueError("返回内容不是合法的 JSON 格式")

                # 校验字段合法性
                if not isinstance(result, list):
                    raise ValueError("JSON 须为列表类型")
                if label_type == "telephone":
                    for item in result:
                        if "tags" in item and isinstance(item["tags"], list):
                            item["tags"] = normalize_tags(item["tags"])
                return result
                # return json.dumps(result, ensure_ascii = False)
            else:
                return {}
        except Exception as e:
            raise RuntimeError("数据打标失败。") from e


async def main():
    searcher = TextLabeler()
    text = "根据你的需求，为你推荐以下几款手机：\n\nOPPO K12s [引用：https://www.oppo.com/cn/smartphones/series-k/k12s/?++++cate=102&++++rs=http%3A%2F%2Ffs.oppo.com%2F3%2Foppowww%2Fandroidrom%2F1107%2Fmsm_14041_ota_015_all.zip&++++sw_id=753&++++type=1] ：\n续航与充电：配备 7000mAh 大容量电池，支持 80W 超级闪充，半小时可回血 62%，还具备自研智慧充电引擎 5.0，有久充保护、智能降速充电等功能。满电状态可支持 49.4 小时通话、10.3 小时游戏等，续航能力强劲。\n屏幕：采用 6.67 英寸 120Hz 高亮护眼 OLED 直屏，分辨率为 2400x1080，全局亮度高达 1200nits，户外强光下也能清晰可见，且具备硬件级低蓝光，呵护用眼健康。\n性能：搭载第四代高通骁龙 6，采用台积电 4nm 工艺，性能提升的同时功耗降低，还支持至高 12GB + 512GB 超大内存，运行流畅。\n散热：拥有 5700mm² 超大越级 VC，能稳定散热，保持冷静输出。\n拍照：后置 5000 万超清主摄，具备 AI 图像助手，有废片拯救、AI 消除等功能，随手一拍皆出片。\n音效：配备立体声双扬声器，支持 300% 超级音量，但也可根据需求调节合适音量，不会一直是震天响的状态。\n\n\niQOO Z7x [引用：https://m.vivo.com.cn/vivo/iqooz7x/] ：\n续航与充电：内置 6000mAh 大电池，支持 80W 闪充，快至 34 分钟可回血 70%，一次充电可满足长达 18.8 小时看视频、44 局玩大型游戏等，续航有保障。\n屏幕：采用 6.64 英寸 120Hz 七重护眼竞速屏，100% 电影级 P3 色域，观感丝滑，还具备硬件级低蓝光、全局 DC 调光等七重护眼功能。\n性能：搭载高通骁龙 695，台积电 6nm 制程工艺，性能稳步提升，配合至高 8GB + 8GB 超大运存，运行较为流畅。\n散热：具备五重冰封液冷散热，有 6 颗温度传感器监控关键部位，CPU 可直降 10℃，有效控制发热。\n拍照：后置 5000 万像素防抖影像，EIS 电子防抖技术可减少抖动，无论明暗环境都能出色成片。\n\n\nvivo X Fold5 [引用：http://m.toutiao.com/group/7525223909440881204/?upstream_biz=doubao] ：\n续航与充电：内置 6000mAh 蓝海电池，采用第四代硅碳负极技术，能量密度高。支持 80W 有线闪充、40W 无线闪充及反向充电功能，30 分钟可以充入 66% 的电量，完全充满用时仅需 50 分钟整，重度使用撑两天也没问题。\n屏幕：作为折叠屏手机，展开后屏幕尺寸较大，显示效果出色，能满足高分辨率需求，且折叠屏设计在多任务处理和大屏体验上有优势。\n性能：性能强劲，能够满足各种复杂任务和大型游戏运行需求，运行流畅。\n散热：vivo 在散热方面有相应技术优化，可保证手机在长时间使用过程中保持相对稳定的性能输出，散热表现较好。\n拍照：配备高像素摄像头，拍照能力优秀，能够满足日常各种场景拍摄需求，无论是风景、人像还是夜景等，都能拍出高质量照片。\n\n\n华为 Mate X6 典藏版：\n续航与充电：内置 5200mAh 高密度硅碳负极电池，支持 66W 有线快充、50W 无线快充技术，从 1% 充至 100% 仅需 42 分钟，10 分钟补电 37%，还具备 7.5W 无线反向快充功能。\n屏幕：折叠屏设计，屏幕素质高，分辨率能满足高端需求，展开后大屏体验好，适合观看视频、办公等场景。\n性能：搭载麒麟 9020 芯片，结合鸿蒙 OS 5.0，系统流畅度高，智能节电引擎可实现软硬件协同优化，性能强劲且功耗控制较好。\n散热：华为在散热技术上有一定积累，能有效散发手机运行时产生的热量，保证手机稳定运行。\n拍照：拍照功能是华为手机的优势之一，Mate X6 典藏版配备高规格摄像头模组，拍照像素高，成像质量出色，能够拍摄出细节丰富、色彩还原度高的照片。\n\n\n\n5 篇资料"
    result = await searcher.text_label("telephone", text)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())