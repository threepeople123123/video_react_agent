from pydantic import BaseModel, Field

from app.agent.message.build_message import BuildMessage
from app.agent.prompt.edit_video_prompt import USER_EDIT_VIDEO_PROMPT, SYSTEM_EDIT_VIDEO_PROMPT
from app.agent.video_generate_work_flow.video_state import DoufuAgentState
from app.common.config import settings
from app.error.error_define import ParamError
from app.log.get_logger import get_logger
from app.model.model import get_mini_model
from app.temporal.client.start_worker_client import send_worker_task
from app.las.schema.las_edit_video_schema import LasVideoEditReferenceImage, LasVideoEditRequest, LasVideoEditData
from app.temporal.worker.las_video_edit_worker.schema.edit_video_worker_schema import LasVideoEditWorkParam
from app.temporal.worker.las_video_edit_worker.worker.video_edit_worker import EditVideoTaskWorkflow

logger = get_logger(__name__)

class LasVideoEditReferenceImageSchema(BaseModel):

    # 算子视频剪辑
    las_video_edit_reference_image :list[LasVideoEditReferenceImage] | None = Field(description="图片内容和具体图片",default = None)

async def las_video_seedance_replace_node(state:DoufuAgentState)->DoufuAgentState:
    human  = state["human"]

    trace_id = state["trace_id"]

    picture  = state.get("picture",[])

    video = state.get("video",[])

    if video and len(video) > 5:
        raise ParamError("视频不能超过五个")

    if video is None:
        raise ParamError("视频不能为空")

    if picture and len(picture)>9:
        raise ParamError("图片不能超过九张")

    #解析图片和视频
    for index in range(3):
        try:
            build_message = BuildMessage()
            base_message_list = build_message.build_base_message(
                system_prompt=SYSTEM_EDIT_VIDEO_PROMPT
                ,human_prompt=USER_EDIT_VIDEO_PROMPT
                ,human_text={"human":human}
                ,pictures=picture
                ,video=video
            )
            mini_model = await get_mini_model()
            structured_model = mini_model.with_structured_output(LasVideoEditReferenceImageSchema)
            result = await structured_model.ainvoke(base_message_list)

            las_request = LasVideoEditRequest(
                data=LasVideoEditData(
                    video_url=video
                    , reference_images=result.las_video_edit_reference_image
                    , task_description=human
                    , output_tos_path=settings.volcengine_las_output_tos_path
                )
            )

            # 构建参数
            worker_param = LasVideoEditWorkParam(
                trace_id=trace_id
                ,request=las_request
                ,media=settings.media
                ,temporal_queue = settings.temporal_edit_queue
            )

            # worker结果
            worker_result = await send_worker_task(
                param = worker_param
                ,worker=EditVideoTaskWorkflow
            )

            break
        except Exception as e:
            logger.error("报错信息：%s",e)

    return {}

