from enum import Enum, StrEnum

from pydantic import BaseModel, Field


# 意图枚举类
class IntentEnum(StrEnum):
    # 视频创作
    VIDEO_CREATION = "video_creation"
    # 图片生成
    IMAGE_GENERATION = "image_generation"
    # 视频拆解
    VIDEO_BREAKDOWN = "video_breakdown"
    # 视频剪辑
    VIDEO_EDITING = "video_editing"
    # smart_editing
    SMART_EDITING = "smart_editing"
    # 视频混剪
    VIDEO_MIXING = "video_mixing"
    #
    QUICK_SEPARATION = "quick_separation"
    #
    QUALITY_ENHANCEMENT = "quality_enhancement"
    # 其他
    OTHER = "other"

class IntentRecognition(BaseModel):
    intent:IntentEnum = Field(description="意图字段",default=IntentEnum.VIDEO_CREATION)

    secondary_intents:list[str] = Field(description="次要的意图取值")

    task_summary:str = Field(description="简短的中文描述一下用户希望完成的任务")

    reason:str = Field(description="简短的中文说明分类依据")

    needs_clarification:bool = Field(description="是否需要澄清任务方向，使用布尔值,true:代表需要澄清，意图不明确，false:代表不用澄清",default=False)

    clarification_question:str = Field(description="需要澄清时填写一个简短问题，否则填写空字符串，true时需要一个简短问题")

