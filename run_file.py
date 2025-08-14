import asyncio
import json
import re

import pandas as pd
from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from function.search_online import OnlineSearcher
from function.answer_label import TextLabeler
from utils.uuid_creater import get_question_uuid

# 清洗非法字符
_illegal_characters_re = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

def sanitize(value):
    if isinstance(value, str):
        return _illegal_characters_re.sub("", value)
    return value

# 异步查询任务
def flatten_tags(tags):
    tags = tags[:6] if isinstance(tags, list) else []
    while len(tags) < 6:
        tags.append("")
    return tags

async def query_question(index, row_dict, question, searcher, sem):
    async with sem:
        result = await searcher.search_assistant(question)
        uuid = get_question_uuid(question)
        return index, row_dict, uuid, result

# 主处理函数
async def process_excel(input_path: str, output_path: str, max_concurrency: int = 10):
    df = pd.read_excel(input_path)
    required_cols = ["序号", "问题层级", "问题类型", "主要条件", "具体问题"]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"缺少列：{col}")

    searcher = OnlineSearcher()
    labeler = TextLabeler()
    sem = asyncio.Semaphore(max_concurrency)

    tasks = []
    empty_rows = []

    for idx, row in df.iterrows():
        row_dict = row.to_dict()
        question_raw = row_dict.get("具体问题", "")
        if pd.isna(question_raw) or str(question_raw).strip() == "":
            empty_rows.append((idx, row_dict))
        else:
            question = str(question_raw).strip()
            tasks.append(query_question(idx, row_dict, question, searcher, sem))

    results = await asyncio.gather(*tasks)
    results = [(idx, row_dict, uuid, result) for idx, row_dict, uuid, result in results]
    all_rows = results + [(idx, row_dict, None, None) for idx, row_dict in empty_rows]
    all_rows.sort(key=lambda x: x[0])

    # 创建工作簿和表
    wb = Workbook()
    ws_base = wb.active
    ws_base.title = "Base"
    ws_answer = wb.create_sheet("Answer")
    ws_search = wb.create_sheet("SearchData")
    ws_label = wb.create_sheet("Tag")

    ws_base.append(required_cols + ["uuid"])
    ws_answer.append(["uuid", "answer"])
    ws_search.append(["uuid", "url", "source_type", "site_name", "title", "summary", "publish_time", "auth_info", "auth_score", "rel_info", "rel_score", "freshness_info", "freshness_score", "author_name"])
    ws_label.append(["uuid", "phone_model", "reason", "tag1", "tag2", "tag3", "tag4", "tag5", "tag6"])

    for idx, row_dict, uuid, result in all_rows:
        base_values = [sanitize(row_dict.get(col, "")) for col in required_cols]
        ws_base.append(base_values + [uuid or ""])

        if uuid is None or result is None:
            continue

        if isinstance(result, str):
            ws_answer.append([uuid, sanitize(result)])
            continue

        answer = result.get("answer", "")
        ws_answer.append([uuid, sanitize(answer)])

        for item in result.get("search_data", []):
            ws_search.append([
                uuid,
                sanitize(item.get("url", "")),
                sanitize(item.get("source_type", "")),
                sanitize(item.get("site_name", "")),
                sanitize(item.get("title", "")),
                sanitize(item.get("summary", "")),
                sanitize(item.get("publish_time", "")),
                sanitize(item.get("auth_info", "")),
                sanitize(item.get("auth_score", "")),
                sanitize(item.get("rel_info", "")),
                sanitize(item.get("rel_score", "")),
                sanitize(item.get("freshness_info", "")),
                sanitize(item.get("freshness_score", "")),
                sanitize(item.get("author_name", ""))
            ])

        try:
            label_json = await labeler.text_label(answer)
            label_data = json.loads(label_json)
            for item in label_data:
                phone = sanitize(item.get("phone_model", ""))
                reason = sanitize(item.get("reason", ""))
                tags = flatten_tags(item.get("tags", []))
                ws_label.append([uuid, phone, reason] + tags)
        except Exception as e:
            print(f"打标失败 uuid={uuid}: {e}")

    for sheet in [ws_base, ws_answer, ws_search, ws_label]:
        for col in sheet.columns:
            max_len = max(len(str(c.value)) if c.value else 0 for c in col)
            col_letter = get_column_letter(col[0].column)
            sheet.column_dimensions[col_letter].width = min(max_len + 4, 50)

    wb.save(output_path)
    print(f"多表处理完成：{output_path}")

# 入口调用
if __name__ == "__main__":
    asyncio.run(
        process_excel(
            input_path="/Users/xiaoxiao/工作/舆情大模型/20250701-GEO产品调研/问题清单_手机全.xlsx",
            output_path="/Users/xiaoxiao/工作/舆情大模型/20250701-GEO产品调研/问题清单_手机全_res.xlsx",
            max_concurrency=10
        )
    )