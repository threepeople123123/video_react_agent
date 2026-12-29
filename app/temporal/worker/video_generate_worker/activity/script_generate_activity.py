from temporalio import activity

from app.agent.message.build_message import BuildMessage
from app.agent.message.build_model_option import build_model_options
from app.agent.prompt.template_prompt import SCRIPT_SYSTEM_PROMPT, SCRIPT_HUMAN_PROMPT
from app.common.config import settings
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.model.model import get_mini_model
from app.temporal.worker.video_generate_worker.schema.script_generate_schema import ScriptGenerateParam


@activity.defn
async def script_generate_activity(param:ScriptGenerateParam):
    requirement = param.requirement
    trace_id = param.trace_id
    global_material = param.global_material
    model_options = build_model_options(reasoning_effort="none").model_dump(exclude_none=True)

    model_options["max_tokens"] = settings.media.script_tokens
    assets = (global_material.assets or []) if global_material else []
    human_text = {
        "human": requirement,
        "global_material": "\n".join(f"{item.name}: {item.description}" for item in assets),
    }
    model = await get_mini_model()

    build_message = BuildMessage()
    base_messages = build_message.build_base_message(
        system_prompt=SCRIPT_SYSTEM_PROMPT
        , human_prompt=SCRIPT_HUMAN_PROMPT
        , human_text=human_text
    )

    parts: list[str] = []
    finish_reason = None
    async for chunk in model.astream(base_messages, **model_options):
        if chunk.text:
            parts.append(chunk.text)
        if reason := chunk.response_metadata.get("finish_reason"):
            finish_reason = reason

    if finish_reason == "length":
        raise ValueError("总脚本达到模型输出上限，结果不完整")
    if finish_reason != "stop":
        raise ValueError(f"总脚本生成未正常结束（{finish_reason or '未收到结束状态'}）")

    script = "".join(parts)

    send_langfuse_trace(
        trace_id=trace_id,
        name="script_generate_node",
        input=base_messages,
        output=script,
    )

    if not script.strip():
        raise ValueError("总脚本节点返回了空脚本")
    return {"script": script}
