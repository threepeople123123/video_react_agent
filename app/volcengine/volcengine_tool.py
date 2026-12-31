import asyncio

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError
from volcenginesdkarkruntime._exceptions import ArkAPIConnectionError, ArkAPIStatusError

from app.common.config import settings
from app.log.get_logger import get_logger
from app.temporal.worker.video_generate_worker.schema.video_activity_schema import GenerateVideoActivityResult
from app.volcengine.volcengine_build_message import SeedanceVideoMessageBody
from app.volcengine.volcengine_client import get_async_seedance_generate_video_client
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerResult

logger = get_logger(__name__)


async def _poll_video(tasks, task_id: str, index: int) -> GenerateVideoActivityResult:
    """查询可重试。连续失败计数在收到有效状态后归零。"""
    config = settings.media
    failures = 0
    while True:
        try:
            response = await tasks.get(task_id=task_id)
        except (ArkAPIConnectionError, ArkAPIStatusError, httpx.TransportError) as exc:
            status = getattr(exc, "status_code", None)
            failures += 1
            if status and status < 500 and status != 429:
                raise RuntimeError(f"查询视频失败 shot={index} task_id={task_id}: {exc}") from exc
            if failures >= config.poll_attempts:
                raise ApplicationError(f"视频查询中断 shot={index}", task_id, type="VideoQueryFailed") from exc
            await asyncio.sleep(min(config.retry_max_delay, config.retry_delay * 2 ** (failures - 1)))
            continue

        failures = 0
        if response.status == "succeeded":
            content = response.content
            if not content or not content.video_url:
                raise RuntimeError(f"视频任务 {task_id} 成功但没有视频地址")
            return GenerateVideoActivityResult(
                video_url=content.video_url, video_index=index,
                return_last_frame=getattr(content, "last_frame_url", None),
                video_type=response.output_format or "mp4",
            )
        if response.status in {"failed", "cancelled", "canceled", "expired"}:
            raise RuntimeError(f"视频任务 {task_id} {response.status}: {getattr(response, 'error', None)}")
        await asyncio.sleep(config.poll_seconds)


async def video_generate(message_body: SeedanceVideoMessageBody, duration: int, index: int, task_id: str | None = None) -> GenerateVideoActivityResult:
    async with get_async_seedance_generate_video_client() as client:
        tasks = client.content_generation.tasks
        # 创建可能计费。查询失败或超时都保留原 task_id，禁止回到创建步骤。
        if not task_id:
            created = await tasks.create(
                model=settings.doubao_seedance_2_0_260128,
                duration=duration,
                **message_body.model_dump(mode="json", exclude_none=True),
            )
            task_id = created.id
            logger.info("视频已提交 shot=%s task_id=%s", index, task_id)
        if activity.in_activity():
            activity.heartbeat(task_id)
        try:
            async with asyncio.timeout(settings.media.poll_timeout):
                return await _poll_video(tasks, task_id, index)
        except TimeoutError as exc:
            raise ApplicationError(f"视频查询超时 shot={index} task_id={task_id}", task_id, type="VideoQueryFailed") from exc
        except asyncio.CancelledError:
            # 已进入生成阶段的远端任务可能拒绝取消，保留编号供排查。
            try:
                await tasks.delete(task_id=task_id, timeout=settings.media.poll_seconds)
            except Exception:
                logger.warning("远端取消未确认 task_id=%s", task_id, exc_info=True)
            raise
