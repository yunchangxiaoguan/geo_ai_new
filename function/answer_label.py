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
from utils.normalize_all import fill_brand_base_model, map_dimensions
from utils.prompt_loader import load_prompts, render_prompt
from utils.token_recorder import record_tokens
from function.text_sentiment import reason_2_tags, reason_sent

logger = AppLogger("application_answer_label")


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
    MODEL_NAME = "qwen3-4b-Instruct"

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
            return await self._label_compare(brand, product, text, company_id, brand_id, token)
        else:
            raise ValueError(f"未知打标模式: {mode}")

    # 常规提取
    async def _label_normal(
        self, brand, product, label_type, text, company_id, brand_id, token: str | None
    ) -> dict[str, Any] | list[dict[str, Any]]:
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
        filled = fill_brand_base_model(result_with_rank, brand_id)
        results = await self._process_items(filled, brand_id, company_id, brand, product, cleaned_text, token)
        return results or self._normal_empty_result()

    # 模式：只提取品牌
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

    # 模式：先提取产品
    async def _label_model_first(self, product, text, company_id, brand_id, token: str | None):
        cleaned_text = self._clean_text(text)
        prompt = self._build_prompt("product_first", text=cleaned_text)
        response = await self._call_model(prompt, cleaned_text, company_id, token)
        return extract_json_array(response["choices"][0]["message"]["content"])

    # 模式：产品对比类提取
    async def _label_compare(self, brand, product, text, company_id, brand_id, token: str | None):
        cleaned_text = self._clean_text(text)

        # Step 1：提取品牌信息
        prompt_extract_brands = self._build_prompt(
            "compare-extract_brand",
            brand=brand,
            product=product,
            text=cleaned_text
        )
        response = await self._call_model(prompt_extract_brands, cleaned_text, company_id, token)
        brands_result = extract_json_array(response["choices"][0]["message"]["content"])

        # 拿到主品牌（第一个元素）
        standard = await name_standard_local(brand=brands_result[0]["main_brand"], log_failed=False, brand_code=brand_id)
        main_brand = standard["final_brand"]
        main_brand_alias_id = standard["alias_brand_id"]
        main_brand_tags = brands_result[0]["tags"]
        tags = [
            {"brand": main_brand, "alias_brand_id": main_brand_alias_id, "brand_tags": main_brand_tags}
        ]
        # 其他对比品牌
        competitors = brands_result[1:]

        # Step 2：提取维度
        prompt_extract_dimensions = self._build_prompt("compare-extract_dimensions")
        response = await self._call_model(prompt_extract_dimensions, cleaned_text, company_id, token)
        dimensions_raw = extract_json_array(response["choices"][0]["message"]["content"])
        dimensions_result = map_dimensions(dimensions_raw)

        # Step 3：主品牌 × 其他品牌 × 维度 组合对比
        tasks = []

        async def run_single_compare(brand_b: str, dim: str):
            prompt = self._build_prompt(
                "compare-by_dimension",
                brand_a=main_brand,
                brand_b=standard_brand_b,
                cmp_dimension=dim
            )
            resp = await self._call_model(prompt, cleaned_text, company_id, token)
            cmp_json = json.loads(resp["choices"][0]["message"]["content"])
            return {
                    "dimension": dim,
                    "brand_a": main_brand,
                    "brand_b": brand_b,
                    "alias_brand_id_a": main_brand_alias_id,
                    "alias_brand_id_b": standard_brand_b_alias_id,
                    "brand_a_score": cmp_json.get("brand_a_score"),
                    "brand_b_score": cmp_json.get("brand_b_score"),
                    "brand_a_content": cmp_json.get("brand_a_content"),
                    "brand_b_content": cmp_json.get("brand_b_content")
            }

        # 为每个维度 × 每个竞争品牌创建任务
        for competitor in competitors:

            brand_b_tags = competitor.get("tags")
            standard_b = await name_standard_local(brand=competitor.get("brand"), log_failed=False, brand_code=brand_id)
            standard_brand_b = standard_b["final_brand"]
            standard_brand_b_alias_id = standard_b["alias_brand_id"]

            tags.append({
                "brand": standard_brand_b,
                "alias_brand_id": standard_brand_b_alias_id,
                "brand_tags": brand_b_tags
            })

            for dim in dimensions_result:
                tasks.append(
                    asyncio.create_task(run_single_compare(standard_brand_b, dim))
                )

        # 并发执行所有请求
        compare_results_raw = await asyncio.gather(*tasks)

        # 过滤 None
        compare_results = [item for item in compare_results_raw if item]

        result = {
            "dimension_res": compare_results,
            "tags_res": tags
        }

        return result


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


    async def _check_text_brand_product(self, brand, product, text, company_id):
        """
        检查文本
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
        print(prompt, text)
        response = await self._call_model(prompt, text, company_id, token=None)
        print(response)
        content = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")

        is_mentioned = str(content).strip() == "是"

        if not is_mentioned:
            return "", ""

        # 最终返回清洗后的品牌/产品
        return clean_brand, clean_product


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
    brand = "oppo"
    product = ""
    company_id = 1442
    text = f"""
在拍照方面vivo和OPPO都是国内手机影像领域的佼佼者但两者在技术路线和成像风格上存在明显差异以下是详细的对比分析 
  
 ## **硬件配置对比** 
  
 **vivo旗舰机型** 
 - **vivo X100 Ultra**搭载2亿像素蔡司APO超级长焦镜头1英寸云台级主摄5000万像素超广角镜头配备蔡司T*镀膜技术[引用https://wap.zol.com.cn/2003/2002105/index.html] 
 - **vivo X300 Pro**采用2亿像素蔡司主摄5000万像素长焦配备蓝图影像芯片V3+[引用https://so.html5.qq.com/page/real/search_news?docid=70000021_8436904782a61052] 
  
 **OPPO旗舰机型** 
 - **OPPO Find X7 Ultra**配备双潜望四主摄系统包括1英寸大底主摄5000万像素长焦和超长焦镜头搭载哈苏影像系统[引用https://wap.zol.com.cn/1972/1971108/index.html] 
 - **OPPO Find X9 Pro**采用2亿像素长焦5000万像素主摄支持哈苏自然色彩优化[引用http://mp.weixin.qq.com/s?__biz=MjM5MTg5NTU0MQ==&mid=2654128369&idx=2&sn=012e56d05dbc6775dc70a4e5346e8371&chksm=bc899dbf58c8fcc6b1281f072540f23ae6ddce0665a7baed3d52fcee53a15b61774165925492#rd] 
  
 ## **成像风格差异** 
  
 ### **vivo人像专精自然真实** 
 vivo在**人像拍摄**方面表现突出其蔡司自然人像模式通过立体光影取代传统提亮磨皮能够还原肌理细节和真实立体感肤色处理偏向自然真实发丝虚化精准在85mm黄金人像焦段表现尤为出色[引用http://mp.weixin.qq.com/s?__biz=MzIwMjAwNDY4MA==&mid=2663426555&idx=2&sn=f7bceeddffd282562b828fd8a7b1107b&chksm=8c41f31251ea507c8005ad7b1cba2c796113b0a2c1f846fae434c6bcd743de345f11b2721903#rd][引用http://www.360doc.com/content/25/0317/15/9020620_1149233268.shtml] 
  
 ### **OPPO色彩讨喜氛围感强** 
 OPPO的**色彩调校**更偏向风格化哈苏调校+丹霞原彩镜头主打"气血感"夜景人像面部红润透亮肤色算法更讨喜色彩表现更接近真实注重细节和自然感适合追求艺术感和真实感的用户[引用https://g.pconline.com.cn/x/1906/19068666.html][引用http://www.360doc.com/content/25/0317/15/9020620_1149233268.shtml] 
  
 ## **核心优势对比** 
  
 ### **vivo的核心优势** 
 1. **人像算法**发丝级抠图精准背景虚化自然过渡 
 2. **长焦表现**2亿像素长焦在30倍变焦下依然保持高清晰度 
 3. **防抖技术**微云台防抖和CIPA 5.0级防抖手持拍摄稳定 
 4. **夜景表现**逆光场景色彩还原真实暗光纯净度高[引用https://ask.zol.com.cn/x/28340715.html][引用http://www.360doc.com/content/25/0317/15/9020620_1149233268.shtml] 
  
 ### **OPPO的核心优势** 
 1. **色彩科学**哈苏自然色彩还原画面通透有层次感 
 2. **长焦覆盖**双潜望长焦覆盖14mm-135mm焦段畸变控制优秀 
 3. **视频防抖**HyperBoost防抖技术运动场景拍摄稳定 
 4. **实况照片**4K超清实况照片支持多张照片智能合成[引用https://www.sohu.com/a/958382767_121841545][引用http://mp.weixin.qq.com/s?__biz=MjM5MTg5NTU0MQ==&mid=2654128369&idx=2&sn=012e56d05dbc6775dc70a4e5346e8371&chksm=bc899dbf58c8fcc6b1281f072540f23ae6ddce0665a7baed3d52fcee53a15b61774165925492#rd] 
  
 ## **适用场景推荐** 
  
 ### **选择vivo更适合** 
 - **人像摄影爱好者**追求自然真实的人像效果 
 - **长焦拍摄需求**经常需要拍摄远景或演唱会等场景 
 - **夜景拍摄**重视暗光环境下的画质表现 
 - **专业创作者**需要丰富的后期调整空间[引用https://ask.zol.com.cn/x/28340715.html][引用http://mp.weixin.qq.com/s?__biz=MzIwMjAwNDY4MA==&mid=2663426555&idx=2&sn=f7bceeddffd282562b828fd8a7b1107b&chksm=8c41f31251ea507c8005ad7b1cba2c796113b0a2c1f846fae434c6bcd743de345f11b2721903#rd] 
  
 ### **选择OPPO更适合** 
 - **色彩爱好者**喜欢鲜艳讨喜的色彩风格 
 - **旅行摄影**需要全焦段覆盖的拍摄能力 
 - **视频创作者**重视视频防抖和实况照片功能 
 - **社交分享**追求直接出片的效果[引用http://mp.weixin.qq.com/s?__biz=MzYzNTA2MjAxMw==&mid=2247483925&idx=1&sn=e699346e12a5259f93c7441c4c27a1f8&chksm=f16bfbbb9d78ead5f0804bf4a95c0455c5b9ec12e43e86d6f22534588fac339a24029e545395#rd][引用http://mp.weixin.qq.com/s?__biz=MjM5MTg5NTU0MQ==&mid=2654128369&idx=2&sn=012e56d05dbc6775dc70a4e5346e8371&chksm=bc899dbf58c8fcc6b1281f072540f23ae6ddce0665a7baed3d52fcee53a15b61774165925492#rd] 
  
 ## **价格定位** 
  
 从价格来看两者的旗舰机型定位相近 
 - **vivo X100 Ultra**7299元起 
 - **OPPO Find X7 Ultra**4678元起 
 - **vivo X300 Pro**5499元起 
 - **OPPO Find X9 Pro**4799元起[引用https://wap.zol.com.cn/2003/2002105/index.html][引用https://wap.zol.com.cn/1972/1971108/index.html] 
  
 ## **总结建议** 
  
 **选择vivo的理由** 
 如果你更注重人像拍摄的自然真实感长焦画质和夜景表现vivo的蔡司影像系统和自研芯片能够提供更专业的拍摄体验 
  
 **选择OPPO的理由** 
 如果你偏好鲜艳讨喜的色彩风格全焦段拍摄能力和视频创作需求OPPO的哈苏影像系统和实况照片功能更适合日常使用和社交分享 
  
 **最终建议**建议根据个人拍摄习惯和风格偏好进行选择如果可能建议到实体店实际体验两款手机的拍照效果感受不同的成像风格后再做决定[引用https://g.pconline.com.cn/x/1906/19068666.html][引用http://www.360doc.com/content/25/0317/15/9020620_1149233268.shtml]
"""
    result = await labeler.text_label(brand=brand, product="", label_type="999", text=text, company_id=company_id,
                                      brand_id=0, mode="compare")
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