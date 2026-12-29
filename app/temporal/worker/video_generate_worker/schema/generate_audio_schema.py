from pydantic import BaseModel, Field

from app.agent.schmea.storyboard_schame import StoryboardAudio


class GenerateAudioParam(BaseModel):
    attempt: int = Field(1, ge=1)
    voice_urls: list[str] = Field(default_factory=list, max_length=6)
    enable_subtitles: bool = True
    storyboard_audio: StoryboardAudio
    trace_id: str
    picture_url_list: list[str] = Field(default_factory=list)
    video_url_list: list[str] = Field(default_factory=list)