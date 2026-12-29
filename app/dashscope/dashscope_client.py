import dashscope
from dashscope import Client
from app.common.config import settings

dashscope_client : Client | None = None

def get_dashscope_client()->Client:

    global  dashscope_client
    if dashscope_client:
        return dashscope_client

    dashscope_client =  dashscope.Client(
        api_key=settings.dashscope_api_key,
        workspace=settings.dashscope_workspace,
        region=settings.dashscope_region,
    )
    return dashscope_client
