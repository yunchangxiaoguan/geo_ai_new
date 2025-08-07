# geo项目：对大模型的回答内容进行信息提取和打标

import asyncio
import json
from typing import Any

from config.client import ModelClient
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
    text = "人工智能数据治理公司是专注于利用人工智能技术提供数据治理解决方案的企业，旨在帮助客户提高数据质量、确保数据安全、提升数据价值。以下是一些相关公司介绍：百分点 [引用：https://www.percent.cn/Company.html] ：2009 年成立，是中国领先的数据智能解决方案提供商。依托数据科学基础平台与数据智能应用两大产品线，构建从数据到决策的完整价值链。其数据科学基础平台是一站式智能数据治理与 AI 开发平台，深度融合大模型技术。在中国数据治理解决方案市场、智慧应急大数据与人工智能解决方案市场均位列第二（IDC 数据），客户涵盖众多大型央企、全球及中国 500 强企业，业务网络覆盖全球 20 多个国家和地区。数语科技（Datablau） [引用：https://m.sohu.com/a/801080085_121609920/] ：国内数据治理创新厂商，专注于数据治理领域。其核心产品 DAM、DDC 早在 AI Open 之前就应用了深度学习算法等 AI 技术，可帮助企业提升数据资产盘点和咨询实施的效率。根据 IDC 发布的《中国数据治理市场份额报告，2023：为 GenAI 做好准备》，数语科技市场规模以 50.2% 的增速快速扩张，市场占有率位列中国数据治理平台专业厂商第一。杭州世平信息科技有限公司 [引用：https://m.baike.com/wiki/%E6%9D%AD%E5%B7%9E%E4%B8%96%E5%B9%B3%E4%BF%A1%E6%81%AF%E7%A7%91%E6%8A%80%E6%9C%89%E9%99%90%E5%85%AC%E5%8F%B8/19919289?baike_source=doubao] ：成立于 2010 年，是一家专注于人工智能数据安全服务的高新技术企业。主要业务涵盖产品研发、安全服务和安全产品，致力于智能化数据管理与应用的深入开拓和持续创新，为用户提供数据安全、数据治理、数据共享和数据利用的综合解决方案，核心产品有数据库保密检查系统、隐私信息安全评估系统等。五度易链 [引用：http://www.wdsk.net/] ：“五度易链” 品牌隶属于北京笃威尔数字技术有限公司，自 2015 年布局数据服务行业以来，在数据治理服务、产业数据应用领域持续深耕。深度融合大数据与 AI 技术，针对政务、产业、制造等多行业领域，从采、治、存、管、用五大方面构建数据治理体系，提供高效、精准的数据治理解决方案及服务。旷视 Data++ [引用：https://www.megvii.com/solutions/AI_Data_and_Digitization] ：依托旷视科技在 AI 领域的技术积累，自研 “越影数据服务平台”，在计算机视觉、自然语言处理等领域，为客户提供数据咨询服务，以及数据生产、清洗、标注和业务数字化的整合解决方案。同时，严格遵守个人信息与隐私保护相关法律法规，采用加密传输等措施确保数据安全。Innodata [引用：https://xueqiu.com/4881821905/324960494] ：1988 年成立，总部位于美国新泽西州。在 AI 数据服务细分市场占比约 5%，增速高于行业平均，在医疗数据数字化领域占 3%，覆盖北美 200 多家医疗机构。公司受益于大模型训练数据需求激增，自动化标注工具渗透率超 40%，推动毛利率从 35% 向 50% 跃进，业务还在向医疗、保险、制造业等领域横向拓展。6 篇资料"
    result = await searcher.text_label("default", text, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())