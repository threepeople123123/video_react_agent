import json

from pydantic import ValidationError
from temporalio import activity

from app.agent.message.build_message import BuildMessage
from app.agent.message.build_model_option import build_model_options
from app.agent.prompt.template_prompt import STORYBOARD_SYSTEM_PROMPT, STORYBOARD_HUMAN_PROMPT
from app.agent.schmea.storyboard_schame import MasterStoryboard
from app.error.error_define import AppException
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.model.model import get_mini_model, settings
from app.temporal.worker.video_generate_worker.schema.storyboard_generate_schema import StoryboardGenerateParam

logger = get_logger(__name__)

@activity.defn
async def storyboard_generate_activity(param:StoryboardGenerateParam):
    requirement = param.requirement
    video = param.video
    pictures = param.pictures
    global_material = param.global_material
    script = param.script
    trace_id = param.trace_id
    human = (script or "").strip() or (requirement or "").strip()
    if not human:
        raise AppException("分镜生成失败：缺少脚本和需求")

    model = await get_mini_model()

    model_options = build_model_options(reasoning_effort="low").model_dump(exclude_none=True)

    model_options["max_tokens"] = settings.media.storyboard_tokens

    assets = (global_material.assets or []) if global_material else []
    count = len(pictures or [])
    catalog = [f"{i}={item.asset_id} {item.name}" for i, item in enumerate(assets, count + 1)]
    human = requirement
    build_message = BuildMessage()
    error_feedback = ""

    for method in ("function_calling", "json_mode"):
        if method == "function_calling":
            output_instruction = "调用一次 MasterStoryboard 工具提交完整分镜。"
        else:
            schema = json.dumps(MasterStoryboard.model_json_schema(), ensure_ascii=False)
            output_instruction = (
                "直接返回一个符合以下规范的 JSON 对象。保留用户要求和全部台词，精简重复描述。\n"
                f"{schema}"
            )

        messages = build_message.build_base_message(
            system_prompt=STORYBOARD_SYSTEM_PROMPT,
            human_prompt=STORYBOARD_HUMAN_PROMPT,
            human_text={"human": human, "error": error_feedback},
            pictures=pictures,
            video=video,
        )
        structured_model = model.with_structured_output(
            MasterStoryboard, method=method, include_raw=True, **model_options,
        )
        response = await structured_model.ainvoke(messages)
        raw = response["raw"]
        result = response["parsed"]
        parsing_error = response["parsing_error"]
        if isinstance(getattr(parsing_error, "__cause__", None), ValidationError):
            parsing_error = parsing_error.__cause__
        finish_reason = raw.response_metadata.get("finish_reason")
        refused = finish_reason == "content_filter" or bool(raw.additional_kwargs.get("refusal"))

        if not refused and finish_reason != "length" and result is not None:
            # 在创建付费素材前校验，第一次失败时把具体问题反馈给备用输出模式。
            duration = sum(shot.duration for shot in result.storyboard)
            if any(
                len(refs) > settings.media.max_images or len(set(refs)) != len(refs)
                or any(i < 1 or i > count + len(assets) for i in refs)
                for refs in (shot.reference_images or [] for shot in result.storyboard)
            ):
                error_feedback = "参考图编号越界、重复或超过数量限制"
                continue
            send_langfuse_trace(trace_id=trace_id, name="storyboard_generate_node", input=messages, output=result)
            return {"storyboard": result}

        if refused:
            error_feedback = "模型拒绝输出分镜"
        elif finish_reason == "length":
            error_feedback = "模型达到输出上限，分镜结果被截断"
        elif isinstance(parsing_error, ValidationError):
            fields = [
                issue["msg"] if not issue["loc"] and issue["type"] == "value_error"
                else ".".join(map(str, issue["loc"])) + "（" + issue["type"] + "）"
                for issue in parsing_error.errors(include_input=False, include_url=False)[:5]
            ]
            error_feedback = "字段校验失败：" + "、".join(fields)
        elif parsing_error is not None:
            error_feedback = f"无法解析模型输出（{type(parsing_error).__name__}）"
        elif method == "function_calling":
            error_feedback = "模型未返回有效的 MasterStoryboard 工具调用"
        else:
            error_feedback = "模型未返回有效的分镜 JSON"

        logger.warning(
            "分镜生成失败 trace=%s method=%s finish_reason=%s tool_calls=%d reason=%s",
            trace_id, method, finish_reason, len(raw.tool_calls), error_feedback,
        )
        send_langfuse_trace(
            trace_id=trace_id,
            name="storyboard_generate_node",
            output={"method": method, "finish_reason": finish_reason, "error": error_feedback},
        )
        if refused:
            break

    raise AppException(f"分镜生成失败：{error_feedback}")
