from time import monotonic
from uuid import uuid4

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, Response, Path as PathParam
from fastapi.responses import FileResponse
from temporalio.client import WorkflowExecutionStatus
from temporalio.service import RPCError, RPCStatusCode

from app.temporal.client.start_worker_client import start_video_task
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerParam
from app.temporal.worker.video_generate_worker.worker.video_task_workflow import VideoTaskWorkflow

from app.agent.video_generate_work_flow.video_graph import get_video_generate_graph
from app.agent.schmea.storyboard_schame import MasterStoryboard
from app.api.schema.video_generate_schema import VideoStateGenerateSchema
from app.log.get_logger import get_logger

logger = get_logger(__name__)

video_route = APIRouter(prefix="/video_route",tags=["视频生成"])

@video_route.post(path="/generate")
async def generate(state: VideoStateGenerateSchema, response: Response) -> MasterStoryboard:
    graph = get_video_generate_graph()
    trace_id = uuid4().hex
    graph_input = {
        "trace_id": trace_id,
        "options": state.options,
        "human": state.human,
        "picture": state.picture,
        "video": state.video,
    }

    logger.info("trace_id: %s",trace_id)
    request_id = uuid4().hex[:8]
    stage = "初始化"
    started = monotonic()
    result = {}
    try:
        async for event in graph.astream(graph_input, stream_mode=["tasks", "values"], version="v2"):
            data = event["data"]
            if event["type"] == "values":
                result = data
            elif "input" in data:
                stage = data["name"]
                started = monotonic()
                logger.info("请求 %s 节点 %s 开始", request_id, stage)
            elif not data.get("error"):
                logger.info("请求 %s 节点 %s 完成，耗时 %.1f 秒", request_id, data["name"], monotonic() - started)
        if not result.get("storyboard"):
            raise HTTPException(422, result["intent"].clarification_question or "请提供视频创作需求")
        storyboard = result["storyboard"]
        response.headers["X-Task-ID"] = trace_id
    except Exception as exc:
        logger.error("请求 %s 节点 %s 失败，错误类型 %s", request_id, stage, type(exc).__name__)
        raise
    logger.info("请求 %s 分镜已返回，片段数 %d", request_id, len(storyboard.storyboard))
    return storyboard


TaskId = Annotated[str, PathParam(pattern=r"^[a-f0-9]{32}$")]


@video_route.post("/tasks", status_code=202)
async def submit(state: VideoStateGenerateSchema, request: Request):
    # 等 Temporal 确认接收再返回。规划也在后台执行，刷新页面不会再次提交。
    param = GenerateVideoWorkerParam(
        request_text=state.human
        ,master_storyboard=None
        ,options=state.options
        ,picture_url_list=state.picture
        ,video_url_list=state.video,
    )
    handle = await start_video_task(param, request.app.state.temporal)
    return {"task_id": handle.id}


async def _lookup(request: Request, task_id: str):
    handle = request.app.state.temporal.get_workflow_handle(task_id)
    try:
        info = await handle.describe()
    except RPCError as exc:
        if exc.status == RPCStatusCode.NOT_FOUND:
            raise HTTPException(404, "任务不存在") from exc
        raise HTTPException(503, "任务服务暂不可用") from exc
    # 同一 namespace 可能有其他业务的工作流，只操作本接口创建的任务类型。
    if info.workflow_type != VideoTaskWorkflow.__name__:
        raise HTTPException(404, "任务不存在")
    return handle, info.status


@video_route.get("/tasks/{task_id}")
async def progress(request: Request, task_id: TaskId):
    handle, status = await _lookup(request, task_id)
    result = {
        "task_id": task_id
        ,"status": status.name.lower()
    }
    if status == WorkflowExecutionStatus.RUNNING:
        try:
            result.update(await handle.query(VideoTaskWorkflow.progress))
        except RPCError as exc:
            raise HTTPException(503, "进度暂不可用，请稍后查询") from exc
    elif status == WorkflowExecutionStatus.COMPLETED:
        result["result_url"] = f"/video_route/tasks/{task_id}/result"
    return result


@video_route.post("/tasks/{task_id}/cancel", status_code=202)
async def cancel(request: Request, task_id: TaskId):
    handle, status = await _lookup(request, task_id)
    if status != WorkflowExecutionStatus.RUNNING:
        return {"status": status.name.lower()}
    await handle.cancel()
    return {"status": "cancel_requested"}


@video_route.post("/tasks/{task_id}/retry", status_code=202)
async def retry(request: Request, task_id: TaskId, retry_round: int):
    handle, status = await _lookup(request, task_id)
    if status != WorkflowExecutionStatus.RUNNING:
        raise HTTPException(409, "任务已结束")
    state = await handle.query(VideoTaskWorkflow.progress)
    if not state["waiting"] or state["retry_round"] != retry_round:
        raise HTTPException(409, "没有可恢复的任务，请刷新进度")
    await handle.signal(VideoTaskWorkflow.retry, retry_round)
    return {"status": "retry_requested"}


@video_route.get("/tasks/{task_id}/result")
async def download(request: Request, task_id: TaskId):
    _, status = await _lookup(request, task_id)
    if status != WorkflowExecutionStatus.COMPLETED:
        raise HTTPException(409, "任务尚未成功完成")
    # 文件名固定，不能直接使用调用方或工作流返回的任意本地路径。
    root = Path("doufu_agent").resolve()
    path = root / task_id / "result.mp4"
    if path.resolve() != path or not path.is_file():
        raise HTTPException(404, "当前节点没有成片文件")
    return FileResponse(path, media_type="video/mp4", filename=f"{task_id}.mp4")
