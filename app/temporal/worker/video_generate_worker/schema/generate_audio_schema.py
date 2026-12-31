from pydantic import BaseModel, Field

from app.agent.schmea.storyboard_schame import StoryboardAudio
from app.volcengine.schema.volcengine_result_execute_schema import Subtitle


class GenerateAudioActivityParam(BaseModel):
    attempt: int = Field(1, ge=1)
    voice_urls: list[str] = Field(default_factory=list, max_length=6)
    enable_subtitles: bool = True
    storyboard_audio: StoryboardAudio
    trace_id: str
    picture_url_list: list[str] = Field(default_factory=list)
    video_url_list: list[str] = Field(default_factory=list)

# 音频返回数据
class GenerateAudioActivityResult(BaseModel):
    audio_urls:list[str] | None = Field(description="音频url",default=None)
    video_index:int  = Field(description="视频下标",default=0)
    audio_index:int  = Field(description="视频下标",default=0)
    audio_format:str | None = Field(description="音频类型",default=None)
    audio_type:str | None = Field(description="音频类型",default=None)
    subtitles:list[Subtitle] | None = Field(description="字幕类型和下载url")
