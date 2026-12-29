"""新提交使用独立的工作流类型，旧任务仍按原来的命令顺序回放。"""
import asyncio
from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

from app.agent.schmea.storyboard_schame import Storyboard
from ..schema.activity_define_enum_schema import SeedanceGenerateVideoActivityNameEnum

with workflow.unsafe.imports_passed_through():
    # 直接引用 Activity 注册表，避免反向加载负责注册此 Workflow 的 Worker 模块。
    from app.temporal.config.activity_define_config import VIDEO_GENERATE_ACTIVITIES
    from ..schema.generate_audio_schema import GenerateAudioParam
    from ..schema.global_image_schema import GlobalImageParam
    from ..schema.video_activity_schema import GenerateVideoParam
    from ..schema.worker_generate_video_schema import GenerateVideoWorkerParam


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

    async def _call(self, kind, *args):
        policy = getattr(self.media, kind)
        # 付费请求超时后远端仍可能成功。只在确认限流，或可以查原任务时重试。
        value = await workflow.execute_activity(
            VIDEO_GENERATE_ACTIVITIES[kind]
            ,args=args
            ,task_queue=kind
            ,start_to_close_timeout=timedelta(seconds=policy.timeout_seconds)
            ,heartbeat_timeout=timedelta(seconds=4 * self.media.heartbeat_seconds)
            ,retry_policy=RetryPolicy(maximum_attempts=1),
        )
        self.completed += 1
        return value

    async def _render(self, kind, request, index):
        key = f"{kind}-{index}"
        while True:
            try:
                return await self._call(kind, request)
            except ActivityError as error:
                cause = error.cause
                if not isinstance(cause, ApplicationError):
                    raise
                if cause.type == "AudioRateLimit":
                    if request.attempt < self.media.audio_attempts:
                        request.attempt += 1
                        # Temporal 定时器不占用音频 Worker，并且重试仍经过队列限速。
                        await asyncio.sleep(cause.details[0])
                        continue
                elif cause.type == "VideoQueryFailed":
                    request.task_id = cause.details[0]
                else:
                    raise
                if not self.allow_retry:
                    raise
                # 只暂停失败的分镜，其余分镜可继续生成，不会重复投递成功的任务。
                current = self.retry_round
                self.waiting.append(key)
                try:
                    await workflow.wait_condition(lambda: self.retry_round != current,
                                                  timeout=timedelta(seconds=self.media.retry_window))
                except TimeoutError:
                    raise error
                finally:
                    self.waiting.remove(key)

    async def _chain(self, shots:list[Storyboard], param:GenerateVideoWorkerParam, pictures:list[str]):
        previous = None
        results = []
        for shot in shots:
            # 图片编号从 1 开始。None 使用默认参考，[] 表示明确不使用图片。
            refs = shot.reference_images
            selected = pictures[:self.media.max_images] if refs is None else [pictures[i-1] for i in refs]
            if previous and not previous.return_last_frame:
                raise ApplicationError(f"分镜 {previous.video_index} 未返回衔接所需的末帧")
            request = GenerateVideoParam(
                index=shot.index
                ,duration=shot.duration
                ,video_prompt=shot.video_prompt
                ,global_common=param.master_storyboard.global_common
                ,trace_id=param.trace_id
                ,return_last_frame=shot.last_frame
                ,options=param.options
                ,first_frame=previous.return_last_frame if previous else None
                ,picture_url_list=selected, video_url_list=param.video_url_list[:self.media.max_videos],
            )
            previous = await self._render(SeedanceGenerateVideoActivityNameEnum.VIDEO.value, request, shot.index)
            results.append(previous)
        return results

    @workflow.run
    async def run(self, param: GenerateVideoWorkerParam) -> str:
        self.media = param.media
        self.allow_retry = bool(param.request_text)
        if not self.media:
            raise ApplicationError("缺少任务配置")
        if not param.master_storyboard:
            self.stage = "planning"
            param = await self._call(SeedanceGenerateVideoActivityNameEnum.PLAN.value, param)

        master_storyboard = param.master_storyboard

        options = param.options

        assets = (param.global_material.assets or []) if param.global_material else []

        tracks = [a for a in master_storyboard.audio if options.enabled(a.audio_type)]

        self.total = self.completed + len(assets) + len(master_storyboard.storyboard) + len(tracks) + 1

        # 直接提交分镜时也要保护下标，避免负数索引选错图片或回放时重复报错。
        for shot in master_storyboard.storyboard:
            refs = shot.reference_images or []
            if len(refs) > self.media.max_images or any(
                i < 1 or i > len(param.picture_url_list) + len(assets) for i in refs
            ):
                raise ApplicationError(f"分镜 {shot.index} 参考图编号或数量无效")

        self.stage = SeedanceGenerateVideoActivityNameEnum.IMAGE.value
        # gather 的返回顺序与输入一致，避免并发完成顺序打乱参考图编号。
        images = await _parallel(*(
            self._call(SeedanceGenerateVideoActivityNameEnum.IMAGE.value, GlobalImageParam(global_picture=item, trace_id=param.trace_id))
            for item in assets
        ))

        pictures = param.picture_url_list + list(images)
        self.stage = "rendering"
        # 仅在上一镜需要传递末帧时串行，切镜后的各组仍可并发。
        groups = []
        for shot in master_storyboard.storyboard:
            if not groups or not options.enable_frame_continuity or not groups[-1][-1].last_frame:
                groups.append([])
            groups[-1].append(shot)

        # 配乐沿整片铺设。对白和环境声沿用分镜编号，合成时不依赖完成顺序。
        audio = [
            GenerateAudioParam(
                storyboard_audio=item
                ,trace_id=param.trace_id
                ,enable_subtitles=options.enable_subtitles
                ,video_url_list=param.video_url_list[:1]
                ,voice_urls=[options.voices[s] for s in item.speakers if s in options.voices],
            )
            for item in tracks
        ]
        videos, sounds = await _parallel(
            _parallel(
                *(self._chain(
                    group
                    , param
                    , pictures
                ) for group in groups)
            )
            ,_parallel(
                *(self._render(
                    SeedanceGenerateVideoActivityNameEnum.AUDIO.value
                    ,a
                    ,a.storyboard_audio.index
                ) for a in audio)
            ),
        )
        self.stage = SeedanceGenerateVideoActivityNameEnum.MERGE.value
        results = [item for group in videos for item in group] + list(sounds)
        return await self._call(SeedanceGenerateVideoActivityNameEnum.MERGE.value, param, results)
