import asyncio
from typing import Any

from temporalio.service import RPCError, RPCStatusCode

from app.log.get_logger import get_logger
from app.temporal.client.temporal_client import get_temporal_client

logger = get_logger(__name__)


async def start_video_task(param: Any, worker:Any, client=None):

    client = client or await get_temporal_client()

    trace_id = param.trace_id

    logger.info("提交视频工作流任务id %s，任务队列 %s", trace_id, param.temporal_queue)

    handle = await client.start_workflow(
        worker.run
        ,args=[param]
        ,id=trace_id
        ,task_queue=param.temporal_queue,
    )
    logger.info("视频工作流已提交 workflow_id=%s run_id=%s", handle.id, handle.result_run_id)

    return handle


async def send_worker_task(param: Any, worker:Any) -> Any:
    handle = await start_video_task(param,worker=worker)
    # 读取结果遇到传输故障时，继续等待原来的运行。
    retry_delays = (1, 2)
    for attempt in range(len(retry_delays) + 1):
        try:
            return await handle.result()
        except RPCError as exc:
            transient = exc.status in (RPCStatusCode.UNAVAILABLE, RPCStatusCode.DEADLINE_EXCEEDED) or (
                exc.status == RPCStatusCode.UNKNOWN and exc.message == "transport error"
            )
            if not transient or attempt == len(retry_delays):
                logger.error(
                    "读取视频工作流结果失败 workflow_id=%s run_id=%s status=%s message=%s",
                    handle.id, handle.result_run_id, exc.status.name, exc.message,
                )
                raise
            logger.warning(
                "读取视频工作流结果将重试 workflow_id=%s run_id=%s status=%s",
                handle.id, handle.result_run_id, exc.status.name,
            )
            await asyncio.sleep(retry_delays[attempt])
