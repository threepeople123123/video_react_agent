from app.common.video_options import VideoOptions
from pydantic import BaseModel, Field


class GenerateVideoParam(BaseModel):
    options: VideoOptions = Field(default_factory=VideoOptions)
    task_id: str | None = None  # 查询失败时恢复原来的远端任务
    first_frame: str | None = None
    index: int
    duration: int = Field(ge=4, le=15)
    video_prompt: str
    return_last_frame: bool
    global_common: str
    trace_id: str
    picture_url_list: list[str] = Field(default_factory=list)
    video_url_list: list[str] = Field(default_factory=list)