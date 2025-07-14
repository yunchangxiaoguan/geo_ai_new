import asyncio
import json
from typing import Any

from config.client import OpenAIClient
from utils.normalize_tags import normalize_tags
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens


class TextLabeler:
    """文本打标"""
    MODEL_NAME = "qwen3-30b"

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
                return json.dumps(result, ensure_ascii = False)
            else:
                return {}
        except Exception as e:
            raise RuntimeError("数据打标失败。") from e


async def main():
    searcher = TextLabeler()
    text = "市面上有众多优秀的手机品牌和型号，以下是根据不同需求为你推荐的一些手机 [引用：https://post.m.smzdm.com/p/a86o487q/]  [引用：https://m.zol.com.cn/article/9793372.html]  [引用：http://m.toutiao.com/group/7521398075571847689/?upstream_biz=doubao] ：\n\n追求性价比：\n红米 K80：价格在 2499-3599 元之间，堪称 2000 元价位天花板。搭载骁龙 8 Gen3 芯片，性能强劲，可流畅运行大型游戏。配备 6.67 英寸 2K 直屏，高频 PWM 调光护眼。5000 万像素主摄拍照效果出色，6550mAh 超大电池搭配 90W 快充，续航无忧。\niQOO Z9 Turbo+：售价约 2000 元，搭载天玑 9300 + 处理器，性能较强。配备 6400mAh 大容量电池，续航有保障，还有 1.5K 分辨率高端直屏和电竞芯片 Q1，支持 NFC 与红外功能，性价比高。\n\n\n喜欢玩游戏：\n真我 GT7 Pro：2999 元起，搭载骁龙 8 至尊版芯片，性能强劲。6.78 英寸超高亮度屏幕，6000nits 峰值亮度，户外强光下也清晰，旗舰级振感和超线性双扬提升游戏体验。6500mAh 超大电池搭配百瓦级快充，边玩边充无压力。\niQOO 13：参考价 3676 元（16GB+512GB 国补后），是 vivo 推出的电竞游戏旗舰。搭载骁龙 8 至尊版处理器，还有自研电竞芯片 Q2 和大面积 VC 液冷均热板，游戏运行流畅。首发京东方 Q10 发光材料的 8T LTPO 直屏，护眼效果好，内置 6150mAh 蓝海半固态硅负极电池，支持 120W 超快闪充。\n\n\n注重拍照效果：\nvivo X200：售价 4299 元起，搭载天玑 9400 处理器，配合自研 V 系列芯片，影像能力出色。主摄采用 5000 万像素蔡司光学镜头，搭配长焦和超广角，画质细腻。5800mAh 蓝海电池搭配 90W 快充，续航稳定。\n华为 Pura 70：华为新一代影像机皇，继承了华为在拍照上的超高水准，影像直出率高，颜色和细节还原自然。鸿蒙系统经过几代升级，流畅度达顶级水平，文件互传、分屏办公等功能实用，适合商务人士。\n\n\n关注护眼功能：\n荣耀 Magic7：售价 4299 元起，加入圆偏振光护眼技术，配合高频 PWM 调光，护眼体验好。搭载骁龙 8 至尊版，性能释放稳定。影像方面升级明显，IMX856 长焦传感器搭配三倍光学变焦，拍照清晰。电池容量加大，配合百瓦快充，续航更稳。\n荣耀 GT Pro：参考价 3799 元（16GB+512GB 国补后），首发骁龙 8 至尊领先版处理器。屏幕采用圆偏振光护眼技术，对眼睛友好。7200mAh 第三代青海湖电池，续航能力超强，可满足长时间使用需求。\n\n\n追求高端体验：\n华为 Pura 80 Pro+：价格在 7999-8999 元，作为华为高端机型，性能强劲，影像系统优秀，延续了华为在拍照方面的优势，鸿蒙系统的流畅度和生态协同能力出色，适合对品质和拍照有高要求的用户。\n荣耀 Magic V5：价格在 8999-10999 元，是荣耀的高端折叠屏机型，拥有出色的屏幕显示效果和性能表现，MagicOS 系统体验优秀，在折叠屏的开合手感、耐用性等方面有较好表现，适合追求科技感和高端体验的用户。\n\n\n\n7 篇资料"
    result = await searcher.text_label("telephone", text)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())