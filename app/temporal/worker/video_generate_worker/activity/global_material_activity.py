from temporalio import activity

from app.agent.message.build_message import BuildMessage
from app.agent.message.build_model_option import build_model_options
from app.agent.prompt.template_prompt import GLOBAL_MATERIAL_SYSTEM_PROMPT, GLOBAL_MATERIAL_USER_PROMPT
from app.agent.schmea.global_material_schame import GlobalMaterial
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.model.model import get_mini_model
from app.temporal.worker.video_generate_worker.schema.global_material_schame import GlobalMaterialParam

logger = get_logger(__name__)

@activity.defn
async def global_material_activity(param:GlobalMaterialParam) -> GlobalMaterial:
    requirement = param.requirement
    trace_id = param.trace_id
    picture = param.pictures
    video = param.video

    error:str=""
    build_message = BuildMessage()

    model_options  = build_model_options(reasoning_effort="none").model_dump(exclude_none=True)

    model = await get_mini_model()
    structured_model = model.with_structured_output(GlobalMaterial)

    for index in range(2):
        try:
            base_message_list = build_message.build_base_message(
                system_prompt=GLOBAL_MATERIAL_SYSTEM_PROMPT
                , human_prompt=GLOBAL_MATERIAL_USER_PROMPT
                , human_text={"human": requirement, "error": error}
                , video=video
                , pictures=picture
            )
            result = await structured_model.ainvoke(base_message_list,**model_options)

            if result is None:
                raise ValueError("模型未返回公共素材计划")
            send_langfuse_trace(
                trace_id=trace_id
                , name="global_material_node"
                , input=base_message_list
                , output=result
            )
            return result

        except Exception as exc:
            if index == 1:
                raise
            error = str(exc)
            logger.warning("公共素材计划生成失败 trace=%s error=%s", trace_id, type(exc).__name__)
