import asyncio


# 获取temporal客户端
async def get_temporal_client():
    from temporalio.client import Client
    from temporalio.contrib.pydantic import pydantic_data_converter

    from app.common.config import get_settings

    settings = get_settings()
    return await asyncio.wait_for(
        Client.connect(settings.temporal_server, data_converter=pydantic_data_converter),
        timeout=20,
    )
