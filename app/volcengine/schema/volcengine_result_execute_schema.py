import time

from pydantic import BaseModel, Field
from typing import Optional, Literal


class AudioUrl(BaseModel):
    url: str
    description:str | None = Field(description="描述",default="暂无描述")
    type:Literal["speaker","sfx","bgm","composite"] = Field(default="speaker")


class Subtitle(BaseModel):
    format:Literal["srt","jsonl"]
    url: str


class AudioContent(BaseModel):
    video_url: Optional[str] | None = None
    audios: list[AudioUrl] = Field(default=[])
    subtitles: list[Subtitle] | None = None


class AudioConfig(BaseModel):
    sample_rate: int = Field(default= 0)
    speech_rate: int = Field(default= 0)
    loudness_rate: int = Field(default= 0)
    pitch_rate: int = Field(default= 0)


class Usage(BaseModel):
    duration_ms: int
    final_duration_ms: int

class SubtitlesSource(BaseModel):
    format:Literal["srt","jsonl"]
    url:str


class SeedanceAudioResponse(BaseModel):
    id : str | None = Field(default=None)
    model: str| None = Field(default=None)
    content: AudioContent| None = Field(default=None)
    output_format: str| None= Field(default=None)
    audio_config: AudioConfig| None= Field(default=None)
    subtitles_source:SubtitlesSource| None = Field(default=None)
    created: int = Field(default=int(time.time()))
    usage: Usage| None = Field(default=None)