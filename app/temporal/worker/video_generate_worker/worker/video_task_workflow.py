"""新提交使用独立的工作流类型，旧任务仍按原来的命令顺序回放。"""
import asyncio
from collections import defaultdict
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

from ..schema.activity_define_enum_schema import SeedanceGenerateVideoActivityNameEnum

with workflow.unsafe.imports_passed_through():
    # 直接引用 Activity 注册表，避免反向加载负责注册此 Workflow 的 Worker 模块。
    from app.temporal.worker.video_generate_worker.define.activity_define_config import VIDEO_GENERATE_ACTIVITIES, ActivityDefineConfig
    from ..schema.worker_generate_video_schema import GenerateVideoWorkerParam, GenerateVideoWorkerResult


async def _parallel(*jobs):
    """一个分支不可恢复时，停止其他分支，避免继续创建付费任务。"""
    tasks = [asyncio.create_task(job) for job in jobs]
    try:
        return await asyncio.gather(*tasks)
    except BaseException:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        raise


@workflow.defn
class VideoTaskWorkflow:
    def __init__(self):
        self.stage = "queued"
        self.completed = 0
        self.total = 0
        self.waiting = []
        self.retry_round = 0
        self.video_work_result:GenerateVideoWorkerResult = GenerateVideoWorkerResult()
        self.audio_result = []
        self.global_image = []
        self.storyboard = []

    @workflow.query
    def progress(self) -> dict:
        # 规划结束后才能确定总数。只统计成功的步骤，重试不重复计数。
        return dict(
            stage=self.stage
            ,completed=self.completed
            ,total=self.total
            ,waiting=self.waiting
            ,retry_round=self.retry_round
        )

    @workflow.signal
    def retry(self, expected_round: int):
        # 同一轮的重复点击只能唤醒一次，迟到的信号不能唤醒下一轮。
        if self.waiting and self.retry_round == expected_round:
            self.retry_round += 1

    async def _call(self, kind:ActivityDefineConfig, *args):

        if kind.name == SeedanceGenerateVideoActivityNameEnum.VIDEO.value:
            # 付费请求超时后远端仍可能成功。只在确认限流，或可以查原任务时重试。
            value = await workflow.execute_activity(
                VIDEO_GENERATE_ACTIVITIES[kind]
                ,args=args
                ,task_queue=kind.name
                ,start_to_close_timeout=timedelta(seconds=kind.start_to_close_timeout)
                ,heartbeat_timeout=timedelta(seconds=kind.heartbeat_seconds)
                ,retry_policy=RetryPolicy(maximum_attempts=kind.maximum_attempts),
            )
            self.video_work_result
            self.completed += 1
            return value


    @workflow.run
    async def run(self, param: GenerateVideoWorkerParam) -> str:
        activities_by_sort = defaultdict(list)

        for key, activity in VIDEO_GENERATE_ACTIVITIES.items():
            activities_by_sort[key.execution_sort].append((key, activity))

        stages = sorted(activities_by_sort.items())
        for execution_sort, keys in stages:
            self.stage = str(execution_sort)

            results = await _parallel(
                *(self._call(key, param) for key in keys)
            )
        return ""

