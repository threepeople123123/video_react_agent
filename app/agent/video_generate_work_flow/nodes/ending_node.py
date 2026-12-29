from app.agent.video_generate_work_flow.video_state import DoufuAgentState


async def ending_node(state:DoufuAgentState)->DoufuAgentState:
    ending_body = state.get("ending_body","")

    # 发送到指定的消息中


    return {}