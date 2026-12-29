from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.common.config import settings
from app.common.video_options import VideoOptions, resolve_options


class VideoStateGenerateSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    picture: list[str] = Field(default_factory=list)
    video: list[str] = Field(default_factory=list)
    human: str = Field(min_length=1)
    options: VideoOptions = Field(default_factory=VideoOptions)

    @field_validator("picture", "video")
    @classmethod
    def clean_urls(cls, urls):
        # 先去空白、按原顺序去重，确保规划和执行使用相同的素材编号。
        return list(dict.fromkeys(url for url in urls if url))

    @model_validator(mode="after")
    def apply_defaults(self):
        # 在 FastAPI 入参校验阶段完成解析，错误的时长等参数直接返回 422。
        overrides = self.options.model_dump(exclude_unset=True)
        self.options = resolve_options(self.human, settings.video_defaults, overrides)
        return self
