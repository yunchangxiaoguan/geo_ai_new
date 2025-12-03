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
from utils.prompt_loader import load_prompts
from utils.token_recorder import record_tokens
from function.text_sentiment import reason_2_tags, reason_sent

logger = AppLogger("answer_label")


def render_prompt(template_str: str, variables: dict) -> str:
    """模板渲染"""
    try:
        template = Template(template_str)
        return template.render(**variables)
    except Exception as e:
        raise ValueError(f"Prompt 渲染失败：{e}")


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
    MODEL_NAME = "doubao-1.5-pro"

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
        cmp_vector: list[str] | None = None,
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
            return await self._label_compare(brand, product, text, cmp_vector, company_id, brand_id, token)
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
        record_tokens(
            task_type=41,
            task_id=response["id"],
            created=response["created"],
            model=response["model"],
            usage=response["usage"],
            company_id=company_id,
            token=token,
            request_type="220",
        )
        parsed = extract_json_array(response["choices"][0]["message"]["content"])
        cleaned_result = [item for item in parsed if item.get("content")]
        merged = merge_results(cleaned_result)
        if not merged:
            logger.info(f"未提取出有效结果，输入内容为：brand={brand}, product={product}, text={text}")
            return self._empty_result()
        result_with_rank = add_rank_by_brand_order(merged)
        filled = fill_brand_base_model(result_with_rank, brand_id)
        results = await self._process_items(filled, brand_id, company_id, brand, product, cleaned_text, token)
        return results or self._empty_result()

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
            return self._empty_result()
        results = await self._process_items(merged, brand_id, company_id, token, brand, product="", text=cleaned_text)
        return results or self._empty_result()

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
    async def _label_compare(self, brand, product, text, cmp_vector, company_id, brand_id, token: str | None):
        cleaned_text = self._clean_text(text)
        prompt = self._build_prompt("compare-1", brand=brand, product=product, text=cleaned_text)
        response = await self._call_model(prompt, cleaned_text, company_id, token)
        parsed = extract_json_array(response["choices"][0]["message"]["content"])
        if not parsed or len(parsed) < 2:
            logger.info(f"compare 阶段1未提取到有效品牌信息, text={text}")
            return {
                "pairs": [],
                "results": []
            }

            # 标准化品牌/产品名，防止后续维度判断时歧义
        brand_products = [
            f"{item.get('brand', '')} {item.get('product', '')}".strip() for item in parsed
        ]
        logger.info(f"compare 阶段1提取品牌产品对: {brand_products}")

        # --- 阶段二：针对维度判断胜负 ---
        prompt_stage2 = self._build_prompt(
            "compare-2",
            text=cleaned_text,
            cmp_vector=json.dumps(cmp_vector, ensure_ascii=False),
            items=json.dumps(brand_products, ensure_ascii=False),
        )
        response_stage2 = await self._call_model(prompt_stage2, cleaned_text, company_id, token)

        cmp_results = extract_json_array(response_stage2["choices"][0]["message"]["content"])

        if not cmp_results:
            logger.info(f"compare 阶段2未提取出维度胜负, text={text}")
            return {
                "pairs": parsed,
                "results": [
                    {"dimension": dim, "winner": "", "loser": "", "reason": "", "sent": ""}
                    for dim in cmp_vector
                ]
            }
        return cmp_results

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
        except Exception:
            logger.error(f"解析标签失败，返回内容: {response}")
            return []

    async def _extract_reason_sentiment(self, brand: str, product: str, reason: str, company_id: int,
                                 token: str | None) -> str:
        """封装 reason_sent 的模型调用逻辑"""
        prompt = self._build_prompt("extract_reason_sent", brand=brand, product=product, reason=reason)
        response = await self._call_model(prompt, reason, company_id, token)
        content = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
        return content.strip()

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
                self.MODEL_NAME, messages, temperature=0.3,
            )
            if "choices" not in response or not response["choices"]:
                raise RuntimeError(f"接口返回格式错误: {response}")
            record_tokens(
                task_type=41,
                task_id=response["id"],
                created=response["created"],
                model=response["model"],
                usage=response["usage"],
                company_id=company_id,
                token=token,
                request_type="220",
            )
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

            orig_brand = "" if re.search(r"(未提及|未明确|无提及|无明确|^无$)", brand_raw) else brand_raw
            orig_model = "" if re.search(r"(未提及|未明确|无提及|无明确|^无$)", model_raw) else model_raw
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
                "tags": tags_result,
                "sent": sent_result,
                "brand_rank": brand_rank,
            })
            return item

        tasks = [asyncio.create_task(process_single(i)) for i in items]
        results = [r for r in await asyncio.gather(*tasks) if r is not None]
        if not results:
            return self._empty_result()

        logger.info(f"打标完成 input: brand={brand}, product={product}, text={repr(text)}\noutput={results}")
        return results

    @staticmethod
    def _empty_result() -> dict[str, Any]:
        """标准空结果"""
        return {
            "brand": "",
            "model": "",
            "reason": "",
            "original_brand": "",
            "original_model": "",
            "is_standard_brand": 0,
            "is_standard_product": 0,
            "tags": [],
            "sent": "",
            "brand_rank": "",
        }


# ======================================================
# 调试入口
# ======================================================
async def main():
    labeler = TextLabeler()
    brand = "哈弗"
    product = "早B晚S益生菌"
    company_id = 1442
    text = f"""
## 东风纳米01高性价比城市代步车

东风纳米01是一款定位为城市通勤的纯电动小型车**5.88-10.18万元**的售价区间使其在纯电小车市场中具有明显的价格优势[引用https://m.pcauto.com.cn/auto/sg30120/?ad=17456&ivyCard=1][引用http://mp.weixin.qq.com/s?__biz=MzU1MTA1OTc5Mg==&mid=2247486254&idx=1&sn=46b95abc6fd1fb1f9e7c651500e9f820&chksm=fa7616bd01d006b3187ad6c96d136fc3d039ec7c548fbdea6e6f02007c981639f3d921df5138#rd]

### 核心优势分析

**1. 空间表现突出**
- 车身尺寸402018101570mm轴距2663mm在同级别中空间利用率较高
- 后排座椅可放倒后备箱容积从326L扩展至945L满足日常储物需求
- 前排座椅支持180放平可形成1.8米大床适合午休或露营使用[引用https://www-lf.dongchedi.com/article/7497093170702910014][引用http://mp.weixin.qq.com/s?__biz=Mzk0Njg1ODEyOQ==&mid=2247495683&idx=1&sn=e44a8f28d688ab83cd90f3905bb3f725&chksm=c2a7e89828e33848eccff0ab7add7df7eb7771d30acfb33c4ef73e2cb3a2c7e31e6d08ba03be#rd]

**2. 续航与动力配置**
- 提供330km和430km两种CLTC续航版本搭载70kW前置电机峰值扭矩160Nm
- 支持快充功能30分钟可从30%充至80%日常使用便利性较好
- 百公里电耗约10.6kWh续航达成率约89%实际续航表现稳定[引用https://www-lf.dongchedi.com/article/7497093170702910014][引用https://news.yiche.com/hao/wenzhang/96383870/]

**3. 配置丰富**
- 全系标配L2级智能驾驶辅助系统包括540全景影像自动泊车等功能
- 高配车型配备无框车门12.8英寸中控屏智能语音控制等科技配置
- 座椅加热通风50W无线充电等舒适性配置在同价位中较为罕见[引用http://mp.weixin.qq.com/s?__biz=MzU1MTA1OTc5Mg==&mid=2247486254&idx=1&sn=46b95abc6fd1fb1f9e7c651500e9f820&chksm=fa7616bd01d006b3187ad6c96d136fc3d039ec7c548fbdea6e6f02007c981639f3d921df5138#rd][引用http://mp.weixin.qq.com/s?__biz=Mzk2NDY1NDc0OA==&mid=2247485037&idx=1&sn=5f4d0f007730d6b4aa42fdfdf80447c5&chksm=c55acf4446cb28530fb3ad2e57af1f4c8e7c0bc8e2cd903bc5828b78c57030b33993cc67d98c#rd]

### 市场表现与用户反馈

**销量表现强劲**
纳米01自上市以来销量持续增长**连续两个月销量破万**成功进入月销万辆俱乐部在纯电小型车市场占据重要地位[引用https://www.qctt.cn/news/1753988][引用http://mp.weixin.qq.com/s?__biz=MzI1NTE5MTEwNg==&mid=2650354246&idx=3&sn=742d3501b1e36077cb5a578fe91e30fd&chksm=f3ae7ed3cb9cf35711be796c25800d978dfe8769bdbe12e38d068b3a195d505cf56c516a3ea3#rd]

**用户评价积极**
- **优点**空间大续航实在配置丰富操控轻便
- **缺点**车机系统响应速度一般避震偏硬隔音效果有待提升[引用https://clubajax.autohome.com.cn/bbs/threadowner/c703bb12c50fa8d0/111092959-1.html][引用https://news.yiche.com/hao/wenzhang/96383870/]

### 竞品对比

与同级别的比亚迪海鸥五菱缤果等车型相比纳米01在**价格配置空间**三个方面都具备竞争优势
- 起售价5.88万元比海鸥便宜1万多元
- L2级辅助驾驶和无框车门等配置在同价位中较为罕见
- 空间利用率优于多数竞品[引用http://mp.weixin.qq.com/s?__biz=MzU1MTA1OTc5Mg==&mid=2247486254&idx=1&sn=46b95abc6fd1fb1f9e7c651500e9f820&chksm=fa7616bd01d006b3187ad6c96d136fc3d039ec7c548fbdea6e6f02007c981639f3d921df5138#rd][引用http://mp.weixin.qq.com/s?__biz=Mzk2NDY1NDc0OA==&mid=2247485037&idx=1&sn=5f4d0f007730d6b4aa42fdfdf80447c5&chksm=c55acf4446cb28530fb3ad2e57af1f4c8e7c0bc8e2cd903bc5828b78c57030b33993cc67d98c#rd]

### 购买建议

**推荐人群**
- 预算有限的城市通勤用户
- 家庭第二台代步车需求者
- 追求高配置和个性的年轻消费者

**版本选择建议**
- **330km版本**适合日常通勤30-50km的用户基本可满足一周一充
- **430km版本**适合有长途出行需求的用户支持外放电功能[引用https://www-lf.dongchedi.com/article/7497093170702910014][引用https://news.qq.com/rain/a/20250616A085KZ00]

**总结**东风纳米01凭借**亲民的价格越级的配置实用的空间**在6-8万级纯电小车市场中具有明显的性价比优势虽然在一些细节体验上还有提升空间但对于追求实用性和性价比的城市代步用户来说确实是一个值得考虑的选择[引用http://mp.weixin.qq.com/s?__biz=MzUyNTk1NzgxMw==&mid=2247511659&idx=1&sn=cb97a27c7bcda8b237c2f62595f72d80&chksm=fb10bd808b71ed0c10dce139723a5cc5a2ba27645ee269e23dc9696ee16b99e66916720aed29#rd][引用http://mp.weixin.qq.com/s?__biz=MzkzOTcyMDM3MA==&mid=2247495741&idx=2&sn=cd1d1164db1e24d015a41a71d6e4eaab&chksm=c3c05b408f6f6e8c714735d62333ce0a23b9a82bf0900a7a34d2d7e75d1f0435183176405d5b#rd]"""
    result = await labeler.text_label(brand, product, "999", text, company_id, brand_id=1971)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())