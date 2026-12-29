from temporalio import activity

from app.agent.message.build_message import BuildMessage
from app.agent.prompt.exception_rewirte_prompt import SYSTEM_ERROR_TRANSLATE_PROMPT, USER_ERROR_TRANSLATE_PROMPT
from app.common.config import settings
from app.error.error_define import HttpError
from app.http_client.http_client import AsyncHttpClient
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.las.schema.las_edit_video_schema import LasVideoEditPollResponse
from app.log.get_logger import get_logger
from app.model.model import get_mini_model
from app.temporal.worker.las_video_edit_worker.schema.edit_video_worker_schema import LasVideoEditWorkParam

logger = get_logger(__name__)

@activity.defn
async def las_video_edit_activity(param:LasVideoEditWorkParam)->LasVideoEditPollResponse | None:
    async_client = AsyncHttpClient()
    trace_id = param.trace_id
    request = param.request

    error:Exception | None = None
    for index in range(3):
        try:
            result = await async_client.post(
                url=settings.volcengine_las_base_url
                ,data=request.model_dump(
                    mode="json"
                    ,exclude_none=True
                )
                ,headers={
                    "Content-Type" : "application/json"
                    ,"Authorization" : f"Bearer {settings.volcengine_api_key}"
                }
            )

            result.raise_for_status()
            json = result.json()

            # 发送langfuse请求信息
            send_langfuse_trace(
                trace_id=trace_id
                ,name=__name__
                ,input=param
                ,output=json
            )
            return LasVideoEditPollResponse.model_validate(json)
        except Exception as e:
            error=e
            logger.error("剪辑失败,错误信息：%s",e)
    build_message = BuildMessage()
    base_message_list = build_message.build_base_message(
        system_prompt=SYSTEM_ERROR_TRANSLATE_PROMPT
        ,human_prompt=USER_ERROR_TRANSLATE_PROMPT
        ,human_text={
            "human":error
        }
    )
    mini_model = await get_mini_model()
    error_result = await mini_model.ainvoke(base_message_list)
    raise HttpError("请求las编辑失败")
