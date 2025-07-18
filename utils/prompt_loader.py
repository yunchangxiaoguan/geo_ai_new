import json
from pathlib import Path

from jinja2 import Template


def load_prompts(prompt_type):
    prompt_path = Path(__file__).resolve().parent.parent / "config" / "prompt.json"
    with open(prompt_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    return {item["name"]: item["prompt"] for item in config[prompt_type]}

def render_prompt(template_str: str, variables: dict) -> str:
    try:
        template = Template(template_str)
        return template.render(**variables)
    except Exception as e:
        raise ValueError(f"Prompt 渲染失败：{e}")