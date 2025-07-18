# 品牌/竞品的产品生成

import asyncio
import json
import logging
from typing import Union, Optional

from jinja2 import Template

from config.client import ModelClient
## TODO 此处需要明确调用逻辑，增强代码复用
# from config.invoker import ModelInvoker
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens

# 初始化日志
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)


def render_prompt(template_str: str, variables: dict) -> str:
    """模板渲染"""
    try:
        template = Template(template_str)
        return template.render(**variables)
    except Exception as e:
        raise ValueError(f"Prompt 渲染失败：{e}")


class QuestionCreator:
    """品牌产品、竞对品牌及产品生成"""
    MODEL_NAME = "doubao-1.5-pro"

    def __init__(self):
        self.client = ModelClient()
        self.prompts = load_prompts("question")

    async def _call_model_with_prompt(
            self,
            template_key: str,
            variables: dict,
            company_id: str,
            token: Optional[str] = None
    ) -> Union[dict, list, str]:
        """通用的 prompt 渲染 + 模型调用 + 响应解析逻辑"""
        prompt_template = self.prompts.get(template_key)
        if not prompt_template:
            raise ValueError(f"未找到模板：{template_key}")

        final_prompt = render_prompt(prompt_template, variables)
        messages = [{"role": "user", "content": final_prompt}]
        logger.debug(f"生成的 prompt: {final_prompt}")

        try:
            response = await self.client.call_model(self.MODEL_NAME, messages, temperature=0.8)

        except Exception as e:
            logger.warning(f"调用模型失败，模板: {template_key}, 错误: {e}")
            return f"{variables}, 调用模型失败: {e}"

        try:
            if "choices" in response and response["choices"]:
                record_tokens(
                    task_type=41, task_id=response["id"],
                    created=response["created"], model=response["model"], usage=response["usage"],
                    company_id = company_id, token= token
                )
                result = response["choices"][0]["message"]["content"]
                try:
                    parsed_result = json.loads(result)
                except json.JSONDecodeError:
                    raise ValueError("返回内容不是合法的 JSON 格式")
                return parsed_result
            else:
                return {}
        except Exception as e:
            raise RuntimeError("模型输出解析失败。") from e

    async def questions_creator(
            self,
            brand_type: str,
            brand: str,
            url: str,
            company_id: str,
            token: Optional[str] = None
    ) -> Union[dict, list, str]:
        return await self._call_model_with_prompt(
            template_key=brand_type, variables={"brand": brand, "url": url},
            company_id=company_id, token=token)


async def main():
    question = QuestionCreator()
    brand = "vivo"
    url = "www.vivo.com"
    result = await question.questions_creator(brand_type="step-1", brand = brand, url= url, company_id="1442")

    print(json.dumps(result, indent = 2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())