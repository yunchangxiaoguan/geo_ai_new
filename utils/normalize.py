import re
import json
from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"

with open(CONFIG_DIR / "tag_map.json", "r", encoding="utf-8") as f:
    TAG_MAPPING = json.load(f)

with open(CONFIG_DIR / "brand_map.json", "r", encoding="utf-8") as f:
    BRAND_MAP = json.load(f)

# 手机标签
def normalize_tags(tags: list[str]) -> list[str]:
    """标签转 ID，仅保留合法标签，最多6个"""
    normalized = []
    for tag in tags:
        if tag in TAG_MAPPING.values():
            normalized.append(tag)
        elif tag in TAG_MAPPING:
            normalized.append(TAG_MAPPING[tag])
    return normalized[:6]

def extract_brand(model: str, brand_type: str = "telephone") -> str:
    """根据型号提取品牌"""
    if not model:
        return ""
    brand_map = BRAND_MAP.get(brand_type, {})
    model_lower = model.lower()
    for brand, keywords in brand_map.items():
        for kw in keywords:
            if kw.lower() in model_lower:
                return brand
    return "未知品牌"

def normalize_brand(text: str) -> str:
    text = text.strip()
    text = re.sub(r'[®™©]+', '', text)
    def space_rule(match):
        left, right = match.group(1), match.group(2)
        if (left.isalpha() and right.isalpha()) or \
           (left.isdigit() and right.isalpha()) or \
           (left.isalpha() and right.isdigit()):
            return f"{left} {right}"
        return f"{left}{right}"
    text = re.sub(r'(\S)\s+(\S)', space_rule, text)
    tokens = re.split(r'(\W+)', text)
    return "".join(tok.capitalize() if tok.isalpha() else tok for tok in tokens)