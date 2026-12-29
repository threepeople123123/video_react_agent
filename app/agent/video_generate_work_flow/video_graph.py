from langgraph.constants import START, END
from langgraph.graph import StateGraph

from app.agent.schmea.Intent_recognition_schame import IntentEnum
from app.agent.video_generate_work_flow.nodes.ending_node import ending_node
from app.agent.video_generate_work_flow.nodes.generate_requirement_node import generate_requirement_node
from app.agent.video_generate_work_flow.nodes.generate_script_node import script_generate_node
from app.agent.video_generate_work_flow.nodes.global_material_node import global_material_node
from app.agent.video_generate_work_flow.nodes.intent_recognition_node import intent_recognition_node
from app.agent.video_generate_work_flow.nodes.las_video_seedance_replace_node import las_video_seedance_replace_node
from app.agent.video_generate_work_flow.nodes.storyboard_generate_node import storyboard_generate_node
from app.agent.video_generate_work_flow.nodes.video_generate_node import video_generate_node
from app.agent.video_generate_work_flow.video_state import DoufuAgentState


def _after_intent_recognition_node(state:DoufuAgentState)->str:
    intent = state["intent"]
    # 是否需要提问
    if intent.needs_clarification:
        return "end"
    if intent.intent in (IntentEnum.VIDEO_CREATION, IntentEnum.OTHER):
        return IntentEnum.VIDEO_CREATION
    if intent.intent == IntentEnum.VIDEO_EDITING:
        return IntentEnum.VIDEO_EDITING
    # 当前图只实现视频创作，其余意图交给结束节点处理。
    return "end"

def _build_graph():
    build = StateGraph(DoufuAgentState)
    build.add_node("intent_recognition_node",intent_recognition_node)
    build.add_node("generate_requirement_node",generate_requirement_node)
    build.add_node("global_material_node",global_material_node)
    build.add_node("generate_script_node",script_generate_node)
    build.add_node("storyboard_generate_node",storyboard_generate_node)
    build.add_node("video_generate_node",video_generate_node)
    build.add_node("las_video_seedance_replace_node",las_video_seedance_replace_node)
    build.add_node("ending_node",ending_node)


    build.add_edge(START,"intent_recognition_node")
    build.add_conditional_edges(
        "intent_recognition_node"
        ,_after_intent_recognition_node
        ,{
            # 生成视频路线
            IntentEnum.VIDEO_CREATION.value:"generate_requirement_node"

            # 视频剪辑
            ,IntentEnum.VIDEO_EDITING:"las_video_seedance_replace_node"

            # 没有命中任何意图，直接结束
            , "end": "ending_node"
        }
    )

    # 视频剪辑路由
    build.add_edge("las_video_seedance_replace_node","ending_node")

    # 视频生成工作流
    build.add_edge("generate_requirement_node","global_material_node")
    build.add_edge("global_material_node","generate_script_node")
    build.add_edge("generate_script_node","storyboard_generate_node")
    build.add_edge("storyboard_generate_node","video_generate_node")
    build.add_edge("video_generate_node","ending_node")

    # 结束节点
    build.add_edge("ending_node",END)

    return build.compile()

_graph = _build_graph()

def get_video_graph():
    return _graph


def get_video_generate_graph():
    return _graph
