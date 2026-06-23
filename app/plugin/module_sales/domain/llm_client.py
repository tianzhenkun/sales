import os
from typing import Any

import httpx

from app.config.setting import settings

from .llm_json import extract_json_object


def _sales_llm_config() -> dict[str, str]:
    api_key = (
        os.getenv("SALES_LLM_API_KEY")
        or os.getenv("DEEPSEEK_API_KEY")
        or settings.LLM_API_KEY
        or settings.DASHSCOPE_API_KEY
    )
    base_url = (
        os.getenv("SALES_LLM_BASE_URL")
        or os.getenv("DEEPSEEK_BASE_URL")
        or settings.LLM_BASE_URL
        or "https://api.deepseek.com"
    )
    model = (
        os.getenv("SALES_LLM_MODEL")
        or os.getenv("DEEPSEEK_MODEL")
        or settings.LLM_MODEL
        or "deepseek-chat"
    )
    return {"api_key": api_key, "base_url": base_url, "model": model}


def call_sales_llm_json(messages: list[dict[str, str]], *, timeout: int = 45) -> dict[str, Any]:
    config = _sales_llm_config()
    if not config["api_key"]:
        raise RuntimeError("SALES_LLM_API_KEY or DEEPSEEK_API_KEY is not configured")

    payload = {
        "model": config["model"],
        "messages": messages,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.post(
                f"{config['base_url'].rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {config['api_key']}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        parsed = extract_json_object(content)
    except Exception as exc:
        raise RuntimeError(f"Sales LLM JSON call failed: {exc}") from exc

    return parsed if isinstance(parsed, dict) else {}
