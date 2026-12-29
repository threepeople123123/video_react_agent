from temporalio import activity

from app.common.config import settings
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.volcengine.volcengine_client import get_async_seedance_generate_video_client
from app.temporal.worker.video_generate_worker.schema.global_image_schema import GlobalImageParam

logger = get_logger(__name__)

@activity.defn
async def generate_global_image_activity(param:GlobalImageParam)-> str:
    from app.volcengine.volcengine_build_message import build_seedance_images_message

    global_material = param.global_picture
    trace_id = param.trace_id


    human = f"""
    #素材名称
    {global_material.name}
        
    #素材描述
    {global_material.description}
    """

    message = build_seedance_images_message(human=human, model=settings.volcengine_image_model)
    # 仅发送显式字段，避免 SDK 给不支持组图的模型补入批量生成参数。
    from volcenginesdkarkruntime.resources.images.images import ImagesResponse
    async with get_async_seedance_generate_video_client() as client:
        result = await client.post(
            "/images/generations",
            body=message.model_dump(mode="json", exclude_none=True),
            cast_to=ImagesResponse,
        )
    send_langfuse_trace(trace_id=trace_id, input=message, output=result, name="generate_global_image_activity")
    url = next((image.url for image in result.data or [] if image.url), None)
    if not url:
        raise ValueError(f"公共素材 {global_material.asset_id} 缺少图片地址")
    return url
