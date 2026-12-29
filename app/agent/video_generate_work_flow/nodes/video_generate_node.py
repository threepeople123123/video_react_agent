from app.common.config import settings
from app.agent.video_generate_work_flow.video_state import DoufuAgentState
from app.error.error_define import AppException
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.temporal.client.start_worker_client import send_worker_task
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerParam
from app.temporal.worker.video_generate_worker.worker.generate_video_worker import VideoGenerateWorkflow


async def video_generate_node(state:DoufuAgentState)->DoufuAgentState:

    # 分镜需求
    storyboard = state["storyboard"]
    video = state.get("video",[])
    picture = state.get("picture",[])
    trace_id = state["trace_id"]
    global_material = state.get("global_material")

    # 发送到任务队列，生成视频，链式生成,生成任务id
    if storyboard and storyboard.storyboard  and storyboard.audio and storyboard.global_common:
        param = GenerateVideoWorkerParam(
            master_storyboard=storyboard
            ,picture_url_list=picture
            ,video_url_list=video,
            trace_id=trace_id
            ,global_material=global_material
            ,options=state.get("options", settings.video_defaults)
        )
        result = await send_worker_task(param=param,worker=VideoGenerateWorkflow)
    else:
        send_langfuse_trace(
            trace_id=trace_id,
            name="video_generate_node",
            input="没有分镜视频",
            output=storyboard,
        )

        raise AppException("没有分镜视频")

    # 发送langfuse
    send_langfuse_trace(
        trace_id=trace_id,
        name="video_generate_node",
        input=[
            storyboard
            ,picture
            ,video
        ]
        ,output=result,
    )


    return {"output_path": result}
