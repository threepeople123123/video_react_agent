from temporalio import activity

from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.temporal.worker.video_generate_worker.schema.video_activity_schema import GenerateVideoParam
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerParam, GenerateVideoWorkerResult


logger = get_logger(__name__)


@activity.defn
async def generate_video_activity(param:GenerateVideoParam) -> GenerateVideoWorkerResult:
    from app.volcengine.volcengine_build_message import build_seedance_video_message
    from app.volcengine.volcengine_tool import video_generate

    video_url_list = param.video_url_list
    picture_url_list = param.picture_url_list
    trace_id = param.trace_id

    activity.logger.info("片段组处理开始，第 %d 段", param.index)
    human: str = f"""
    #公共素材
    {param.global_common} 

    #行为动作场景具体描述
    {param.video_prompt}
    """

    # 连续镜头使用上一段末帧。请求构造器会自动排除与首帧互斥的参考素材。
    seedance_messages = build_seedance_video_message(
        human=human, picture=picture_url_list, video=video_url_list,
        return_last_frame=param.return_last_frame, first_frame=param.first_frame,
        generate_audio=False,
    )
    seedance_messages.ratio = param.options.ratio
    seedance_messages.resolution = param.options.resolution
    seedance_messages.watermark = param.options.watermark
    try:

        result = await video_generate(seedance_messages, param.duration, param.index, param.task_id)

        send_langfuse_trace(trace_id=trace_id, input=seedance_messages, output=result, name="generate_video_activity")

        return result
    except Exception as exc:
        logger.error("视频生成失败 trace=%s shot=%s %s", trace_id, param.index, exc)

        send_langfuse_trace(trace_id=trace_id, input=seedance_messages, output=exc, name="generate_video_activity")

        activity.logger.error("片段组模型调用失败，错误消息 %s", exc)

        raise
