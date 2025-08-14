import asyncio
import uuid
from typing import List, Dict, Any, Tuple

import pandas as pd

from function.answer_label import TextLabeler


async def process_row(
    index: int,
    row: pd.Series,
    labeler: TextLabeler,
    semaphore: asyncio.Semaphore
) -> Tuple[int, List[Dict[str, Any]]]:
    async with semaphore:
        q_id = row["q_id"]
        model_platform = row["model_platform"]
        answer = row["answer"]
        answer_uuid = str(uuid.uuid4())

        try:
            result = await labeler.text_label("telephone", answer)
        except Exception as e:
            print(f"[ERROR] q_id={q_id}, 错误: {e}")
            return index, []

        output_rows = []
        for item in result:
            tags = item.get("tags", [])[:6]
            tags_padded = tags + [""] * (6 - len(tags))

            output_rows.append({
                "q_id": q_id,
                "answer": answer,
                "model_platform": model_platform,
                "phone_model": item.get("phone_model", ""),
                "phone_brand": item.get("phone_brand", ""),
                "reason": item.get("reason"),
                "tag1": tags_padded[0],
                "tag2": tags_padded[1],
                "tag3": tags_padded[2],
                "tag4": tags_padded[3],
                "tag5": tags_padded[4],
                "tag6": tags_padded[5],
                "uuid": answer_uuid,
                "index": index  # 用于后续排序
            })

        return index, output_rows


async def main_async(input_path: str, output_path: str, concurrency: int = 30):
    df = pd.read_excel(input_path)
    labeler = TextLabeler()
    semaphore = asyncio.Semaphore(concurrency)

    tasks = [
        process_row(idx, row, labeler, semaphore)
        for idx, row in df.iterrows()
    ]

    results = await asyncio.gather(*tasks)

    # 按 index 排序，合并所有输出行
    sorted_outputs = []
    for _, rows in sorted(results, key=lambda x: x[0]):
        sorted_outputs.extend(rows)

    output_df = pd.DataFrame(sorted_outputs)
    output_df.drop(columns=["index"], inplace=True)
    output_df.to_excel(output_path, index=False)
    print(f"已写入：{output_path}")


def run(input_path: str, output_path: str):
    asyncio.run(main_async(input_path, output_path))


if __name__ == "__main__":
    # 示例路径，按需修改
    run("/Users/xiaoxiao/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/Q601783994_e1a7/msg/file/2025-07/geo_question_answer_info_202507041837.xlsx",
        "/Users/xiaoxiao/Downloads/output_labeled.xlsx")