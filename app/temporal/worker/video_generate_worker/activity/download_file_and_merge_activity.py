import asyncio
from threading import Event

from temporalio import activity

from app.ffmpeg.storyboard_merge import merge_storyboard
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerParam, GenerateVideoWorkerResult

logger = get_logger(__name__)

@activity.defn
async def download_file_and_merge_activity(param: GenerateVideoWorkerParam, result: list[GenerateVideoWorkerResult]) -> str:
    # 取消 asyncio 等待不会中止后台线程，显式通知下载和编码步骤停止。
    stopped = Event()
    try:
        path = await asyncio.to_thread(merge_storyboard, param, result, stopped)
    except asyncio.CancelledError:
        stopped.set()
        raise
    except Exception as exc:
        logger.exception("音视频合成失败 trace_id=%s", param.trace_id)
        send_langfuse_trace(trace_id=param.trace_id, input=result, output=str(exc),
                            name="download_file_and_merge_activity")
        raise
    send_langfuse_trace(trace_id=param.trace_id, input=result, output=str(path),
                        name="download_file_and_merge_activity")
    return str(path)
