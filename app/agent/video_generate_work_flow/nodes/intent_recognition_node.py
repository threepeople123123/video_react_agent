from app.agent.message.build_message import BuildMessage
from app.agent.prompt.template_prompt import INTENT_RECOGNITION_SYSTEM_PROMPT, INTENT_RECOGNITION_USER_PROMPT
from app.agent.schmea.Intent_recognition_schame import IntentRecognition
from app.agent.video_generate_work_flow.video_state import DoufuAgentState
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.model.model import get_mini_model


logger = get_logger(__name__)
async def intent_recognition_node(state:DoufuAgentState)->DoufuAgentState:
    # 意图识别
    human = state["human"]
    history = state.get("history",[])
    trace_id = state["trace_id"]

    mini_model = await get_mini_model()

    structured_model = mini_model.with_structured_output(IntentRecognition)

    build_message = BuildMessage()

    error:str = ""
    for index in range(3):
        try:

            base_message_list = build_message.build_base_message(
                system_prompt=INTENT_RECOGNITION_SYSTEM_PROMPT
                ,human_prompt=INTENT_RECOGNITION_USER_PROMPT
                ,human_text={
                    "human":human
                    ,"error":error
                }
                ,history_message=history
            )
            result = await structured_model.ainvoke(base_message_list)

            if result is None:
                raise ValueError("模型未返回意图识别结果")
            # 发送langfuse进行记录
            send_langfuse_trace(
                trace_id=trace_id
                , name="intent_recognition_node"
                , input=base_message_list
                , output=result
            )

            return {"intent":result}
        except Exception as e:
            if index == 2:
                raise
            error= str(e)
            logger.error("报错信息：%s",e)


    return {}
