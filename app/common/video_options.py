"""可序列化的任务配置。Workflow 使用提交时的快照，避免回放时读取环境变量。"""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveFloat, PositiveInt

from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import AudioTypeEnum


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class VideoOptions(Options):
    ratio: Literal["16:9", "4:3", "1:1", "3:4", "9:16", "21:9"] = "9:16"
    resolution: Literal["480p", "720p", "1080p", "4K"] = "720p"
    # 明确指定时，按各镜头整秒之和校验，避免合成阶段直接截断台词。
    total_duration: int | None = Field(None, ge=4)
    enable_subtitles: bool = True
    watermark: bool = False
    # 开启后仍由上一镜 last_frame 决定是否衔接，独立镜头并行生成。
    enable_frame_continuity: bool = False
    enable_dialogue: bool = True
    enable_background_music: bool = True
    enable_ambient_sound: bool = True
    # 混音使用线性倍数。若要节省生成成本，使用上面的开关关闭整轨。
    dialogue_volume: float = Field(1, ge=0)
    background_music_volume: float = Field(0.45, ge=0)
    ambient_sound_volume: float = Field(0.35, ge=0)
    # 角色编号到参考音频地址，模型只需返回编号。
    voices: dict[str, str] = Field(default_factory=dict)
    fps: int = Field(30, ge=1, le=120)

    def prompt(self) -> str:
        # 模型只需要角色标识，避免将带签名的参考音频 URL 发进提示词。
        values = self.model_dump_json(exclude={"voices"}, exclude_none=True)
        return f"成片参数（时长单位为秒）：{values}。可用声线编号：{list(self.voices)}"

    def enabled(self, kind: AudioTypeEnum) -> bool:
        return getattr(self, f"enable_{kind.value}")


def resolve_options(text: str, defaults: VideoOptions, overrides: dict) -> VideoOptions:
    """显式参数优先。只解析明确的全片要求，避免把分镜时间点当作总时长。"""
    values = defaults.model_dump()
    ratio = re.search(r"(?<![\d:])(16:9|4:3|1:1|3:4|9:16|21:9)(?![\d:])", text.replace("：", ":"))
    if ratio:
        values["ratio"] = ratio[1]
    resolution = re.search(r"(?i)\b(480p|720p|1080p|4k)\b", text, re.ASCII)
    if resolution:
        values["resolution"] = "4K" if resolution[1].lower() == "4k" else resolution[1].lower()
    if re.search(r"(禁止|无需|不要|不加|不显示|无|关闭)(?:生成|添加|烧录|显示)?(?:任何|所有|台词|对白)?字幕", text):
        values["enable_subtitles"] = False
    if re.search(r"(禁止|不要|无|关闭)(?:添加)?水印", text):
        values["watermark"] = False
    duration = re.search(r"(?:总时长|全片时长|视频时长|时长控制在)\D{0,10}(\d+)\s*秒", text)
    if duration:
        values["total_duration"] = int(duration[1])
    return VideoOptions.model_validate(values | overrides)


class QueueOptions(Options):
    concurrency: PositiveInt = 5
    timeout_seconds: PositiveInt = 1800
    starts_per_second: PositiveFloat | None = 1

class MediaSettings(Options):

    image: QueueOptions = QueueOptions(concurrency=20, timeout_seconds=600, starts_per_second=1)
    audio: QueueOptions = QueueOptions(concurrency=5, timeout_seconds=900, starts_per_second=1)
    video: QueueOptions = QueueOptions(concurrency=5, timeout_seconds=3600, starts_per_second=1)
    merge: QueueOptions = QueueOptions(concurrency=20, timeout_seconds=1800)
    plan: QueueOptions = QueueOptions(concurrency=20, timeout_seconds=1800)

    # 每个视频请求的参考素材上限，不能超过请求协议允许的范围。
    max_images: int = Field(9, ge=1, le=9)
    max_videos: int = Field(3, ge=1, le=3)

    # 所有等待时间均以秒计。attempts 包含首次请求。
    audio_attempts: PositiveInt = 5
    request_timeout: PositiveFloat = 200
    download_timeout: PositiveFloat = 60

    # 正常轮询间隔与连续异常退避分开，poll_timeout 覆盖整个查询阶段。
    poll_seconds: PositiveFloat = 10
    poll_timeout: PositiveInt = 1800
    poll_attempts: PositiveInt = 5
    retry_delay: PositiveFloat = 2
    retry_max_delay: PositiveFloat = 60
    heartbeat_seconds: PositiveInt = 10

    # 自动重试耗尽后，异步任务等待前端发出恢复信号的时长。
    retry_window: PositiveInt = 3600
    model_timeout: PositiveFloat = 300
    default_tokens: PositiveInt = 25000
    script_tokens: PositiveInt = 32000
    storyboard_tokens: PositiveInt = 50000

    # 所有队列的默认配置
    default_queue: QueueOptions = Field(
        default_factory=QueueOptions
    )

    # 动态读取各个队列的独立配置
    queues: dict[str, QueueOptions] = Field(
        default_factory=dict
    )

    def get_queue(self, name: str) -> QueueOptions:
        """获取队列配置，未配置的参数继承默认值。"""
        policy = self.queues.get(name)

        if policy is None:
            return self.default_queue

        return self.default_queue.model_copy(
            update=policy.model_dump(exclude_unset=True)
        )
