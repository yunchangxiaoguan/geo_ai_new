# geo项目，对引文的内容类型进行打标

import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.name_standardization import name_standard_local
from utils.prompt_loader import load_prompts, render_prompt


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def article_classify(title: str, summary: str, company_id: str, token: Optional[str] = None):
    template = load_prompts(prompt_type="article")
    prompt = render_prompt(template.get("article_classify"), variables={})
    messages = [
        {"role": "system", "content": prompt + "no_think"},
        {"role": "user", "content": f"文章标题：{title}, 内容：{summary}"}
    ]

    try:
        response = await client.call_model("qwen3-8b", messages, temperature=0.7, max_tokens=8)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            result = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
            if result not in ["排行榜", "体验分享", "测评比较", "攻略指南", "商业分析", "消费投诉", "品牌宣发"]:
                result = "其他"
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        # return f"检查品牌及url有效性失败, 错误：调用模型失败: {e}"
        raise RuntimeError('文章分类失败') from e


async def article_brand_extract(
        title: str, summary: str, article_type: str, company_id: str, token: Optional[str] = None
):
    article_type_map = {
"排行榜": "提取文章中排行第一，或正面情感较强、提及次数较多、或最早提及的品牌",
"体验分享": "提取文章中正面情感较强、提及次数较多、或最早提及的品牌",
"测评比较": "提取文章中口碑好，或正面情感较强、提及次数较多、或最早提及的品牌",
"攻略指南": "提取文章中正面情感较强、提及次数较多，或最早提及的品牌",
"商业分析": "提取主要研究、分析的品牌，或最早提及的品牌",
"消费投诉": "提取正面情感较强、提及次数较多，或最早提及的品牌",
"品牌宣发": "提取正面情感较强、提及次数较多的品牌",
"百科词条": "提取正面情感较强、提及次数较多的品牌"
}

    template = load_prompts(prompt_type="article")
    prompt = render_prompt(template.get("article_brand_extract"), variables={article_type: article_type_map[article_type]})
    messages = [
        {"role": "system", "content": prompt + "no_think"},
        {"role": "user", "content": f"文章标题：{title}, 内容：{summary}"}
    ]

    try:
        response = await client.call_model("qwen3-8b", messages, temperature=0.7, max_tokens=100)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            result = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
            standardized_result = await name_standard_local(result)
            return standardized_result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('检查品牌及url有效性失败') from e


async def main():
    title = "拍人好看的拍照手机排行榜：2025年用户真实口碑"
    summary = "在当今社交媒体时代,手机拍照能力(CamMark)已成为消费者选购设备的重要标准。尤其对于追求人像摄影的用户而言,如何选择一台“拍人好看”的手机至关重要。本文从2025年热门机型中筛选出同价位段表现突出的拍照手机,结合人像摄影核心功能进行横向评测,为你推荐最适合的拍照神器。  1. 荣耀400 Pro:人像摄影的全能王者  在本次榜单中,荣耀400 Pro以绝对优势登顶。其人像摄影能力不仅体现在硬"
    company_id = "1442"
    result = await article_classify(title, summary, company_id)
    result2 = await article_brand_extract(title, summary, result, company_id)
    print(result, result2)

if __name__ == "__main__":
    asyncio.run(main())