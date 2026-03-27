"""LangChain LLM service helpers."""

import os

from langchain_openai import ChatOpenAI

from ..config import get_settings

_llm_instance: ChatOpenAI | None = None


def _resolve_llm_settings() -> tuple[str, str, str, str]:
    """Resolve provider, API key, base URL, and model from environment variables and config."""
    settings = get_settings()

    # 这里复用配置层的优先级：优先支持业务更常用的百炼，
    # 同时兼容其他 OpenAI 风格接口，避免后续替换模型服务时改业务代码。
    if os.getenv("LLM_API_KEY"):
        provider = "custom-openai-compatible"
        api_key = os.getenv("LLM_API_KEY")
        base_url = os.getenv("LLM_BASE_URL") or settings.dashscope_base_url
        model = os.getenv("LLM_MODEL_ID") or settings.dashscope_model
    elif os.getenv("DASHSCOPE_API_KEY") or settings.dashscope_api_key:
        provider = "dashscope"
        api_key = os.getenv("DASHSCOPE_API_KEY") or settings.dashscope_api_key
        base_url = os.getenv("DASHSCOPE_BASE_URL") or settings.dashscope_base_url
        model = os.getenv("DASHSCOPE_MODEL") or settings.dashscope_model
    else:
        provider = "openai-compatible"
        api_key = os.getenv("OPENAI_API_KEY") or settings.openai_api_key
        base_url = os.getenv("OPENAI_BASE_URL") or settings.openai_base_url
        model = os.getenv("OPENAI_MODEL") or settings.openai_model

    if not api_key:
        raise ValueError("缺少 LLM 凭证，请配置 DASHSCOPE_API_KEY、LLM_API_KEY 或 OPENAI_API_KEY。")

    return provider, api_key, base_url, model


def get_llm() -> ChatOpenAI:
    """Return a shared ChatOpenAI client."""
    global _llm_instance

    if _llm_instance is None:
        provider, api_key, base_url, model = _resolve_llm_settings()
        # 整个后端共用一个 LLM 客户端，避免每次请求重复初始化连接配置。
        _llm_instance = ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=model,
            temperature=0.2,
            timeout=120,
        )

        print("LangChain LLM 初始化成功")
        print(f"  provider: {provider}")
        print(f"  base_url: {base_url}")
        print(f"  model: {model}")

    return _llm_instance


def reset_llm() -> None:
    """Reset the shared client, mainly for tests."""
    global _llm_instance
    _llm_instance = None
