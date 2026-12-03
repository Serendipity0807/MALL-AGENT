import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"缺少模型配置 {name}，请检查 .env")
    return value


def create_chat_model() -> ChatOpenAI:
    load_dotenv(ENV_FILE)
    disable_thinking = os.getenv("LLM_DISABLE_THINKING", "").lower() == "true"

    return ChatOpenAI(
        api_key=_required_env("LLM_API_KEY"),
        base_url=_required_env("LLM_BASE_URL"),
        model=_required_env("LLM_MODEL"),
        use_responses_api=False,
        timeout=60,
        max_retries=0,
        extra_body={"thinking": {"type": "disabled"}} if disable_thinking else None,
    )