# 企图使用爬虫获取文章内容，但是需要不断更新各个站点文章的结构，无法在短期内使用

import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

# 每个域名的解析规则配置
SITE_RULES = {
    "tech.china.com": {
    "title": lambda soup: (
        soup.find("h1", id="chan_newsTitle").get_text(strip=True)
        if soup.find("h1", id="chan_newsTitle") else None
    ),
    "content": lambda soup: [
        p.get_text(strip=True)
        for p in (
            soup.find("div", id="chan_newsDetail").find_all("p")
            if soup.find("div", id="chan_newsDetail") else []
        )
        if p.get_text(strip=True) and not p.get_text(strip=True).startswith("责任编辑")
    ]
},
    "www.sina.com.cn": {
        "title": lambda soup: soup.find("h1").get_text(strip=True) if soup.find("h1") else None,
        "content": lambda soup: [
            p.get_text(strip=True)
            for p in (soup.find("div", id="artibody").find_all("p") if soup.find("div", id="artibody") else [])
            if p.get_text(strip=True)
        ]
    },
    "news.163.com": {
        "title": lambda soup: soup.find("h1").get_text(strip=True) if soup.find("h1") else None,
        "content": lambda soup: [
            p.get_text(strip=True)
            for p in (soup.find("div", id="content").find_all("p") if soup.find("div", id="content") else [])
            if p.get_text(strip=True)
        ]
    }
}

def crawl_article(url: str):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/115.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding
    soup = BeautifulSoup(resp.text, "html.parser")

    domain = urlparse(url).netloc
    rule = SITE_RULES.get(domain)

    if rule:  # 已有定制规则
        title = rule["title"](soup)
        content = "\n".join(rule["content"](soup))
    else:  # 通用兜底规则
        title = soup.title.string.strip() if soup.title else None
        paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)]
        content = "\n".join(paragraphs)

    return title, content


# 示例
if __name__ == "__main__":
    urls = ["https://tech.china.com/articles/20250804/202508041709788.html"]
    for u in urls:
        title, content = crawl_article(u)
        print("=" * 50)
        print("URL:", u)
        print("标题:", title)
        print("正文:", content[:200], "...")