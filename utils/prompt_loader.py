# utils/prompt_loader.py
import json
from pathlib import Path

def load_prompts(prompt_type):
    prompt_path = Path(__file__).resolve().parent.parent / "config" / "prompt.json"
    with open(prompt_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    # print({item["name"]: item["prompt"] for item in config[prompt_type]})
    return {item["name"]: item["prompt"] for item in config[prompt_type]}