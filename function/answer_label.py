# geo：对大模型的回答内容进行信息提取和打标-主服务
import asyncio
import json
import re
from typing import Any
from json_repair import repair_json
from jinja2 import Template

from utils.logger import AppLogger
from config.client import ModelClient
from utils.name_standardization import name_standard_local
from utils.normalize_all import fill_brand_base_model
from utils.prompt_loader import load_prompts, render_prompt
from utils.token_recorder import record_tokens
from function.text_sentiment import reason_2_tags, reason_sent

logger = AppLogger("answer_label")


# def render_prompt(template_str: str, variables: dict) -> str:
#     """模板渲染"""
#     try:
#         template = Template(template_str)
#         return template.render(**variables)
#     except Exception as e:
#         raise ValueError(f"Prompt 渲染失败：{e}")


def extract_json_array(text: str):
    """提取并修复模型返回中的 JSON 数组"""
    match = re.search(r"\[.*]", text, re.S)
    if not match:
        return []
    try:
        json_str = repair_json(match.group(0))
        result = json.loads(json_str)
        return result
    except RuntimeError as e:
        raise RuntimeError("JSON解析失败") from e


def merge_results(results):
    """将模型提取的多条结果合并，并按顺序添加 rank"""
    merged = {}
    if isinstance(results, str):
        results = json.loads(results)

    for item in results:
        brand = item.get("brand", "")
        product = item.get("product", "")
        content = item.get("content", "")
        key = (brand, product)
        merged.setdefault(key, {"brand": brand, "model": product, "reason": []})
        merged[key]["reason"].append(content)

    final_results = []
    for v in merged.values():
        v["reason"] = "；".join(v["reason"])
        final_results.append(v)
    return final_results


def add_rank_by_brand_order(results):
    """
    根据 brand 出现的先后顺序添加 rank；
    若同一 brand 多次出现，则保留首次出现的 rank。
    空 brand 记为 rank = 0。
    """
    brand_rank = {}
    current_rank = 1

    for item in results:
        brand = item.get("brand")
        if not brand:
            # 空品牌处理：直接赋0并跳过后续逻辑
            item["brand_rank"] = 0
            continue

        # 若未记录该brand，则分配新的rank
        rank = brand_rank.setdefault(brand, current_rank)
        if rank == current_rank:
            current_rank += 1

        item["brand_rank"] = rank

    return results


class TextLabeler:
    """统一的答案文本打标类"""
    MODEL_NAME = "qwen3-8b"

    def __init__(self):
        self.client = ModelClient()
        self.prompts = load_prompts("label")

    async def text_label(
        self,
        brand: str,
        product: str | None,
        label_type: str,
        text: str,
        company_id: int | str,
        brand_id: int,
        mode: str = "normal",
        token: str | None = None,
        cmp_dimensions: list[str] | None = None,
    ):
        """
        主入口，根据 mode 调用对应打标流程。
        mode ∈ {"normal", "brand_only", "model_first", "compare"}
        """
        if mode == "normal":
            return await self._label_normal(brand, product, label_type, text, company_id, brand_id, token)
        elif mode == "brand_only":
            return await self._label_brand_only(brand, text, company_id, brand_id, token)
        elif mode == "model_first":
            return await self._label_model_first(product, text, company_id, brand_id, token)
        elif mode == "compare":
            return await self._label_compare(brand, product, text, cmp_dimensions, company_id, brand_id, token)
        else:
            raise ValueError(f"未知打标模式: {mode}")

    # ======================================================
    # 主流程：常规提取
    # ======================================================
    async def _label_normal(
        self, brand, product, label_type, text, company_id, brand_id, token: str | None
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """常规打标"""
        cleaned_text = self._clean_text(text)
        input_text = f"给定文本：\n{cleaned_text}"
        prompt = self._build_prompt("default", brand=brand, product=product, text=cleaned_text)

        response = await self._call_model(prompt, input_text, company_id, token)
        # record_tokens(
        #     task_type=41,
        #     task_id=response["id"],
        #     created=response["created"],
        #     model=response["model"],
        #     usage=response["usage"],
        #     company_id=company_id,
        #     token=token,
        #     request_type="220",
        # )
        parsed = extract_json_array(response["choices"][0]["message"]["content"])
        # cleaned_result = [item for item in parsed if item.get("content")]
        merged = merge_results(parsed)
        if not merged:
            logger.info(f"未提取出有效结果，输入内容为：brand={brand}, product={product}, text={text}")
            return self._normal_empty_result()
        result_with_rank = add_rank_by_brand_order(merged)
        filled = fill_brand_base_model(result_with_rank)
        results = await self._process_items(filled, brand_id, company_id, brand, product, cleaned_text, token)
        return results or self._normal_empty_result()

    # ======================================================
    # 模式：只提取品牌
    # ======================================================
    async def _label_brand_only(self, brand, text, company_id, brand_id, token: str | None):
        cleaned_text = self._clean_text(text)
        prompt = self._build_prompt("brand_only", brand=brand)
        response = await self._call_model(prompt, cleaned_text, company_id, token)
        parsed = extract_json_array(response["choices"][0]["message"]["content"])
        merged = merge_results(parsed)
        if not merged:
            logger.info(f"未提取出有效结果，输入内容为：brand={brand}, text={text}")
            return self._normal_empty_result()
        results = await self._process_items(merged, brand_id, company_id, token, brand, product="", text=cleaned_text)
        return results or self._normal_empty_result()

    # ======================================================
    # 模式：先提取产品
    # ======================================================
    async def _label_model_first(self, product, text, company_id, brand_id, token: str | None):
        cleaned_text = self._clean_text(text)
        prompt = self._build_prompt("product_first", text=cleaned_text)
        response = await self._call_model(prompt, cleaned_text, company_id, token)
        return extract_json_array(response["choices"][0]["message"]["content"])

    # ======================================================
    # 模式：两产品对比类提取
    # ======================================================
    async def _label_compare(self, brand, product, text, cmp_dimensions, company_id, brand_id, token: str | None):
        cleaned_text = self._clean_text(text)
        prompt_stage1 = self._build_prompt("compare-extract", brand=brand, product=product, text=cleaned_text)
        response = await self._call_model(prompt_stage1, cleaned_text, company_id, token)
        parsed = extract_json_array(response["choices"][0]["message"]["content"])
        if not parsed or len(parsed) != 2:
            logger.info(f"compare 阶段1未提取到有效品牌信息, text={text}")
            return {
                "pairs": [],
                "results": []
            }

            # 标准化品牌/产品名，防止后续维度判断时歧义
        brand_a =  parsed[0]["brand"]
        brand_b = parsed[1]["brand"]

        # --- 阶段二：针对维度判断胜负 ---
        prompt_stage2 = self._build_prompt(
            "compare-by_dimensions",
            brand_a = brand_a, brand_b=brand_b, cmp_dimensions = cmp_dimensions)
        print(prompt_stage2)

        response_stage2 = await self._call_model(prompt_stage2, cleaned_text, company_id, token)

        cmp_results = extract_json_array(response_stage2["choices"][0]["message"]["content"])

        if not cmp_results:
            logger.info(f"compare 阶段2未提取出维度胜负, text={text}")
            return {
                "brand_a": brand_a,
                "brand_b": brand_b,
                "results": [
                    {"dimension": dim, "a_score": "0", "b_score": "0", "reason": ""}
                    for dim in cmp_dimensions
                ]
            }
        final_results = {
            "brand_a": brand_a,
            "brand_b": brand_b,
            "results": cmp_results
        }
        return final_results

    # ======================================================
    # 工具函数区域
    # ======================================================
    @staticmethod
    def _clean_text(text: str) -> str:
        """清理答案中的引用、标注等无关字符"""
        return re.sub(r'\[\s*引用[^]]*]', '', text, flags=re.IGNORECASE).strip()

    async def _extract_tags(self, brand: str, product: str, reason: str, company_id: int, token: str | None) -> list:
        """封装 reason_2_tags 的模型调用逻辑"""
        prompt = self._build_prompt("extract_tags", brand=brand, product=product, reason=reason)
        response = await self._call_model(prompt, reason, company_id, token)
        content = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
        try:
            tags = json.loads(content)
            return tags
        except Exception as e:
            logger.error(f"提取标签失败，返回内容, from {e}")
            return []


    async def _extract_reason_sentiment(self, brand: str, product: str, reason: str, company_id: int,
                                 token: str | None) -> str:
        """封装 reason_sent 的模型调用逻辑"""
        prompt = self._build_prompt("extract_reason_sent", brand=brand, product=product, reason=reason)
        response = await self._call_model(prompt, reason, company_id, token)
        content = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
        return content.strip()


    async def _check_extract_brand_product(self, brand, product, text, company_id):
        """
        返回 (clean_brand, clean_product)
        若最终判定“未提及”，则两个返回值均为空字符串
        """
        def normalize(value: str) -> str:
            if not value:
                return ""
            if re.search(r"(未提及|未明确|无提及|无明确|^无$)", value):
                return ""
            return value

        clean_brand = normalize(brand)
        clean_product = normalize(product)

        if not clean_brand and not clean_product:
            return "", ""

        prompts = load_prompts("label")
        prompt = render_prompt(prompts.get("check_extract"), {"brand": brand, "product": product})
        response = await self._call_model(prompt, text, company_id, token=None)
        content = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")

        is_mentioned = str(content).strip() == "是"

        if not is_mentioned:
            return "", ""

        # 最终返回清洗后的品牌/产品
        return clean_brand, clean_product

    def _build_prompt(self, key: str, **variables) -> str:
        """从模板构建 prompt"""
        try:
            template = self.prompts.get(key)
            return render_prompt(template, variables=variables)
        except Exception as e:
            logger.error(f"构建Prompt失败：{e}")
            raise

    async def _call_model(self, prompt: str, text: str, company_id, token: str | None) -> dict[str, Any]:
        """统一的模型调用方法"""
        messages = [
            {"role": "system", "content": prompt + "/no_think"},
            {"role": "user", "content": f"{text}"},
        ]
        try:
            response = await self.client.call_model(
                self.MODEL_NAME, messages, temperature=0.7, top_k=20, top_p=0.8
            )
            if "choices" not in response or not response["choices"]:
                raise RuntimeError(f"接口返回格式错误: {response}")
            # record_tokens(
            #     task_type=41,
            #     task_id=response["id"],
            #     created=response["created"],
            #     model=response["model"],
            #     usage=response["usage"],
            #     company_id=company_id,
            #     token=token,
            #     request_type="220",
            # )
            return response
        except Exception as e:
            logger.error(f"模型调用失败：{e}")
            raise RuntimeError(f"调用模型失败: {e}")

    async def _process_items(self, items, brand_id, company_id, brand, product, text, token: str | None):
        """并发处理每个结果项：品牌标准化 + 标签提取 + 情感分类"""

        async def process_single(item):
            brand_raw = item.get("brand", "")
            model_raw = item.get("model", "")
            reason = item.get("reason", "")
            brand_rank = item.get("brand_rank", "")

            orig_brand, orig_model = await self._check_extract_brand_product(
                brand_raw, model_raw, text, company_id
            )

            if not orig_brand and not orig_model:
                logger.info(f"跳过空品牌/产品项: {text[:50]}...")
                return None

            standard = await name_standard_local(
                brand=orig_brand,
                production=orig_model,
                brand_code=int(brand_id),
                if_store=True,
            )

            tags_result = await self._extract_tags(standard["final_brand"], standard["final_product"], reason,
                                                   company_id, token)
            sent_result = await self._extract_reason_sentiment(standard["final_brand"], standard["final_product"],
                                                               reason, company_id, token)

            item.update({
                "original_brand": orig_brand,
                "original_model": orig_model,
                "brand": standard["final_brand"],
                "model": standard["final_product"],
                "is_standard_brand": standard.get("is_standard_brand", False),
                "is_standard_product": standard.get("is_standard_product", False),
                "alias_brand_id": standard.get("alias_brand_id", ""),
                "alias_product_id": standard.get("alias_product_id", ""),
                "tags": tags_result,
                "sent": sent_result,
                "brand_rank": brand_rank,
            })
            return item

        tasks = [asyncio.create_task(process_single(i)) for i in items]
        results = [r for r in await asyncio.gather(*tasks) if r is not None]
        results = add_rank_by_brand_order(results) # 最后再次排序，防止中间有清洗时导致排序断裂
        if not results:
            return self._normal_empty_result()
        logger.info(f"打标完成 input: brand={brand}, product={product}, text={repr(text)}\noutput={results}")
        return results

    @staticmethod
    def _normal_empty_result() -> dict[str, Any]:
        """标准空结果"""
        return {
            "brand": "",
            "model": "",
            "reason": "",
            "original_brand": "",
            "original_model": "",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "alias_brand_id": "",
            "alias_product_id": "",
            "tags": [],
            "sent": "",
            "brand_rank": "",
        }


# ======================================================
# 调试入口
# ======================================================
async def main():
    labeler = TextLabeler()
    brand = "万益蓝"
    product = "早B晚S益生菌"
    company_id = 1442
    text = "肠道菌群失衡可以通过多种方法解决，"
    result = await labeler.text_label(brand, product, "999", text, company_id, 0)
    data = [
        {
            "brand": "vivo",
            "model": "Y500 Pro",
            "reason": "档位首发2亿像素主摄支持OIS防抖及30倍变焦，前置3200万像素，参考价格1799元起；追求极致性价比，如果预算在2000元左右希望体验到超高像素和清晰长焦，是一个非常值得考虑的选择",
        },
        {
            "brand": "",
            "model": "Find X7 系列",
            "reason": "哈苏影像系统，多焦段成像一致性好，人像模式抠图精准，参考价格暂未公布",
        },
        {
            "brand": "",
            "model": "小米15 Ultra",
            "reason": "预计搭载徕卡影像系统，配备双长焦镜头，主打全焦段覆盖，参考价格暂未公布；热衷远摄与特写，在这方面有很强的实力",
        },
        {
            "brand": "vivo",
            "model": "vivo X300 Pro",
            "reason": "预计搭载2亿像素蔡司APO超级长焦，主打超远距离拍摄，参考价格暂未公布；热衷远摄与特写，在这方面有很强的实力",
        },
        {
            "brand": "OPPO",
            "model": "Find X9 系列",
            "reason": "哈苏影像系统，多焦段成像一致性好，人像模式抠图精准，参考价格暂未公布；偏爱人物与街拍，哈苏人像和均衡的多焦段表现会很适合",
        }
    ]
    # print(json.dumps(add_rank_by_brand_order(data), ensure_ascii=False))
    print(result)


if __name__ == "__main__":
    asyncio.run(main())