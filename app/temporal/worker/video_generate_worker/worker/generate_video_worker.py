import asyncio
from datetime import timedelta
from typing import Coroutine, Any

from temporalio import workflow
from temporalio.common import RetryPolicy

from app.asyncio.gather_with_limit import gather_with_limit
from app.error.error_define import AppException
from app.temporal.worker.video_generate_worker.schema.generate_audio_schema import GenerateAudioParam
from app.temporal.worker.video_generate_worker.schema.global_image_schema import GlobalImageParam
from app.temporal.worker.video_generate_worker.schema.video_activity_schema import GenerateVideoParam
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerResult, GenerateVideoWorkerParam

with workflow.unsafe.imports_passed_through():
    from app.temporal.worker.video_generate_worker.activity.download_file_and_merge_activity import \
        download_file_and_merge_activity
    from app.temporal.worker.video_generate_worker.activity.generate_global_image_activity import \
        generate_global_image_activity
    from app.temporal.worker.video_generate_worker.activity.generate_video_activity import \
        generate_video_activity
    from app.temporal.worker.video_generate_worker.activity.generate_audio_activity import \
        generate_audio_activity


retry_policy = RetryPolicy(
    maximum_attempts=1,
    initial_interval=timedelta(seconds=5),
    non_retryable_error_types=[
        "AttributeError",
        "ValueError",
    ],
)


# 保留已启动任务的调度顺序和并发窗口，避免历史回放不一致。
@workflow.defn
class VideoGenerateWorkflow:
    @workflow.run
    async def run(self, param:GenerateVideoWorkerParam) -> list[GenerateVideoWorkerResult]:
        master_storyboard = param.master_storyboard
        storyboard = master_storyboard.storyboard

        if storyboard is None:
            raise  AppException(message="分镜内容为空，请重新生成为空")
        return await self.execute_activity(param=param)

    async def execute_activity(self, param:GenerateVideoWorkerParam):


        master_storyboard = param.master_storyboard

        storyboard = master_storyboard.storyboard
        if storyboard is None:
            raise AppException(message="分镜内容为空，请重新生成为空")

        workflow.logger.info("视频工作流开始，片段数 %d，片段组数 %d", len(storyboard), len(storyboard))


        if param.global_material:
            # 执行公共素材
            global_image_tasks = self._build_global_image_activity(param)

            # 视频最大并发数为5
            global_image_url_list = await gather_with_limit(5, *global_image_tasks)

            param.picture_url_list.extend(
                url for url in global_image_url_list if url
            )
        # 加入视频生成队列，待执行
        video_tasks = self._build_generate_video_activity(param)

        # 加入音频生成队列，待执行
        audio_tasks = self._build_generate_audio_activity(param)

        # 执行视频生成和音频生成
        video_group_results, audio_results = await asyncio.gather(
            # 视频最大并发数为5
            gather_with_limit(5, *video_tasks),

            # 音频最大并发数为3
            gather_with_limit(3, *audio_tasks)
        )

        result : list[GenerateVideoWorkerResult] = []

        if video_group_results:
            result.extend(video_group_results)

        if audio_results:
            result.extend(audio_results)

        # 执行合并操作，进行最后的视频输出
        await workflow.execute_activity(
            download_file_and_merge_activity,
            args=[
                param,result
            ],
            **self._activity_options(),
        )

        workflow.logger.info("视频工作流的片段组处理结束")

        return result


    # 构建公共素材图片任务
    def _build_global_image_activity(self, param:GenerateVideoWorkerParam)-> list[Coroutine[Any, Any, GenerateVideoWorkerParam]] | None:

        assets = param.global_material.assets
        if assets:
            global_image_tasks = [
                workflow.execute_activity(
                    generate_global_image_activity
                    ,args=[GlobalImageParam(
                        global_picture=item
                        ,trace_id=param.trace_id
                    )],
                    **self._activity_options(),
                )
                for item in assets
            ]
            return global_image_tasks
        return []

    # 构建视频的任务
    def _build_generate_video_activity(self, param:GenerateVideoWorkerParam)-> list[Coroutine[Any, Any, GenerateVideoWorkerResult]] | None:
        master_storyboard = param.master_storyboard
        storyboard = master_storyboard.storyboard
        if storyboard:
            # 加入视频生成队列，待执行
            video_tasks = [
                workflow.execute_activity(
                    generate_video_activity,
                    args=[
                        GenerateVideoParam(
                            index=item.index,
                            duration=item.duration,
                            video_prompt=item.video_prompt,
                            return_last_frame=item.last_frame,
                            global_common=master_storyboard.global_common,
                            trace_id=param.trace_id,
                            picture_url_list=param.picture_url_list,
                            video_url_list=param.video_url_list,
                        )
                    ],
                    **self._activity_options(),
                )
                for item in storyboard
            ]
            return video_tasks
        return []

    def _build_generate_audio_activity(self, param:GenerateVideoWorkerParam)-> list[Coroutine[Any, Any, GenerateVideoWorkerResult]] | None:
        master_storyboard = param.master_storyboard
        audio = master_storyboard.audio
        if audio:
            # 加入视频生成队列，待执行
            audio_tasks = [
                workflow.execute_activity(
                    generate_audio_activity,
                    args=[
                        GenerateAudioParam(
                            storyboard_audio=item
                            ,trace_id=param.trace_id
                            ,picture_url_list=param.picture_url_list
                            ,video_url_list=param.video_url_list
                        )
                    ],
                    **self._activity_options(),
                )
                for item in audio
            ]
            return audio_tasks
        return []

    # 重试策略
    def _activity_options(self) ->dict:
        return {
            "schedule_to_close_timeout": timedelta(days=1),
            "retry_policy": retry_policy,
        }
