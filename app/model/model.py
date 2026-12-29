from urllib.parse import urlsplit

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_openai import ChatOpenAI

from app.common.config import get_settings

settings = get_settings()

_model:BaseChatModel|None = None

async def get_model()->BaseChatModel|None:
    # 设置成公开的
    global _model

    # 判空
    if _model is not None:
        return _model

    host = urlsplit(settings.base_url).hostname or ""
    provider_options = {}
    if host.startswith("ark.") and host.endswith(".volces.com") and settings.model.startswith("doubao-seed-2-1-pro-"):
        provider_options["extra_body"] = {"thinking": {"type": "disabled"}}

    _model = init_chat_model(
        model_provider="openai",
        model=settings.model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        temperature=0.5,
        timeout=settings.media.model_timeout,
        max_tokens=settings.media.default_tokens,
        **provider_options,
    )
    return _model


_mini_model:BaseChatModel|None = None

async def get_mini_model()->BaseChatModel|None:
    # 设置成公开的
    global _mini_model

    # 判空
    if _mini_model is not None:
        return _mini_model

    _mini_model = init_chat_model(
        model_provider="openai",
        model=settings.mini_model,
        api_key=settings.api_key,
        base_url=settings.base_url,
        temperature=0.5,
        timeout=settings.media.model_timeout,
        max_tokens=settings.media.default_tokens,
    )
    return _mini_model

_generate_video_model:BaseChatModel|None = None

async def get_video_generate_model()->BaseChatModel:
    _generate_video_model = ChatOpenAI(
        model=settings.doubao_seedance_2_0_260128,
        api_key=settings.api_key,
        base_url=settings.base_url,
        temperature=0.5,
        timeout=settings.media.model_timeout,
        max_tokens=settings.media.default_tokens,
    )

    return _generate_video_model
