from typing import Any
from uuid import uuid4
from pydantic import BaseModel, Field
from app.agent.schmea.global_material_schame import GlobalMaterial
from app.agent.schmea.storyboard_schame import MasterStoryboard
from app.common.video_options import VideoOptions, MediaSettings
from app.temporal.worker.video_generate_worker.schema.video_activity_schema import GenerateVideoActivityResult


# 任务返回数据
class GenerateVideoWorkerResult(BaseModel):
    generate_video_activity_result :list[GenerateVideoActivityResult] = Field(description="")

    requirement:str

# 任务参数
class GenerateVideoWorkerParam(BaseModel):
    options: VideoOptions = Field(default_factory=VideoOptions)

    media: MediaSettings | None = None

    temporal_queue:str = Field(description="temproal队列",default="")

    request_text: str | None = None

    shot_indices: list[int] | None = None

    master_storyboard: MasterStoryboard  | None= Field(description="分镜信息")

    trace_id:str = Field(description="描述",default_factory=lambda: uuid4().hex)

    video_url_list: list[str] = Field(description="前端的发送视频链接",default=[])

    picture_url_list: list[str] = Field(description="前端的发送的图片链接",default=[])

    global_material:GlobalMaterial | None = Field(description="公共素材库",default=None)

    # worker结果
    generate_video_worker_result:GenerateVideoWorkerResult


# 视频整体入参
class VideoWokerParam(BaseModel):
    # 名称驱动每个activity的入参出参
    name : str = Field(description="activity名称")

    # 入参数
    param : list[Any] | None = Field(description="具体的参数",default=None)

    # 出参数
    result : list[Any] | None = Field(description="实际的返回参数",default=None)