from temporalio import activity
from temporalio.exceptions import ApplicationError

from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerParam


@activity.defn
async def plan_video(param: GenerateVideoWorkerParam) -> GenerateVideoWorkerParam:
    # 复用原图，停在视频投递前，避免在当前工作流中再次启动同名工作流。
    from app.agent.video_generate_work_flow.video_graph import get_video_generate_graph

    state = await get_video_generate_graph().ainvoke(
        dict(
            human=param.request_text
            ,trace_id=param.trace_id
            ,options=param.options
            ,picture=param.picture_url_list
            ,video=param.video_url_list
        ),
        interrupt_before=["video_generate_node"],
    )
    if not state.get("storyboard"):
        raise ApplicationError(state["intent"].clarification_question or "当前任务需要视频创作需求")
    param.master_storyboard = state["storyboard"]
    param.global_material = state.get("global_material")
    return param
