# model_invoke/invoker.py

import json
import logging
from typing import Union

from client import ModelClient  # 封装 HTTP 请求逻辑
from utils.prompt_loader import load_prompts, render_prompt
from utils.token_recorder import record_tokens

logger = logging.getLogger(__name__)


class ModelInvoker:
    def __init__(self, model_name: str, company_id: int = None, token: str = None):
        self.model_name = model_name
        self.company_id = company_id
        self.token = token
        self.prompts = load_prompts()  # 或者传入
        self.client = ModelClient()

    async def call_with_template(
        self, template_key: str, variables: dict, temperature: float = 0.7
    ) -> Union[dict, list, str]:
        """统一调用入口：模板渲染 + 模型调用 + JSON解析 + token记录"""
        template = self.prompts.get(template_key)
        if not template:
            raise ValueError(f"找不到模板：{template_key}")

        prompt = render_prompt(template, variables)
        messages = [{"role": "user", "content": prompt}]
        logger.debug(f"生成的 prompt: {prompt}")

        try:
            response = await self.client.call_model(self.model_name, messages, temperature=temperature)
        except Exception as e:
            logger.warning(f"模型调用失败: {e}")
            return f"{variables}, 调用模型失败: {e}"

        try:
            result_text = response["choices"][0]["message"]["content"]
            usage = response.get("bot_usage", {}).get("model_usage", [{}])[0]

            record_tokens(
                task_type=40, task_id=response["id"], created=response["created"],
                model=response["model"], usage={
                    'prompt_tokens': usage.get('prompt_tokens', 0),
                    'completion_tokens': usage.get('completion_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0),
                },
                company_id=self.company_id, token=self.token
            )

            return json.loads(result_text)
        except Exception as e:
            raise RuntimeError("模型输出解析失败") from e