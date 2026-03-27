"""应用配置。"""

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import field_validator
from pydantic_settings import BaseSettings

load_dotenv()

# 兼容旧项目的环境文件路径，便于迁移阶段复用已有配置。
legacy_env_path = os.getenv("LEGACY_PROJECT_ENV")
if legacy_env_path and Path(legacy_env_path).exists():
    load_dotenv(legacy_env_path, override=False)


class Settings(BaseSettings):
    """项目运行时配置。"""

    app_name: str = "LangGraph智能旅行助手"
    app_version: str = "1.1.0"
    debug: bool = False

    host: str = "0.0.0.0"
    port: int = 8000

    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000"

    amap_api_key: str = ""

    unsplash_access_key: str = ""
    unsplash_secret_key: str = ""

    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    dashscope_model: str = "qwen-plus"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    log_level: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"

    @field_validator("debug", mode="before")
    @classmethod
    def parse_debug_flag(cls, value):
        if isinstance(value, bool):
            return value
        if value is None:
            return False

        normalized = str(value).strip().lower()
        if normalized in {"1", "true", "yes", "on", "debug", "development"}:
            return True
        if normalized in {"0", "false", "no", "off", "release", "production"}:
            return False
        return False

    def get_cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()


def get_settings() -> Settings:
    """返回全局配置对象。"""
    return settings


def _resolve_llm_summary() -> tuple[str, str, str, str]:
    """解析当前实际使用的 LLM 提供方、Key、Base URL 和模型名。"""
    api_key = (
        os.getenv("LLM_API_KEY")
        or os.getenv("DASHSCOPE_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or settings.dashscope_api_key
        or settings.openai_api_key
    )

    # 默认优先支持百炼，但仍兼容其他 OpenAI 风格接口。
    if os.getenv("LLM_API_KEY"):
        provider = "custom-openai-compatible"
        base_url = os.getenv("LLM_BASE_URL") or settings.dashscope_base_url
        model = os.getenv("LLM_MODEL_ID") or settings.dashscope_model
    elif os.getenv("DASHSCOPE_API_KEY") or settings.dashscope_api_key:
        provider = "dashscope"
        base_url = os.getenv("DASHSCOPE_BASE_URL") or settings.dashscope_base_url
        model = os.getenv("DASHSCOPE_MODEL") or settings.dashscope_model
    else:
        provider = "openai-compatible"
        base_url = os.getenv("OPENAI_BASE_URL") or settings.openai_base_url
        model = os.getenv("OPENAI_MODEL") or settings.openai_model

    return provider, api_key, base_url, model


def validate_config() -> bool:
    """校验关键配置。"""
    errors: list[str] = []
    warnings: list[str] = []

    # 高德地图是候选景点、天气、路线数据的基础来源，因此视为硬依赖。
    if not settings.amap_api_key:
        errors.append("AMAP_API_KEY 未配置")

    _, llm_api_key, _, _ = _resolve_llm_summary()
    if not llm_api_key:
        warnings.append("未配置 LLM_API_KEY、DASHSCOPE_API_KEY 或 OPENAI_API_KEY，LLM 功能可能不可用")

    if errors:
        raise ValueError("配置错误:\n" + "\n".join(f"  - {item}" for item in errors))

    if warnings:
        print("\n配置警告:")
        for item in warnings:
            print(f"  - {item}")

    return True


def print_config() -> None:
    """输出脱敏后的配置摘要。"""
    provider, llm_api_key, llm_base_url, llm_model = _resolve_llm_summary()

    print(f"应用名称: {settings.app_name}")
    print(f"版本: {settings.app_version}")
    print(f"服务地址: {settings.host}:{settings.port}")
    print(f"高德地图 API Key: {'已配置' if settings.amap_api_key else '未配置'}")
    print(f"LLM Provider: {provider}")
    print(f"LLM API Key: {'已配置' if llm_api_key else '未配置'}")
    print(f"LLM Base URL: {llm_base_url}")
    print(f"LLM Model: {llm_model}")
    print(f"日志级别: {settings.log_level}")
