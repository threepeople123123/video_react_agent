from typing import Any, Literal, Self

from pydantic import BaseModel, Field, model_validator


class LasVideoEditReferenceImage(BaseModel):

    target: str = Field(description="参考对象名称")

    images: list[str] = Field(description="参考图片地址，支持 HTTP、HTTPS 和 TOS")


#  模版名称
template_name_option = Literal["模板1", "模板2", "模板3"]

class LasVideoEditMiniseriesElements(BaseModel):

    title: str = Field(description="短剧名称")

    hint: str = Field(description="短剧提示语")

    template_name: template_name_option = Field(description="短剧渲染模板")


# 贴片与正片的出入内容
transition_option = Literal["none", "fade"]

class LasVideoEditPresetIntro(BaseModel):

    transition: transition_option | None = Field(default=None, description="前贴过渡类型")

    transition_duration: float | None = Field(default=None, description="过渡时长（秒）")


class LasVideoEditExtraConfig(BaseModel):

    miniseries_elements: LasVideoEditMiniseriesElements | None = None

    preset_intro: LasVideoEditPresetIntro | None = None

# 内置的常用场景名称，和 task_description 至少传入一个。同时传入时以 task_description 为准并忽略 task_name
task_name_option =  Literal[
        "MOVIE_HIGHLIGHT_EXTRACTION",
        "HIGHLIGHT_CLIP_EXTRACTION",
        "PRODUCT_HIGHLIGHT_DETECTION",
        "SHORT_DRAMA_HIGHLIGHT_EXTRACTION",
        "SINGLE_SPEAKER_ORAL",
        "DUAL_SPEAKER_ORAL",
    ]


# 参数的配置结果，决定了当前剪辑任务是视频剪辑还是音频剪辑。
mode_option = Literal["simple", "detail"]

# 输出视频格式
output_format_type = Literal["mp4"]

class LasVideoEditData(BaseModel):
    video_url: list[str] = Field(min_length=1, description="源文件地址，支持 HTTP、HTTPS 和 TOS")

    task_name: task_name_option | None = Field(default=None, description="预置剪辑任务，有自定义需求时以自定义需求为准")

    task_description: str | None = Field(default=None, description="自定义剪辑需求")

    reference_images: list[LasVideoEditReferenceImage] | None = Field(
        default=None, description="参考图像，仅在未启用 ASR 时生效"
    )

    output_tos_path: str | None = Field(default=None, description="视频片段的 TOS 输出目录")

    mode: mode_option | None = Field(default="simple", description="视频剪辑模式")

    enable_asr: bool | None = Field(default=None, description="是否启用 ASR 语义增强")

    min_clip_duration: int | None = Field(default=None, ge=1, le=1800, description="最短片段时长（秒）")

    max_clip_duration: int | None = Field(
        default=None, ge=0, le=1800, description="最长片段时长（秒），0 表示不限"
    )

    max_clip_count: int | None = Field(default=None, ge=0, le=50, description="最大片段数，0 表示不限")

    extra_config: LasVideoEditExtraConfig | None = None

    output_format: output_format_type | None = Field(default=None, description="输出视频格式")

    @model_validator(mode="after")
    def validate_edit_options(self) -> Self:

        has_description = bool(self.task_description and self.task_description.strip())

        if not self.task_name and not has_description:
            raise ValueError("task_name 和 task_description 至少提供一个")

        audio_only = self.mode is None and self.enable_asr is True

        if self.mode == "simple" and self.enable_asr:
            raise ValueError("simple 模式不支持 enable_asr=true")

        if not has_description and self.task_name in ("SINGLE_SPEAKER_ORAL", "DUAL_SPEAKER_ORAL") and not audio_only:
            raise ValueError("预置口播任务要求启用 ASR 并省略 mode")

        if not audio_only and not self.output_tos_path:
            raise ValueError("视频剪辑需要提供 output_tos_path")

        if self.extra_config is not None and (self.mode != "detail" or not self.enable_asr):
            raise ValueError("extra_config 要求 mode=detail 且 enable_asr=true")

        if self.max_clip_duration and self.max_clip_duration < (self.min_clip_duration or 1):
            raise ValueError("max_clip_duration 必须大于或等于 min_clip_duration，或设为 0")

        return self

# 算子 ID
operator_id_type = Literal["las_video_edit_worker"]

class LasVideoEditRequest(BaseModel):
    """火山引擎 LAS 视频智能剪辑 Submit 请求体。"""
    operator_id: operator_id_type = Field(description="算子id",default="las_video_edit_worker")

    operator_version: str = Field(description="算子版本",default="v1")

    data: LasVideoEditData = Field(description="剪辑视频的消息体")



# 返回信息
class LasVideoEditPollMetadata(BaseModel):
    task_id: str
    task_status: Literal["PENDING", "RUNNING", "COMPLETED", "FAILED", "TIMEOUT"]
    submit_time: str | None = Field(default=None, description="提交时间（ISO 8601）")
    end_time: str | None = Field(default=None, description="结束时间（ISO 8601）")
    business_code: str | None = None
    error_msg: str | None = None

class LasVideoEditClipInfo(BaseModel):

    clip_id: str

    source_id: str

    start_time: str = Field(description="片段开始时间（HH:MM:SS.mmm）")

    end_time: str = Field(description="片段结束时间（HH:MM:SS.mmm）")

    duration: float = Field(description="片段时长（秒）")

    description: str | None = None

    dialogue: str | None = None

    clip_url: str | None = None

    file_size: int | None = Field(default=None, description="片段文件大小（字节）")

    confidence: float | None = None

    meta: dict[str, Any] | None = Field(default=None, description="自定义数据和音频语义标签")

    preset_start_time: str | None = None

    preset_end_time: str | None = None

    preset_duration: float | None = None

    preset_description: str | None = None

class LasVideoEditSourceInfo(BaseModel):

    episode: int | None = None

    source_id: str

    source_index: int = Field(description="源文件在请求列表中的索引，从 0 开始")

    video_url: str

    media_type: str | None = None

    status: Literal["SUCCEEDED", "FAILED"]

    file_size: int | None = Field(default=None, description="源文件大小（字节）")

    duration: float | None = Field(default=None, description="源文件时长（秒）")

    resolution: str | None = None

    candidate_clip_count: int | None = None

    selected_clip_count: int | None = None

    business_code: str | None = None

    error_msg: str | None = None

class LasVideoEditPollData(BaseModel):
    total_segments: int | None = None
    clips: list[LasVideoEditClipInfo] | None = None
    videos: list[LasVideoEditSourceInfo] | None = None
    video_duration: float | None = Field(default=None, description="原始源文件时长（秒）")
    resolution: str | None = None

class LasVideoEditPollResponse(BaseModel):
    """火山引擎 LAS 视频智能剪辑 Poll 响应体。"""
    metadata: LasVideoEditPollMetadata

    data: LasVideoEditPollData | None = Field(default=None, description="处理结果，可能为占位数据")
