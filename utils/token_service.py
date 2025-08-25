import requests
import json
from .logger import get_logger

token_logger = get_logger("token_record")

class TokenService:
    def __init__(self, monitor_url: str = None, tokenize_url: str = None):
        self.monitor_url = monitor_url
        self.tokenize_url = tokenize_url

    def log_token_usage(self, task_type, task_id, model, usage):
        token_logger.info(
            f"TaskType: {task_type}, TaskId: {task_id}, 模型: {model} | "
            f"输入token: {usage['prompt_tokens']} | 输出token: {usage['completion_tokens']} | 总计: {usage['total_tokens']}"
        )

    def record_tokens(self, task_type, model, created, task_id, usage, company_id=None, token=None):
        if not self.monitor_url:
            raise ValueError("监控接口 URL 未设置")
        payload = {
            "type": task_type,
            "content": {
                "id": task_id,
                "created": created,
                "model": model,
                "usage": usage
            },
            "companyId": company_id,
            "token": token,
        }
        try:
            response = requests.post(self.monitor_url, headers={'Content-Type':'application/json'}, json=payload)
            response.raise_for_status()
            self.log_token_usage(task_type, task_id, model, usage)
            return response
        except requests.RequestException as e:
            token_logger.error(f"token监控接口请求失败: {e}")
            raise RuntimeError("token监控接口请求失败") from e

    def count_tokens(self, text: str) -> int:
        if not self.tokenize_url:
            raise ValueError("tokenize接口 URL 未设置")
        resp = requests.post(self.tokenize_url, json={"prompt": text})
        resp.raise_for_status()
        return resp.json()["count"]