from typing import Literal, Annotated

from pydantic import BaseModel, Field

from app.common.config import settings
from app.error.error_define import AppException
from app.volcengine.schema.volcengine_build_message_schema import VideoContent, VideoUrl, ImageUrl, ImageContent, \
    ContentItem, \
    TextContent, AudioContent, AudioUrl, SeedanceVideoMessageBody, SeedanceAudioMessageBody, AudioConfig, IncludeType, \
    SeedanceImageMessageBody


def _build_content(human:str,picture:list[str] | None ,video:list[str]| None = None
                   ,return_last_frame:bool = False,generate_audio:bool=False,draft:bool=False,first_frame:str|None=None
                   ,audio:list[str] | None = None):
    content: list[ContentItem] = []
    if human:
        content.append(TextContent(text=human))
    if picture:
        content.extend([
            ImageContent(image_url=ImageUrl(url=item))
            for item in (picture or [])
            if item and item.strip()

        ])
    if video:
        content.extend([
            VideoContent(video_url=VideoUrl(url=item))
            for item in (video or [])
            if item and item.strip()
        ])
    if audio:
        content.extend([
            AudioContent(audio_url=AudioUrl(url=item))
            for item in (audio or [])
            if item and item.strip()

        ])

    # 是否有首帧图片
    if first_frame:
        content.append(ImageContent(image_url=ImageUrl(url=first_frame), role="first_frame"))
    return content

def build_seedance_video_message(human:str,picture:list[str] | None = None
                                 ,video:list[str]| None = None
                                 ,return_last_frame:bool = False
                                 ,generate_audio:bool=False
                                 ,draft:bool=False
                                 ,first_frame:str|None=None)->SeedanceVideoMessageBody:
    if None is human:
        raise AppException(message="描述为空")

    content = _build_content(
        human=human,
        picture=None if first_frame else picture,
        video=None if first_frame else video,
        first_frame=first_frame,
    )

    return SeedanceVideoMessageBody(content=content,return_last_frame=return_last_frame,generate_audio=generate_audio,draft=draft)





# 构建seedance音频
def build_seedance_audio_message(human:str
                                 ,model:str
                                 ,picture:str | None = None
                                 ,video:list[str]| None = None
                                 ,audio:list[str] | None = None
                                 ,output_format:Literal["wav","mp3","pcm","ogg_opus"]="wav"
                                ,audio_config:AudioConfig = AudioConfig()
                                ,include:list[IncludeType] | None = ["subtitles.srt", "subtitles.jsonl"]
            )->SeedanceAudioMessageBody:


    content = _build_content(human=human,picture=[picture],video=video,audio=audio)

    return SeedanceAudioMessageBody(content=content,model=model,output_format=output_format,audio_config=audio_config,include=include)


def build_seedance_images_message(human:str= ""
                                  , model:str=settings.volcengine_image_model
                                  , watermark:bool= False
                                  , image:str| list[str] | None = None
                                  ) -> SeedanceImageMessageBody:
    if not human or not human.strip():
        raise AppException(message="描述为空")

    return SeedanceImageMessageBody(model=model, image=image, watermark=watermark, prompt=human)


