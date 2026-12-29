from uuid import uuid4
from pydantic import BaseModel, Field
from app.agent.schmea.global_material_schame import GlobalMaterial
from app.agent.schmea.storyboard_schame import MasterStoryboard
from app.common.video_options import VideoOptions, MediaSettings
from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import AudioTypeEnum
from app.volcengine.schema.volcengine_result_execute_schema import Subtitle


# 任务返回数据
class GenerateVideoWorkerResult(BaseModel):

    video_index:int = Field(description="视频位置",default=0)

    video_url:str | None = Field(description="视频下载url",default=None)

    return_last_frame:str | None = Field(description="视频最后一帧的照片",default=None)

    video_type:str = Field(description="视频类型",default="")

    audio_index: int = Field(description="音频位置",default=0)

    audio_format:str = Field(description="音频类型",default="")

    audio_type:AudioTypeEnum | None = Field(default=None, description="""
    background_music:背景音乐;
    dialogue：对话声音;
    ambient_sound：环境声音（例如：周围的车声，周围人哈哈哈大笑声音，青蛙呱呱叫等等，不是画面里面直接人物对话的声音，统统都可以称为环境声音）。
    """)

    audio_urls:list[str]  | None= Field(description="音频下载地址",default=None)

    audio_srt_or_jsonl_url:str = Field(description="音频字幕下载地址",default="")

    video_exception:str = Field(description="视频报错信息",default="")

    audio_exception:str = Field(description="音频报错信息",default="")

    image_exception:str = Field(description="生成公共素材错误",default="")

    global_material_url:list[str] |None = Field(description="公共素材地址",default=None)

    subtitles: list[Subtitle] | None  = Field(description="音频下载地址和类型",default=None)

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


