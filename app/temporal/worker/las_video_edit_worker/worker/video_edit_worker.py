from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

# Activity 的 HTTP 客户端只在 Worker 进程加载，工作流沙箱复用其定义。
with workflow.unsafe.imports_passed_through():
    from app.las.schema.las_edit_video_schema import LasVideoEditPollResponse
    from app.temporal.worker.las_video_edit_worker.activity.las_video_edit_activity import las_video_edit_activity
    from app.temporal.worker.las_video_edit_worker.schema.edit_video_worker_schema import LasVideoEditWorkParam


retry_policy = RetryPolicy(
    maximum_attempts=1,
    initial_interval=timedelta(seconds=5),
    non_retryable_error_types=[
        "AttributeError",
        "ValueError",
    ],
)


@workflow.defn
class EditVideoTaskWorkflow:
    def __init__(self):
        self.stage = "init"

    @workflow.run
    async def run(self, param: LasVideoEditWorkParam) -> LasVideoEditPollResponse | None:
        """转发完整剪辑参数，并将 Activity 的结果返回给调用方。"""
        return await workflow.execute_activity(
            las_video_edit_activity,
            param,
            **self._activity_options(),
        )

    # 重试策略
    def _activity_options(self) ->dict:
        return {
            "schedule_to_close_timeout": timedelta(days=1),
            "retry_policy": retry_policy,
        }

