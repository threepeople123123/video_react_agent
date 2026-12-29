from functools import lru_cache
from pathlib import Path

from app.common.video_options import MediaSettings, VideoOptions
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECTING = Path(__file__).resolve().parents[2]


class Setting(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECTING / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        env_nested_delimiter="__",
        nested_model_default_partial_update=True,
        case_sensitive=False,
    )

    media: MediaSettings = MediaSettings()

    video_defaults: VideoOptions = VideoOptions()

    # 模型api_key 和 base_url
    model:str=""
    mini_model:str=""
    api_key:str=""
    base_url:str=""
    doubao_seedance_2_0_260128:str=""

    # 火山引擎
    volcengine_ak:str= ""
    volcengine_sk:str= ""
    volcengine_api_key:str = ""
    volcengine_region:str= ""
    volcengine_audio_generate_url:str= ""
    volcengine_audio_model:str= ""
    volcengine_image_model:str= ""

    # 算子
    volcengine_las_base_url:str=""
    volcengine_las_output_tos_path:str=""

    # redis 配置
    redis_password:str=""
    redis_db:int=0
    redis_host:str=""
    redis_decode_responses:bool=False

    # temporal 任务调度
    temporal_server:str=""
    temporal_generate_video_worker_name:str= ""
    temporal_edit_video_worker_name:str= ""

    # langfuse 配置 （doufu_agent）
    langfuse_secret_key:str=""
    langfuse_public_key:str=""
    langfuse_base_url:str=""
    langfuse_doufu_agent_project_name:str=""

    #阿里云百炼平台配置
    dashscope_generate_audio_url:str=""
    dashscope_generate_audio_model:str=""
    dashscope_api_key:str=""
    dashscope_workspace:str=""
    dashscope_region:str=""

@lru_cache(maxsize=1)
def get_settings()->Setting:
    return Setting()

settings = get_settings()



