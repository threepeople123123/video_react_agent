from app.common.video_options import VideoOptions
from dataclasses import dataclass
from typing import TypedDict, Any

from app.agent.enum.message_enum import HumanTypeEnum
from app.agent.schmea.Intent_recognition_schame import IntentRecognition
from app.agent.schmea.global_material_schame import GlobalMaterial
from app.agent.schmea.storyboard_schame import MasterStoryboard


@dataclass
class ToolResponse:
    id:str

    result:str

    name:str


@dataclass
class Content:
    # 消息类型 text , file , image,audio,video
    type:HumanTypeEnum
    content:str


@dataclass
class Message:
    role:str

    content:list[Content]


class DoufuAgentState(TypedDict, total=False):

    options: VideoOptions

    output_path: str

    # 一次请求的完整路径记录id
    trace_id:str

    conversation_id:str

    global_material:GlobalMaterial

    picture:list[str]

    video:list[str]

    history:list[Message]

    # 真实回复
    human:str

    # 会话id
    conversation_id:str

    # ai回复
    assistant:str

    # 需求
    requirement:str

    # 脚本
    script:str

    # 分镜
    storyboard:MasterStoryboard

    # 用户意图
    intent:IntentRecognition

    #是否需要打断
    is_interrupt:bool

    #打断输出的内容
    interrupt_body:Any | str | dict

    # 结束语
    ending_body :Any | str | dict



