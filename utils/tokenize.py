import requests

# 计算流式接口使用的token数量
def count_tokens_remote(text: str) -> int:
    url = "http://10.0.32.225:10008/tokenize"
    payload = {"prompt": text}
    response = requests.post(url, json=payload)
    return response.json()["count"]


# ========== 示例调用 ==========
def main():
    data = "小米发布新款智能电车"
    result = count_tokens_remote(data)
    print(result)

if __name__ == '__main__':
    main()
