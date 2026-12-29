import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, ValidationInfo, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=3000)]


class Style(BaseModel):
    name: Text
    prompt: Text

    @field_validator("prompt")
    @classmethod
    def flexible_timing(cls, value: str) -> str:
        fixed_time = r"(?:\d+(?:\.\d+)?|[零一二两三四五六七八九十百半]+)\s*(?:秒|分钟|seconds?\b|s\b)|\d{1,2}[:：]\d{2}(?!\d)"
        if re.search(fixed_time, value, re.I):
            raise ValueError("风格提示词须使用相对节奏")
        return value


class ReferenceMoment(BaseModel):
    source_time_seconds: float = Field(ge=0, allow_inf_nan=False)
    reason: Text


MAX_REFERENCES = 8
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Candidate(ReferenceMoment):
    label: Label
    category: Label


class Analysis(BaseModel):
    source_summary: Text
    visual_evidence: list[Text] = Field(min_length=1, max_length=8)
    style_template: Style
    reference_moments: list[Candidate] = Field(min_length=1, max_length=MAX_REFERENCES)

    @field_validator("reference_moments")
    @classmethod
    def order_distinct_shots(cls, moments: list[Candidate]) -> list[Candidate]:
        if len({round(m.source_time_seconds, 3) for m in moments}) != len(moments):
            raise ValueError("不同候选图需要不同的原片时间")
        return sorted(moments, key=lambda m: m.source_time_seconds)


class ReviewedFrame(BaseModel):
    frame_number: int = Field(ge=1, le=MAX_REFERENCES)
    category: Label
    label: Label
    description: Text
    reason: Text


class Review(BaseModel):
    style_template: Style
    references: list[ReviewedFrame] = Field(min_length=1, max_length=MAX_REFERENCES)

    @field_validator("references")
    @classmethod
    def valid_selection(cls, frames: list[ReviewedFrame], info: ValidationInfo) -> list[ReviewedFrame]:
        count = (info.context or {}).get("frame_count", MAX_REFERENCES)
        numbers = {frame.frame_number for frame in frames}
        if len(numbers) != len(frames) or max(numbers) > count:
            raise ValueError("选图编号重复或超出本次候选范围")
        return frames


class ReferenceImage(ReferenceMoment):
    image: str = Field(description="命令行返回相对文件名，接口返回可直接展示的 data URL")
    id: str = Field(default="ref-01", max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    category: Label = "原片画面"
    label: Label = "参考画面"
    description: str = Field(default="", max_length=3000)
    origin: Literal["source_video"] = "source_video"
    use_when: Literal["no_user_images"] = "no_user_images"


class StyleResult(BaseModel):
    source_summary: str
    visual_evidence: list[str]
    style_template: Style
    reference_image: ReferenceImage
    reference_images: list[ReferenceImage] = Field(min_length=1, max_length=MAX_REFERENCES)
    application_rule: str = (
        "用户描述和上传素材决定内容、动作、画幅、时长和拍摄要求。只采用与这些要求兼容的风格。"
        "有用户图片或视频时优先使用用户素材。无用户素材时只选与意图相符的参考图，意图未明确时先展示图库。"
    )

    @model_validator(mode="before")
    @classmethod
    def read_single_image_templates(cls, data):
        if isinstance(data, dict) and "reference_images" not in data and "reference_image" in data:
            return {**data, "reference_images": [data["reference_image"]]}
        return data

    @model_validator(mode="after")
    def check_gallery(self):
        if self.reference_image != self.reference_images[0]:
            raise ValueError("封面必须对应图库第一张")
        if len({ref.id for ref in self.reference_images}) != len(self.reference_images):
            raise ValueError("参考图编号必须唯一")
        return self

    def fallback_images(self, user_images: list[str], *, matched_ids: list[str] | None = None,
                        has_user_video: bool = False) -> list[str]:
        if user_images or has_user_video or not matched_ids:
            return list(user_images)
        by_id = {ref.id: ref.image for ref in self.reference_images}
        return [by_id[key] for key in dict.fromkeys(matched_ids) if key in by_id]
