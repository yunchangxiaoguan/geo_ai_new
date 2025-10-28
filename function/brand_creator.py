# 品牌/竞品的产品生成

import asyncio
import json
import re
import logging
from typing import Any, Union, Optional

from jinja2 import Template

from config.client import ModelClient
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


class BrandCreator:
    """品牌产品、竞对品牌及产品生成"""
    MODEL_NAME = "doubao-online"

    def __init__(self):
        self.client = ModelClient()
        self.prompts = load_prompts("brand")

    async def _call_model_with_prompt(self, template_key: str, variables: dict, company_id, token = None) -> str | None | Any:
        """通用的 prompt 渲染 + 模型调用 + 响应解析逻辑"""
        prompt_template = self.prompts.get(template_key)
        if not prompt_template:
            raise ValueError(f"未找到模板：{template_key}")

        final_prompt = render_prompt(prompt_template, variables)
        messages = [{"role": "user", "content": final_prompt}]
        logger.debug(f"生成的 prompt: {final_prompt}")

        try:
            response = await self.client.call_model(self.MODEL_NAME, messages, temperature=0.3)

        except Exception as e:
            logger.warning(f"调用模型失败，模板: {template_key}, 错误: {e}")
            raise RuntimeError(f"{variables}, 调用模型失败: {e}")

        try:
            if "choices" in response and response["choices"]:
                usage = response.get("bot_usage", {}).get("model_usage", [{}])[0]
                record_tokens(
                    task_type=40, task_id=response["id"], created=response["created"], model=response["model"],
                    usage={'prompt_tokens': usage.get('prompt_tokens', 0), 'total_tokens': usage.get('total_tokens', 0),
                    'completion_tokens': usage.get('completion_tokens', 0)},
                    company_id = company_id, token= token, request_type= "350"
                )
                result = response["choices"][0]["message"]["content"]
                result = await extract_json_array(result)
                return result
        except Exception as e:
            raise RuntimeError("抱歉，品牌和产品自动生成失败，请重试或者手动配置。") from e

    async def brand_info(self, brand: str, brand_url: str, industry: str, company_id, token = None):
        return await self._call_model_with_prompt(
            "get_brand_info", {"brand": brand, "brand_url": str(brand_url), "industry": industry}, company_id, token
        )

    async def competing_brands_creator(self, brand_type: str, brand: str, company_id, num, token = None) -> Union[dict, list, str]:
        return await self._call_model_with_prompt(
            brand_type, {"brand": brand, "num": str(num)}, company_id, token
        )

    async def production_creator(self, brand_type: str, brand: str, company_id, num, token = None) -> Union[dict, list, str]:
        return await self._call_model_with_prompt(
            brand_type, {"brand": brand, "num": str(num)}, company_id, token
        )

    async def computing_production_creator(self, brand_type: str, production: str, company_id, num, token = None) -> Union[
        dict, list, str]:
        return await self._call_model_with_prompt(
            brand_type, {"production": production, "num": str(num)}, company_id, token
        )

    async def generate_all_brand_info(self, brand: str, company_id, token=None, cmp_brands_num: int = 3,
                                      cmp_production_num: int = 3, production_num: int = 8) -> dict[str, Any]:
        """
        总控制函数：并发生成品牌竞品和品牌产品，为每个产品异步获取竞品产品，并统一组装返回结构。
        """

        step1_task = self.competing_brands_creator(
            brand_type="step-1", brand=brand, company_id=company_id, token=token, num=cmp_brands_num)
        step2_task = self.production_creator(
            brand_type="step-2", brand=brand, company_id=company_id, token=token, num=production_num)
        raw_competitor_brands, raw_products = await asyncio.gather(step1_task, step2_task)

        # step1: 转换为目标字段名结构
        competitor_brands = []
        if isinstance(raw_competitor_brands, list):
            for item in raw_competitor_brands:
                if not isinstance(item, dict):
                    continue
                competitor_brands.append({
                    "competitorName": item.get("competing_brand_name") or "",
                    "competitorWebsite": item.get("competing_brand_website") or "",
                    "mainProducts": item.get("competing_production") or "",
                    "marketPosition": item.get("competing_brand_position") or ""
                })

        # step2 + step3: 构建每个产品并发任务（包括打包 step3 逻辑）
        async def build_product_block(prod: dict) -> Optional[dict]:
            if not isinstance(prod, dict):
                return None

            product_name = prod.get("name") or ""
            if product_name:
                try:
                    competitors = await self.computing_production_creator(
                        brand_type="step-3", production=product_name, company_id=company_id,
                        token=token, num=cmp_production_num)
                except Exception as e:
                    logger.warning(f"生成产品 {product_name} 的竞品失败：{e}")
                    competitors = []
                formatted_competitors = []
                if isinstance(competitors, list):
                    for c in competitors:
                        if not isinstance(c, dict):
                            continue
                        formatted_competitors.append({
                            "competitorBrand": c.get("competitorBrand", ""),
                            "competitorProduct": c.get("competitorProduct", ""),
                            "price": c.get("price", ""),
                            "mainFeatures": c.get("mainFeatures", "")
                        })
            else:
                formatted_competitors =[]

            return {
                "productName": product_name,
                "productDesc": prod.get("Desc", ""),
                "productType": prod.get("type", ""),
                "priceRange": prod.get("range", ""),
                "targetUser": prod.get("user", ""),
                "productCompetitors": formatted_competitors
            }

        product_tasks = [build_product_block(p) for p in raw_products if isinstance(p, dict)]
        products_result = await asyncio.gather(*product_tasks)
        products = [p for p in products_result if p]  # 过滤 None

        return {
            "competitorBrands": competitor_brands,
            "products": products
        }


# TODO 考虑是独立写个函数还是写到这里
async def get_brand_product_info(brand, company_id, token = None, product = None):
    client = ModelClient()
    if product:
        prompt = f"请查询{brand}的品牌信息和它旗下的{product}产品信息。如果未提供具体的品牌和产品，直接返回`None`。"
    else:
        prompt = f"请查询{brand}的品牌信息。如果未提供具体的品牌，直接返回`None`。"

    messages = [
        {"role": "system", "content": prompt}
    ]

    try:
        response = await client.call_model("doubao-online", messages, temperature=0.7)
        if "choices" in response and response["choices"]:
            usage = response.get("bot_usage", {}).get("model_usage", [{}])[0]
            record_tokens(
                task_type=40, task_id=response["id"], created=response["created"], model=response["model"],
                usage={'prompt_tokens': usage.get('prompt_tokens', 0), 'total_tokens': usage.get('total_tokens', 0),
                       'completion_tokens': usage.get('completion_tokens', 0)},
                company_id=company_id, token=token
            )
            result = response["choices"][0]["message"]["content"]

            return result
    except Exception as e:
        logger.warning(f"调用模型失败，错误: {e}")
        raise RuntimeError('获取品牌/产品信息失败') from e

# 正则提取数组
async def extract_json_array(text: str):
    match = re.search(r"\[.*\]", text, re.S)  # re.S 允许跨行
    if not match:
        return []
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        logger.error(f"json解析失败，文本为:{text}")
        return []


async def main():
    cmp_brand = BrandCreator()
    brand = "apple"
    product = "iphone 16 pro max"
    # result = await cmp_brand.generate_all_brand_info(brand=brand, company_id="1442")
    result =  await cmp_brand.brand_info(brand, industry="", brand_url="www.apple.com", company_id=1442)
    print(json.dumps(result, indent = 2, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())