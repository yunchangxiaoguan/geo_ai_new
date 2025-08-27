import requests
import logging
import json

class VectorService:
    def __init__(self, api_url: str, logger: logging.Logger):
        self.api_url = api_url
        self.logger = logger

    def get_vector(self, text: str, input_id: str = "112233", ):
        if not text or not text.strip():
            self.logger.warning("输入文本为空，无法生成向量。")
            return None
        payload = {
            "input": [
                {"id": input_id, "title": text.strip(), "content": ""}
            ]
        }
        try:
            response = requests.post(self.api_url, json=payload, headers={'Content-Type': 'application/json'}, timeout=30)
            response.raise_for_status()
            data = response.json()
            if data.get("status_code") != 1:
                self.logger.error(f"API 返回错误: {data}")
                return None
            content = data.get("content")
            if not content or not isinstance(content, list):
                self.logger.error("API 返回格式错误")
                return None
            return content[0]
        except requests.exceptions.RequestException as e:
            self.logger.error(f"向量 API 调用失败: {e}")
        except json.JSONDecodeError as e:
            self.logger.error(f"解析 API 响应失败: {e}")