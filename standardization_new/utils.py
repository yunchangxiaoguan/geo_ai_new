import os
import json
import csv
from dataclasses import asdict
from datetime import datetime
import logging

# 文本清洗
def convert_string(text: str) -> str:
    digit_to_chinese = {'0':'零','1':'一','2':'二','3':'三','4':'四','5':'五','6':'六','7':'七','8':'八','9':'九'}
    return ''.join(digit_to_chinese.get(c, c.lower() if c.isalpha() else c) for c in text)

# 文本清洗
def normalize_text(text: str) -> str:
    if not text:
        return ""
    return convert_string(text.strip())

#验证数据是否有缺失
def validate_dataframe(df, required_columns, logger: logging.Logger, data_type: str):
    if df.empty:
        raise ValueError(f"{data_type} 数据为空")
    missing = [col for col in required_columns if col not in df.columns]
    if missing:
        logger.warning(f"{data_type} 缺少列: {missing}")
        logger.info(f"可用列: {df.columns.tolist()}")

def get_output_filename(base_path: str, extension: str, max_file_size_mb: int, backup_enabled: bool, logger: logging.Logger):
    filename = f"{base_path}.{extension}"
    if os.path.exists(filename) and os.path.getsize(filename) / (1024 * 1024) > max_file_size_mb:
        if backup_enabled:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{base_path}_{timestamp}.{extension}"
            os.rename(filename, backup_filename)
            logger.info(f"文件轮转: {filename} -> {backup_filename}")
    return filename

def save_result(result, config, logger: logging.Logger):
    filename = get_output_filename(config.output_file, config.output_format, config.max_file_size_mb, config.backup_enabled, logger)
    if config.output_format == "jsonl":
        with open(filename, 'a', encoding='utf-8') as f:
            json.dump(asdict(result), f, ensure_ascii=False)
            f.write('\n')
    elif config.output_format == "csv":
        fieldnames = result.__dataclass_fields__.keys()
        file_exists = os.path.exists(filename)
        with open(filename, 'a', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            row_data = asdict(result)
            row_data['process_steps'] = json.dumps(row_data['process_steps'], ensure_ascii=False)
            row_data['confidence_scores'] = json.dumps(row_data['confidence_scores'], ensure_ascii=False)
            writer.writerow(row_data)
    elif config.output_format == "json":
        results = []
        if os.path.exists(filename):
            with open(filename, 'r', encoding='utf-8') as f:
                results = json.load(f)
        results.append(asdict(result))
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)