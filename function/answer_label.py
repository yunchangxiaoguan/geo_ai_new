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

            orig_brand = "" if re.search(r"(未提及|未明确|无提及|无明确|未知|^无$)", brand_raw) else brand_raw
            orig_model = "" if re.search(r"(未提及|未明确|无提及|无明确|未知|^无$)", model_raw) else model_raw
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
    product = ""
    company_id = 1442
    text = f"""
    东风奕派007+是一款15万级的新能源车型限时焕新价13.99万元起凭借其越级配置多元动力选择以及可靠品质对于特定需求的消费者来说是值得购买的[引用:https://chejiahao.m.autohome.com.cn/info/24255744?isfrom=pc]具体分析如下[引用:https://chejiahao.m.autohome.com.cn/info/24255744?isfrom=pc]
- **智能配置越级**在同价位车型中奕派007+全系标配禾赛科技ATX激光雷达与高通骁龙8295P芯片激光雷达让智能辅助驾驶系统感知更精准为高速NOA跨层记忆泊车等功能及未来OTA升级奠定基础8295P芯片算力强劲确保车机系统流畅运行支持双AI大模型语音助手等复杂应用
- **动力选择多元**该车提供纯电与增程两种动力纯电版四驱车型零百加速可达3秒级性能强劲后驱版本百公里电耗低至12.6kWh最长续航650公里使用成本低增程版纯电续航308公里可满足日常通勤零油耗需求综合续航1308公里消除长途出行里程焦虑
- **设计美观时尚**车辆采用大道至简的设计哲学荣获红点设计奖低趴轿跑姿态无框车门随速升降电动尾翼以及丰富的灯语系统既符合年轻一代对个性与科技美学的追求又兼具空气动力学性能
- **安全性能出色**奕派007+荣膺C-NCAP五星安全认证乘员保护得分率高达93.78%车身高强度钢占比71.5%热成型钢占比20.3%搭配一体式激光拼焊门环被动安全防护出色其马赫动力电池经过远超国家标准的极限安全测试底部有三重防护结构安全可靠
- **品质保障有力**官方称车辆经历了总里程超300万公里的各类极端工况耐久测试确保10年30万公里的长效可靠性并且提供整车及三电系统终身质保消除了用户对后期维修费用的顾虑此外车内采用环保低VOC材料配备风净座舱2.0系统获得五星健康车认证驾乘环境健康舒适

**避坑提示**注意"终身质保"的隐藏条款多数品牌限定首任车主+非营运+全程4S店保养且不包含电池容量衰减[引用http://mp.weixin.qq.com/s?__biz=Mzk5MDMyNTQ3Ng==&mid=2247484474&idx=1&sn=f415efa503e3b7903f4730332ae57f03&chksm=c4488347d25e66fe2e256c07b067704dfb570611c2f2e54d1d2f2de2275a19907b6989f5bae6#rd]

10万级SUV市场已经进入"技术普惠"阶段消费者能够以更合理的价格获得更优质的产品建议根据日常通勤距离充电条件家庭出行需求等因素结合试驾体验做出选择[引用http://mp.weixin.qq.com/s?__biz=Mzk5MDMyNTQ3Ng==&mid=2247484474&idx=1&sn=f415efa503e3b7903f4730332ae57f03&chksm=c4488347d25e66fe2e256c07b067704dfb570611c2f2e54d1d2f2de2275a19907b6989f5bae6#rd]
    """
    result = await labeler.text_label(brand, product, "999", text, company_id, brand_id=1971)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())