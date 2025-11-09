import json
from pathlib import Path

import httpx


class ModelClient:
    def __init__(self, config_path=None):
        base_dir = Path(__file__).resolve().parent
        config_file = config_path or base_dir / "model_config.json"
        with open(config_file, "r", encoding="utf-8") as f:
            self.config = json.load(f)["models"]

    async def call_model(self, model_name: str, messages: list, temperature: float = None,
                         top_p: float = None, top_k: int = None, max_tokens: int = 8192
                         ):
        # 非流式调用，一次性返回结果
        if model_name not in self.config:
            raise ValueError(f"模型 {model_name} 不存在配置中")

        model_info = self.config[model_name]
        headers = {"Content-Type": "application/json"}
        if model_info.get("api_key"):
            headers["Authorization"] = f"Bearer {model_info['api_key']}"

        payload = {
            "model": model_info["model"],
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "top_k": top_k,
            "max_tokens": max_tokens,
            "stream": False
        }

        async with httpx.AsyncClient(timeout=600) as client:
            response = await client.post(model_info["url"], headers=headers, json=payload)
            return response.json()

    async def stream_model(self, model_name: str, messages: list, temperature: float = 0.7, max_tokens: int = 8192):
        """流式调用，逐块返回结果"""
        if model_name not in self.config:
            raise ValueError(f"模型 {model_name} 不存在配置中")

        model_info = self.config[model_name]

        headers = {"Content-Type": "application/json"}
        if model_info.get("api_key"):
            headers["Authorization"] = f"Bearer {model_info['api_key']}"

        payload = {
            "model": model_info["model"],
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True
        }
        async with httpx.AsyncClient(timeout=300) as client:
            async with client.stream("POST", model_info["url"], headers=headers, json=payload) as response:
                async for line in response.aiter_lines():
                    if line.strip().startswith("data:"):
                        data_str = line.strip()[5:]
                        if data_str == "[DONE]":
                            break
                        try:
                            yield json.loads(data_str)
                        except json.JSONDecodeError:
                            continue