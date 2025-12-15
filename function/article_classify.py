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
- 品牌、产品有序号；
- 出现评分内容。

---

### **体验分享**
- 个人使用产品或服务后分享经验和感受。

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
- 围绕某个需求或者使用场景，给出相应建议、产品推荐； 
- 标题包含“攻略”“指南”“选购要点”“如何选购”“避雷”“避坑”等类型关键词。

---

### **商业分析**
- 客观分析品牌/企业经营状况；
- 标题含“XX分析报告”“调研报告”等形式。

---

### **消费投诉**
- 投诉类信息。

---

### **品牌宣发**
- 公司、品牌荣誉内容；
- 产品官方说明文档。

---

### **百科词条**
- 标题中必须包含“百科”, “baike”字样。

---

### 输出要求
- 只能输出最匹配的一个类型名（key）。  
- 如果没有符合的类型，可输出为 **其他**。  
- 禁止输出任何额外内容。"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}, 摘要：{summary}"}
    ]

    try:
        response = await client.call_model(
            model_name="qwen3-4b-Instruct",
            messages=messages,
            temperature=0.7,
            top_k=20,
            top_p=0.8,
            max_tokens=50
        )

        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            first_article_type = response["choices"][0]["message"]["content"]
            final_article_type = map_article_type(first_article_type)
            if final_article_type == "其他":
                article_sent = await _article_sent(brand, title, summary, company_id)
                brand_result = "无"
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
        "type": "其他",
        "brand": "无",
        "sent": "1"
    }


async def _article_brand_extract(
        title: str, summary: str, article_type: str, company_id: str, token: Optional[str] = None
):
    article_type_map = {
"排行榜": "提取首个出现的品牌名",
"体验分享": "提取首个出现的品牌名",
"测评比较": "提取首个出现的品牌名",
"产品详解": "提取产品对应的品牌名",
"攻略指南": "提取首个出现的品牌名",
"商业分析": "提取首个出现的品牌名",
"消费投诉": "提取首个出现的品牌名",
"品牌宣发": "提取首个出现的品牌名",
"百科词条": "提取首个出现的品牌名"
}

    template = load_prompts(prompt_type="article")
    prompt = render_prompt(template.get("article_brand_extract"), variables={"article_type": article_type_map[article_type]})

    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"标题：{title}, 摘要：{summary}"}
    ]

    try:
        response = await client.call_model(
            model_name="qwen3-4b-Instruct",
            messages=messages,
            temperature=0.7,
            top_k=20,
            top_p=0.8,
            max_tokens=50
        )

        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            result = response["choices"][0]["message"]["content"]
            if result == "无":
                final_result = result
                return final_result

            # 对提取结果的检查
            check_prompt = f"""品牌名定义：品牌名是明确具体、唯一、可指认的商业品牌实体，通常对应某一家公司或某一明确的商品/商品系列。
合格的品牌名要求：
1. 不能是产品名；
2. 要保证脱离文本只看名字就能和品牌实体对应起来。
            
基于以上定义和要求，请分析判断从以下内容中提取到的品牌名是否正确：
标题：{title}
摘要：{summary}
提取到的品牌名：“{result}”

先说“是”或“否”再给理由"""
            messages = [
                {"role": "system", "content": check_prompt},
            ]

            check_response = await client.call_model(
                model_name="qwen3-4b-Instruct",
                messages=messages,
                temperature=0.7,
                top_k=20,
                top_p=0.8,
                max_tokens=2
            )
            print(check_response["choices"][0]["message"]["content"])

            if "否" in check_response["choices"][0]["message"]["content"]:
                final_result = "无"
            else:
                # TODO 此处计划新增 brand_code
                standardized_result = await name_standard_local(result)
                final_result = standardized_result.get("final_brand", "")
            return final_result
    except Exception as e:
        logger.error(f"文章提取品牌调用模型失败，错误: {e}")
        return "无"


async def _article_sent(brand: str, title: str, summary: str, company_id: str, token: Optional[str] = None):
    prompt = f"""## 任务
从品牌传播和舆情治理的角度分析输入的标题和摘要对“{brand}”的情感，正面输出0，中性输出1，负面输出2。

### 情感定义：
- 正面：传递正面情感，对于品牌有积极影响。
- 中性：客观描述，或者内容为说明书、运维手册类内容，对于品牌形象无影响，。
- 中性：文本未提及品牌主体`{brand}`。
- 负面：主观表达不满、失望或指责，对于品牌有负面影响。

### 要求：
1. 你只能从“0、1、2”这三个数字中选择一个数字输出；
2. 如果提及内容中出现关于品牌主体`{brand}`的负面内容，必须输出2；
3. 禁止输出其他多余内容。"""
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
        return "1"


async def main():
    brand = "美的"
    title = "从平价到顶级——保姆级面霜攻略"
    summary = f"""
"
 预告了好久的面霜合集终于被我码出来了，可能是这几年写的合集太多，林林总总攒下来不少产品，所以也是没想到一总结居然出来这么多，虽然很多都是写过的，但里边我还是放了很多新品跟超级冷门的彩蛋等大家去发掘，那废话就不多说，直接开始吧~ 
 
 
 平价篇 
 
 BM肌活糙米焕活柔肤霜 
 关键词：轻质保湿、抗氧化 
 保湿度：★★★☆ 
 推荐指数：★★★★ 
 难得有一款专门给油皮设计的面霜。 
 其实油皮排斥面霜除了本身可能会带来的过润感之外，大部分面霜中的高"
"""
    company_id = "1442"
    result = await article_classify(brand, title, summary, company_id)
    # result2 = await article_brand_extract(title, summary, result, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())