import asyncio
import logging
from typing import Optional

from config.client import ModelClient
from utils.token_recorder import record_tokens
from utils.prompt_loader import load_prompts, render_prompt
from utils.normalize_all import map_question_type


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

client = ModelClient()
async def question_classify(question: str, company_id: str):
    # template = load_prompts(prompt_type="question")
    # prompt = render_prompt(template.get("question_classify"), variables={})
    prompt1 = f"判断题：问题中是否出现了具体的品牌或产品名字？品类不算具体名字\n A:是\nB:否\n仅输出结果。"
    prompt2 = f"判断题：问题中是否只出现了1个具体的品牌或产品名字？\n A:是\nB:否\n仅输出结果。"
    prompt3 = f"判断题：问题是否为使用后提出的？\n A:是\nB:否\n仅输出结果。"
    prompt4 = f"判断题：问题中用户是否只是寻求具体的品牌产品推荐，但未做最终锁定？\n A:是\nB:否\n仅输出结果。"
    prompt5 = f"判断题：问题中是否是寻求行业或品类级别的信息需求？\n A:是\nB:否\n仅输出结果。"
    prompt6 = f"判断题：问题是否集中在需求、痛点、概念理解或寻求解决办法？\n A:是\nB:否\n仅输出结果。"
    res1 = await _get_result(prompt1, question, company_id)
    result = ""
    if "A" in res1:
        res2 = await _get_result(prompt2, question, company_id)
        if "A" in res2:
            res3 = await _get_result(prompt3, question, company_id)
            if "A" in res3:
                result = "拥护"
            if "B" in res3:
                result = "决策"
        if "B" in res2:
            result = "对比"
    if "B" in res1:
        res4 = await _get_result(prompt4, question, company_id)
        if "A" in res4:
            result = "询问"
        if "B" in res4:
            res5 = await _get_result(prompt5, question, company_id)
            if "A" in res5:
                result = "兴趣"
            if "B" in res5:
                res6 =await _get_result(prompt6, question, company_id)
                if "A" in res6:
                    result = "了解"
    return {"type": result}


async def _get_result(prompt: str, text: str, company_id: str):
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"问题：{text}"}
    ]
    try:
        response = await client.call_model("qwen3-4b-Instruct", messages, temperature=0.7, top_k=20, top_p=0.8,
                                       max_tokens=1000)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            result = response["choices"][0]["message"]["content"]
            return result
        else:
            return None
    except Exception as e:
        logger.error(f"问题类型判断调用模型失败，错误: {e}")
        return None




async def main():
    brand = "brand"
    title = "用友网络科技股份有限公司[成立于北京的企业云服务与软件提供商]_百科"
    summary = f"""123 123"""
    question = "高途、学而思和新东方哪个好"
    company_id = "1442"
    result = await question_classify(question, company_id)
    # result2 = await article_brand_extract(title, summary, result, company_id)
    print(result)

if __name__ == "__main__":
    asyncio.run(main())