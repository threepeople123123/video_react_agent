from enum import StrEnum

from pydantic import BaseModel, Field

from app.common.video_options import MediaSettings
from app.las.schema.las_edit_video_schema import LasVideoEditRequest

class LasVideoEditActivityNameEnum(StrEnum):
    LAS_EDIT_VIDEO = "las_edit_video"


# 算子工作流参数
class LasVideoEditWorkParam(BaseModel):
    # 火山
    request : LasVideoEditRequest | None = Field(description="算子",default=None)

    trace_id : str = Field(description="trace_id")

    media: MediaSettings = Field(description="配置描述",default=MediaSettings())

    temporal_queue:str = Field(description="temporal 队列")

