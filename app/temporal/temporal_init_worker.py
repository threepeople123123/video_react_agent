"""每类任务独立排队。并发上限按 Worker 实例，启动速率按整个 Temporal 队列。"""
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager

from temporalio import activity
from temporalio.worker import ActivityInboundInterceptor, Interceptor, Worker

from app.common.config import settings
from app.temporal.worker.video_generate_worker.define.activity_define_config import VIDEO_GENERATE_ACTIVITIES, EDIT_VIDEO_ACTIVITIES
from app.temporal.client.temporal_client import get_temporal_client
from app.temporal.worker.las_video_edit_worker.worker.video_edit_worker import EditVideoTaskWorkflow
from app.temporal.worker.video_generate_worker.worker.generate_video_worker import VideoGenerateWorkflow
from app.temporal.worker.video_generate_worker.worker.video_task_workflow import VideoTaskWorkflow


class Heartbeat(ActivityInboundInterceptor):
    async def execute_activity(self, input):
        # 长 HTTP 请求也要定期发心跳，才能及时收到取消通知。
        async def pulse():
            while True:
                activity.heartbeat()
                await asyncio.sleep(settings.media.heartbeat_seconds)

        timer = asyncio.create_task(pulse())
        try:
            return await self.next.execute_activity(input)
        finally:
            timer.cancel()
            await asyncio.gather(timer, return_exceptions=True)


class HeartbeatInterceptor(Interceptor):
    def intercept_activity(self, next):
        return Heartbeat(next)


@asynccontextmanager
async def video_worker_context():
    client = await get_temporal_client()

    # 视频生成==========================================================================================
    generate_video_work_name = settings.temporal_generate_video_worker_name
    async with AsyncExitStack() as stack:

        # 开启的activity
        off_activity_list = [
            value
            for key,value in VIDEO_GENERATE_ACTIVITIES.items()
            if key.off
        ]
        # 主队列继续接收升级前已派发的 Activity。
        await stack.enter_async_context(Worker(
            client
            ,task_queue=generate_video_work_name
            ,workflows=[VideoGenerateWorkflow, VideoTaskWorkflow]
            ,activities=list(off_activity_list),
        ))
        for item, function in VIDEO_GENERATE_ACTIVITIES.items():
            if item.off:
                await stack.enter_async_context(Worker(
                    client
                    ,task_queue=item.name
                    ,activities=[function]
                    ,max_concurrent_activities=item.max_concurrent_activities
                    ,max_task_queue_activities_per_second=item.max_task_queue_activities_per_second
                    ,interceptors=[HeartbeatInterceptor()],
                ))


        #视频编辑 ==========================================================================================

        # 开启的edit_activity
        off_edit_activity_list = [
            value
            for key,value in EDIT_VIDEO_ACTIVITIES.items()
            if key.off
        ]

        # 剪辑工作流和其默认 Activity 共用调用方配置的队列。
        edit_video_worker_name = settings.temporal_edit_video_worker_name

        await stack.enter_async_context(Worker(
            client
            ,task_queue=edit_video_worker_name
            ,workflows=[EditVideoTaskWorkflow]
            ,activities=list(off_edit_activity_list),
        ))
        for item, function in EDIT_VIDEO_ACTIVITIES.items():
            if item.off:
                await stack.enter_async_context(Worker(
                    client
                    ,task_queue=item.name
                    ,activities=[function]
                    ,max_concurrent_activities=item.max_concurrent_activities
                    ,max_task_queue_activities_per_second=item.max_task_queue_activities_per_second
                    ,interceptors=[HeartbeatInterceptor()],
                ))

        yield client
