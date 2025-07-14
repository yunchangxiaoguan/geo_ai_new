# 调用火山联网插件和豆包大模型接口获取内容。

import asyncio

from config.client import OpenAIClient
from utils.prompt_loader import load_prompts
from utils.time_transfer import timestamp_to_str
from utils.token_recorder import record_tokens


class OnlineSearcher:
    """联网搜索工具类"""

    MODEL_NAME = "doubao-online"

    def __init__(self):
        self.client = OpenAIClient()
        self.prompts = load_prompts("search")

    async def search_assistant(self, text: str) -> dict | str:
        """调用联网搜索模型进行查询"""
        prompt = self.prompts.get("default")
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": text}
        ]

        try:
            response = await self.client.call_model(self.MODEL_NAME, messages)
        except Exception as e:
            return f"{text}, 调用模型失败: {e}"

        try:
            search_data = self._parse_search_results(response)

            # 提取模型回答与token信息
            if "choices" in response and response["choices"]:
                usage = {
                    'prompt_tokens': response['bot_usage']['model_usage'][0]['prompt_tokens'],
                    'total_tokens': response['bot_usage']['model_usage'][0]['total_tokens'],
                    'completion_tokens': response['bot_usage']['model_usage'][0]['completion_tokens'],
                }
                record_tokens(
                    task_type=40, task_id=response["id"],
                    created=response["created"], model=response["model"], usage=usage
                )
                answer = response["choices"][0]["message"]["content"].strip()
                return {"answer": answer, "search_data": search_data}
            else:
                return f"{text}, 联网搜索失败, 无回答。"
        except Exception as e:
            return f"{text}, 联网搜索结果解析失败: {e}"

    def _parse_search_results(self, response: dict) -> list:
        """解析联网搜索结果"""
        results = response['bot_usage']['action_details'][0]['tool_details'][0]['output']['data']['data']['results']
        search_data = []
        for item in results:
            plugin_data = item.get("search_plugin_data") or {}
            raw_ts = item.get("publish_time")
            publish_time = timestamp_to_str(str(raw_ts)) if raw_ts else ""
            entry = {
                "source_type": item.get("source_type"),
                "site_name": item.get("site_name"),
                "title": item.get("title"),
                "summary": item.get("summary"),
                "publish_time": publish_time,
                "url": item.get("url"),
                "auth_info": plugin_data.get("auth_info", ""),
                "auth_score": plugin_data.get("auth_score", ""),
                "rel_info": plugin_data.get("rel_info", ""),
                "rel_score": plugin_data.get("rel_score", ""),
                "freshness_info": plugin_data.get("freshness_info", ""),
                "freshness_score": plugin_data.get("freshness_score", ""),
                "author_name": plugin_data.get("author_name", "")
            }
            search_data.append(entry)
        return search_data


async def main():
    searcher = OnlineSearcher()
    text = "长期主义，换哪个手机品牌比较好?"
    result = await searcher.search_assistant(text)
    print(result)


if __name__ == "__main__":
    asyncio.run(main())