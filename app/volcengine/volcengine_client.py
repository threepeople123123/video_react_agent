from volcenginesdkarkruntime import AsyncArk

from app.common.config import settings


def get_async_seedance_generate_video_client() -> AsyncArk:
    # 视频任务接口仅支持方舟 API Key，不支持 AK/SK 鉴权。
    if not settings.api_key:
        raise ValueError("请配置 api_key（火山方舟 API Key），视频生成接口不支持 AK/SK 鉴权")
    return AsyncArk(api_key=settings.volcengine_api_key, max_retries=0, timeout=settings.media.request_timeout)

import httpx


