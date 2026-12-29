from app.agent.message.build_message import BuildMessage
from app.agent.message.build_model_option import build_model_options
from app.agent.prompt.template_prompt import REQUIREMENTS_SYSTEM_PROMPT, REQUIREMENTS_HUMAN_PROMPT
from app.agent.video_generate_work_flow.video_state import DoufuAgentState
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.model.model import get_mini_model

logger = get_logger(__name__)


async def generate_requirement_node(state:DoufuAgentState)->DoufuAgentState:
    human = state["human"]
    if options := state.get("options"):
        human += "\n" + options.prompt()
    history = state.get("history",[])
    picture = state.get("picture",[])
    video = state.get("video",[])
    trace_id = state["trace_id"]

    model_options = build_model_options(reasoning_effort="none").model_dump(exclude_none=True)

    # 分析需求生成脚本

    build_message = BuildMessage()
    base_messages =build_message.build_base_message(system_prompt=REQUIREMENTS_SYSTEM_PROMPT
                                     ,human_prompt=REQUIREMENTS_HUMAN_PROMPT
                                     ,human_text={"human":human}
                                     ,pictures=picture
                                     ,video=video
                                    ,history_message=history
                                     )
    model = await get_mini_model()
    result =await model.ainvoke(base_messages,**model_options)


    send_langfuse_trace(
        trace_id=trace_id,
        name="generate_requirement_node",
        input=base_messages,
        output=result,
    )


    update:DoufuAgentState  = {}

    update["requirement"] = str(result.content)

    return update
