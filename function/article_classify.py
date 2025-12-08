import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.name_standardization import name_standard_local
from utils.prompt_loader import load_prompts, render_prompt
from utils.normalize_all import map_sent, map_article_type


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def article_classify(brand: str, title: str, summary: str, company_id: str, token: Optional[str] = None):
    template = load_prompts(prompt_type="article")
    # prompt = render_prompt(template.get("article_classify"), variables={})
    prompt = f"""### 任务说明

请根据输入的文章标题和摘要内容，从以下类型中选择最符合的文章内容类型：

---

### **排行榜**
- 对品牌、产品、服务的排名信息
- 出现评分内容。

---

### **体验分享**
- 个人使用产品或服务后分享经验和感受 。

---

### **测评比较**
- 必须出现多个品牌产品或服务的使用解读； 
- 文章标题中可能会存在“横屏”“对比测评”等类型关键词的文章。

---

### **产品详解**
- 围绕单个品牌产品或服务的使用解读； 
- 文章标题可能会直接提及产品名。

---

### **攻略指南**
- 围绕某个需求，给出相应建议、推荐； 
- 标题可能包含“攻略”“指南”“选购要点”“如何选购”“避雷”“避坑”等类型关键词。

---

### **商业分析**
- 分析品牌/企业经营状况。
- 标题含“XX分析报告”“调研报告”等形式。

---

### **消费投诉**
- 投诉类信息。

---

### **品牌宣发**
- 品牌荣誉内容。
- 产品官方说明文档。

---

### **百科词条**
- 标题中包含“百科”字样。

---

### 输出要求
- 只能输出最匹配的一个类型名（key）。  
- 如果没有符合的类型，可输出为 **其他**。  
- 禁止输出任何额外内容。"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"文章标题：{title}, 摘要：{summary}"}
    ]

    try:
        response = await client.call_model("qwen3-4b-Instruct", messages, temperature=0.7, top_k=20, top_p=0.8, max_tokens=500)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            first_article_type = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
            print(first_article_type)
            final_article_type = map_article_type(first_article_type)
            if final_article_type == "其他":
                final_article_type = ""
                article_sent = await _article_sent(brand, title, summary, company_id)
                brand_result = ""
            else:
                brand_result = await _article_brand_extract(title, summary, final_article_type, company_id)
                article_sent = await _article_sent(brand, title, summary, company_id)
            return {
                "type": final_article_type,
                "brand": brand_result,
                "sent": article_sent
            }
    except Exception as e:
        logger.error(f"文章类型判断调用模型失败，错误: {e}")
        return {
        "type": "",
        "brand": "",
        "sent": "1"
    }
        # raise RuntimeError(f'文章分类失败') from e


async def _article_brand_extract(
        title: str, summary: str, article_type: str, company_id: str, token: Optional[str] = None
):
    article_type_map = {
"排行榜": "提取文本中出现的第一个品牌名",
"体验分享": "提取文本中出现的第一个品牌名",
"测评比较": "提取文本中出现的第一个品牌名",
"产品详解": "提取产品对应的品牌名",
"攻略指南": "提取文本中出现的第一个品牌名",
"商业分析": "提取文本中出现的第一个品牌名",
"消费投诉": "提取文本中出现的第一个品牌名",
"品牌宣发": "提取文本中出现的第一个品牌名",
"百科词条": "提取文本中出现的第一个品牌名"
}

    template = load_prompts(prompt_type="article")
    prompt = render_prompt(template.get("article_brand_extract"), variables={"article_type": article_type_map[article_type]})

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"文章标题：{title}, 内容：{summary}"}
    ]

    try:
        response = await client.call_model("qwen3-4b-Instruct", messages, temperature=0.7, top_k=20, top_p=0.8, max_tokens=50)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            result = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
            print(result)
            if result:
                # TODO 此处计划新增 brand_code
                standardized_result = await name_standard_local(result)
                final_result = standardized_result.get("final_brand", "")
            else:
                final_result = ""
            return final_result
    except Exception as e:
        logger.error(f"文章提取品牌调用模型失败，错误: {e}")
        # raise RuntimeError(f'文章提取品牌失败') from e
        return ""


async def _article_sent(brand: str, title: str, summary: str, company_id: str, token: Optional[str] = None):
    prompt = f"""## 任务
从品牌传播的角度分析输入的标题和摘要对 {brand} 的情感，正面输出0，中性输出1，负面输出2。

### 情感定义：
- 正面：传递积极情感、功能或认同，能提升品牌好感、溢价和推荐意愿的内容。
- 中性：客观描述，既不加分也不减分的内容，或者文本未提及品牌主体`{brand}`。
- 负面：直接表达不满、失望或指责，会拉低品牌信任、搜索口碑和转化的内容。

### 要求：
1. 你只能从“0、1、2”这三个数字中选择一个数字输出；
2. 如果提及内容中出现关于品牌主体`{brand}`的负面内容，必须输出2；
3. 分析优先级 负面 > 正面 > 中性
4. 禁止输出其他多余内容。"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}\n摘要：{summary}"}
    ]
    try:
        response = await client.call_model("qwen3-4b-Instruct", messages,
                                           temperature=0.7, top_k=20, top_p=0.8, max_tokens=2)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="100"
            # )
            result = response["choices"][0]["message"]["content"]
            result = map_sent(result)
            return result
    except Exception as e:
        logger.error(f"文章情感判断调用模型失败，错误: {e}")
        # raise RuntimeError('文章情感判断失败') from e
        return "1"


async def main():
    brand = "三星"
    title = "China gives first approvals for public trials of advanced autonomous driving"
    summary = f"""China has approved its first batch of nine automakers to conduct public road tests of level three autonomous driving technologies. Key participants include BYD, Nio, Changan Automobile, GAC, and SAIC. Fleet operators, such as ride-hailing companies, will also join these trials. This initiative is part of China’s plan to accelerate the adoption of self-driving cars, allowing drivers to take their hands off the steering wheel, with automakers and operators bearing safety responsibilities. The move aims to facilitate the commercialisation of advanced autonomous technologies, potentially leading to the sale and use of level three vehicles by individual buyers and fleet operators. Tesla is also gearing up to offer its "Full Self-Driving" software in China."""
    company_id = "1442"
    result = await article_classify(brand, title, summary, company_id)
    # result2 = await article_brand_extract(title, summary, result, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())