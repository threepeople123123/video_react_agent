# 文本消息
from typing import Literal, Annotated

from pydantic import BaseModel, Field

class TextContent(BaseModel):
    type: Literal["text"] = "text"
    text: str

# 消息内容
class ImageUrl(BaseModel):
    url: str

# 图片消息
class ImageContent(BaseModel):
    type: Literal["image_url"] = "image_url"
    image_url: ImageUrl
    role: Literal["reference_image","first_frame","last_frame"] = "reference_image"

# 视频内容
class VideoUrl(BaseModel):
    url: str

# 视频消息
class VideoContent(BaseModel):
    type:Literal["video_url"] = "video_url"
    video_url:VideoUrl
    role: Literal["reference_video"] = "reference_video"

class AudioUrl(BaseModel):
    url: str

# 音频消息
class AudioContent(BaseModel):
    type:Literal["audio_url"] = "audio_url"
    audio_url:AudioUrl
    role: Literal["reference_audio"] = "reference_audio"

ContentItem = Annotated[
    TextContent | ImageContent | VideoContent | AudioContent,
    Field(discriminator="type"),
]

class SeedanceVideoMessageBody(BaseModel):
    # 具体的消息体
    content: list[ContentItem]
    # 是否生成尾帧图片
    return_last_frame:bool=False
    # 是否生成同步音频
    generate_audio:bool=False
    # 样片模式，默认关闭
    draft:bool=False
    watermark: bool = False
    resolution:Literal["480p","720p","1080p","4K"] = "720p"
    ratio:Literal["16:9","4:3","1:1","3:4","9:16","21:9"] = "9:16"

class AudioConfig(BaseModel):
    sample_rate:int|None = 44100
    speech_rate:int|None = 0
    loudness_rate:int|None =0
    pitch_rate:int|None = None

type IncludeType = Literal[
    "video_url",
    "subtitles.srt",
    "subtitles.jsonl",
    "subtitles_source.srt",
    "subtitles_source.jsonl",
]

# seedance音频消息体
class SeedanceAudioMessageBody(BaseModel):
    model:str
    content:list[ContentItem]
    output_format:Literal["wav","mp3","pcm","ogg_opus"]="wav"
    audio_config:AudioConfig
    include:list[IncludeType] | None =["subtitles.srt","subtitles.jsonl"]

class SequentialImageGenerationOptions(BaseModel):
    max_images: int = Field(default=15, ge=1, le=15)


class OptimizePromptOptions(BaseModel):
    mode: Literal["standard", "fast"] = "standard"


class ImageGenerationTool(BaseModel):
    type: Literal["web_search"]

# 图片生成请求体；不同模型支持的可选参数不同。
class SeedanceImageMessageBody(BaseModel):
    model: str
    prompt: str
    # 参考图 URL 或 data:image/...;base64,...，支持单图或多图。
    image: str | list[str] | None = None
    # 尺寸和输出格式的默认值由所选模型决定。
    size: str | None = None
    seed: int | None = Field(default=None, ge=-1, le=2147483647)
    guidance_scale: float | None = Field(default=None, ge=1, le=10)
    sequential_image_generation: Literal["auto", "disabled"] | None = None
    sequential_image_generation_options: SequentialImageGenerationOptions | None = None
    response_format: Literal["url", "b64_json"] = "url"
    output_format: Literal["png", "jpeg"] | None = None
    stream: bool = False
    watermark: bool = False
    optimize_prompt_options: OptimizePromptOptions | None = None
