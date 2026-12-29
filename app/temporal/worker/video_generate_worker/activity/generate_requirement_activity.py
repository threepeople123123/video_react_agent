from temporalio import activity

from app.agent.message.build_message import BuildMessage
from app.agent.message.build_model_option import build_model_options
from app.agent.prompt.template_prompt import REQUIREMENTS_SYSTEM_PROMPT, REQUIREMENTS_HUMAN_PROMPT
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.model.model import get_mini_model
from app.temporal.worker.video_generate_worker.schema.generate_requirment_activity_schame import \
    GenerateRequirementActivityParam
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerResult


@activity.defn
async def generate_requirement_activity(param:GenerateRequirementActivityParam) -> str:
    human=param.human
    pictures = param.pictures
    video = param.video
    trace_id = param.trace_id

    model_options = build_model_options(reasoning_effort="none").model_dump(exclude_none=True)

    # 分析需求生成脚本

    build_message = BuildMessage()
    base_messages =build_message.build_base_message(system_prompt=REQUIREMENTS_SYSTEM_PROMPT
                                     ,human_prompt=REQUIREMENTS_HUMAN_PROMPT
                                     ,human_text={"human":human}
                                     ,pictures=pictures
                                     ,video=video
                                     )
    model = await get_mini_model()
    result =await model.ainvoke(base_messages,**model_options)


    send_langfuse_trace(
        trace_id=trace_id,
        name="generate_requirement_node",
        input=base_messages,
        output=result,
    )

    return result.content


