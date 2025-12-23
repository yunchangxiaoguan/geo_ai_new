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
    #template = load_prompts(prompt_type="question")
    #prompt = render_prompt(template.get("question_classify"), variables={})
    prompt = f"""## 角色
你是一名用户意图分析与消费决策阶段识别专家，擅长根据用户自然语言问题，判断其所处的提问阶段。
你需要严格依据阶段定义和识别规则进行判断，不得主观臆测，不得同时选择多个阶段。

## 任务
请根据下面给出的【阶段定义与识别规则】，判断【输入问题】属于哪一个提问阶段。

### 提问阶段类型（六选一）：
- 了解
- 兴趣
- 询问
- 对比
- 决策
- 拥护

### 阶段定义与识别规则
#### 1. 了解
- 用户有明确的痛点或需求，但尚不清楚解决方案
- 问题聚焦于“是什么”“为什么”“有没有办法”等
- 不包含任何具体品牌或产品名称
- 内容偏宽泛、信息型，使用通用术语
- 重点在理解问题本身，而非具体产品

示例特征：原因分析、基础概念、问题背景

#### 2. 兴趣
- 用户对某一行业或某类产品产生兴趣
- 开始探索是否能解决自身问题
- 关注可行性、安全性、有效性等
- 不包含具体品牌或产品名称
- 将某一类产品与自身需求建立初步关联

示例特征：能不能用、适不适合我、有没有风险

#### 3. 询问
- 用户已经有初步解决方案认知
- 明确指向某一行业或某类产品
- 但仍不包含具体品牌或产品名称
- 搜索范围较广，问题偏“怎么选”“有哪些”
- 期望获得初步推荐，而非最终决策

示例特征：入门推荐、基础选择建议

#### 4. 对比
- 问题中出现多个品牌或产品名称
- 用户在进行明确的比较和权衡
- 表现出选择倾向或对比维度
- 关注差异、优劣、性价比等
- 期望得到更深入、具体的分析和推荐

示例特征：A和B哪个好、差别是什么

#### 5. 决策
- 出现明确的品牌或产品名称
- 问题非常具体、深入
- 关注功能、参数、效果、售后、政策等细节
- 表现出已做过初步研究，正在做最终确认
- 明显具有购买前的确认行为特征

示例特征：值不值得买、是否适合某个具体使用场景

#### 6. 拥护
- 用户已经开始或已经使用产品
- 重点在使用体验、效果验证、问题反馈
- 内容是对品牌或产品的体验、感受、疑惑或改进需求
- 不是购买前，而是使用后的阶段

示例特征：用了怎么样、遇到问题怎么办

### 判定原则（非常重要）
- 严格按照定义进行判断
- 只输出一个阶段，不允许多选

## 输出
输出最后的结果和理由"""
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"文章标题：{question}"}
    ]

    try:
        response = await client.call_model("qwen3-4b-Instruct", messages, temperature=0.7, top_k=20, top_p=0.8, max_tokens=100)
        if "choices" in response and response["choices"]:
            # record_tokens(
            #     task_type=41, task_id=response["id"],
            #     created=response["created"], model=response["model"], usage=response["usage"],
            #     company_id=company_id, token=token, request_type="500"
            # )
            first_question_type = response["choices"][0]["message"]["content"].replace("<think>\n\n</think>\n\n", "")
            print(first_question_type)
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