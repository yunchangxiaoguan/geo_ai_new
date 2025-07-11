import json
from pathlib import Path
from typing import Any

import httpx


class OpenAIClient:
    def __init__(self, config_path=None):
        base_dir = Path(__file__).resolve().parent
        config_file = config_path or base_dir / "model_config.json"
        with open(config_file, "r", encoding="utf-8") as f:
            self.config = json.load(f)["models"]

    async def call_model(self, model_name: str, messages: list, temperature: float = 0.7, max_tokens: int = 8192) -> Any:
        if model_name not in self.config:
            raise ValueError(f"Model {model_name} not found in config.")

        api_info = self.config[model_name]
        api_key = api_info.get("api_key", "").strip()

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload = {
            "model": api_info["model"],
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False
        }

        async with httpx.AsyncClient(timeout=300) as client:
            response = await client.post(api_info["url"], headers=headers, json=payload)
            try:
                return response.json()
            except httpx.HTTPStatusError as e:
                raise ValueError(f"HTTP error: {e}")
            except json.JSONDecodeError:
                raise ValueError(f"Invalid JSON response: {response.text}")