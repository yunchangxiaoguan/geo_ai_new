import json

import requests


def post_dsl(arg1: str, arg2: int):
    url = 'http://172.24.3.113:8997/monitor/dsl'
    headers = {
        'Content-Type': 'application/json'
    }

    payload = {
        "dsl": arg1,
        "tableId": arg2
    }

    response = requests.post(url, headers=headers, data=json.dumps(payload))

    print("Status Code:", response.status_code)
    print("Response Body:", response.text)
    return response


# 示例调用
if __name__ == "__main__":
    dsl_str = "{\"size\": 0, \"query\": {\"range\": {\"pubTime\": {\"gte\": 1715174400000, \"lte\": 1716384000000}}}, \"aggs\": {\"情感分布\": {\"range\": {\"field\": \"sysSentiment\", \"ranges\": [{\"key\": \"负面\", \"from\": 0, \"to\": 0.15}, {\"key\": \"中性\", \"from\": 0.15, \"to\": 0.75}, {\"key\": \"正面\", \"from\": 0.75, \"to\": 1}], \"keyed\": false}, \"aggs\": {\"声量\": {\"value_count\": {\"field\": \"docId\"}}}}}}"

    post_dsl(dsl_str, 847)