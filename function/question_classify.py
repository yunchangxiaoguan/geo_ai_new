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
async def question_classify(question: str, company_id: str, token: Optional[str] = None):
    template = load_prompts(prompt_type="question")
    prompt = render_prompt(template.get("question_classify"), variables={})
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"文章标题：{question}"}
    ]

    try:
        response = await client.call_model("qwen3-4b-Instruct", messages, temperature=0.7, top_k=20, top_p=0.8, max_tokens=100)
        print(response)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            first_question_type = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
            final_question_type = map_question_type(first_question_type)

            return {
                "type": final_question_type
            }
    except Exception as e:
        logger.error(f"问题类型判断调用模型失败，错误: {e}")
        return {
        "type": ""
    }
        # raise RuntimeError(f'文章分类失败') from e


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