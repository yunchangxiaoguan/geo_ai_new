# 通过火山引擎的网页解析获取文章正文内容

import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

qdrant_config = {
        "host": "192.168.67.131",
        "port": 6333
    }

client = ModelClient()
async def get_article_content_ol(article_id: str, url: str, company_id: Optional[str], token: Optional[str] = None ):

    prompt = f"""文章链接是：{url}。

输出：
{{"title": "", "content": ""}}

注意：
- 输出必须严格遵守规定的json格式，禁止输出其他多余内容。
- 正文不必保留换行符号，不必出现发布时间和标题内容。
- 若无法解析网页，则返回空值。
"""
    messages = [
        {"role": "user", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-web-analyze", messages, temperature=0.7, max_tokens=8192)
        if "choices" in response and response["choices"]:
            record_tokens(
                task_type=41, task_id=response["id"],
                created=response["created"], model=response["model"], usage=response["bot_usage"]["model_usage"][0],
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]
            print(result)
            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('获取文章内容失败') from e

async def find_similar_articles(title: str, content: str):

    return None

async def main():
    url = "http://kjg.jicaasdaizcw.cn/xinwen/1142226.html"
    company_id = "1442"
    await get_article_content_ol(url, company_id)

if __name__ == "__main__":
    asyncio.run(main())