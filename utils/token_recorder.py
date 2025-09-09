# utils/token_recorder.py
import json

import requests

from utils.log_recorder import check_log_file, create_logger

token_record_logger = create_logger('token_record')

def log_token_usage(task_type, task_id: str, model: str, usage: dict):
    token_record_logger.info(
        f"TaskType: {task_type}, TaskId: {task_id}, 模型: {model} | 输入token: {usage['prompt_tokens']} | "
        f"输出token: {usage['completion_tokens']} | 总计: {usage['total_tokens']}"
    )

def record_tokens(task_type, model, created, task_id, usage, company_id=None, token=None):
    url = "http://intrest.llm.mediaforce.cn/api/llm/token/monitor"

    payload = json.dumps({
        "type": task_type,
        "content": {
            "id": task_id,
            "created": created,
            "model": model,
            "usage": {
                "prompt_tokens": usage['prompt_tokens'],
                "completion_tokens": usage['completion_tokens'],
                "total_tokens": usage['total_tokens']
            }
        },
        "companyId": company_id,
        "token": token,
    })
    headers = {
        'User-Agent': 'Apifox/1.0.0 (https://apifox.com)',
        'Content-Type': 'application/json'
    }

    try:
        response = requests.post(url, headers=headers, data=payload)
        response.raise_for_status()  # 检查请求是否成功，失败则抛出异常
        check_log_file('token_record')
        log_token_usage(task_type, task_id, model, usage)
        return response
    except requests.exceptions.RequestException as e:
        check_log_file('token_record')
        token_record_logger.error(f'token消耗监控接口请求失败：{e}')
        # raise RuntimeError(f'token消耗监控接口请求失败')  from e
        return None

'''
{
    "type": 24,
    "content": {
        "id": "chatcmpl-b57379eb92b34ee69de2b84c7434ff0a",
        "created": 1745378178,
        "model": "Qwen2.5-14B-Instruct",
        "usage": {
            "prompt_tokens": 87,
            "completion_tokens": 2,
            "total_tokens": 89
        },
        "base_resp": {
            "status_code": 0,
            "status_msg": ""
        }
    },
    "companyId": "test",  # 选填
    "token": "testtoken"  # 选填
}
'''