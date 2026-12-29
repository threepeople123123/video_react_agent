from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException

from app.service.style_application import AppliedTemplate, ApplyRequest, apply_template
from app.service.style_model import AgentError

route = APIRouter(prefix="/chat", tags=["视频风格模板"])
slots = BoundedSemaphore(2)


@route.post("/apply", response_model=AppliedTemplate, summary="根据当次创作要求选择风格和参考图")
def apply(request: ApplyRequest) -> AppliedTemplate:
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "当前风格适配任务已满，请稍后重试。")
    try:
        return apply_template(request)
    except AgentError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    finally:
        slots.release()
