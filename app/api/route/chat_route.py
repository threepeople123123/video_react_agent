from base64 import b64encode
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api.schema.style_template import StyleResult
from app.service.style_agent import analyze_gallery
from app.service.style_model import AgentError

route = APIRouter(prefix="/chat", tags=["视频风格模板"])
slots = BoundedSemaphore(2)


@route.post("/", response_model=StyleResult, summary="从视频中提取风格模板与主要画面图库")
def extract_style(prompt: Annotated[str, Form(min_length=1, max_length=4000)],
                  video: Annotated[UploadFile | None, File()] = None,
                  video_url: Annotated[str | None, Form()] = None) -> StyleResult:
    if bool(video) == bool(video_url):
        raise HTTPException(422, "请选择上传视频或填写一个素材地址。")
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "当前分析任务已满，请稍后重试。")
    try:
        if video is None:
            result, images = analyze_gallery(video_url, prompt)
        else:
            result, images = analyze_gallery(video.file, prompt, video.filename or "video.mp4")
        for reference in result.reference_images:
            name = reference.image
            mime = "image/png" if name.endswith(".png") else "image/jpeg"
            reference.image = f"data:{mime};base64," + b64encode(images[name]).decode("ascii")
        result.reference_image = result.reference_images[0]
        return result
    except AgentError as exc:
        raise HTTPException(exc.status, str(exc)) from None
    finally:
        slots.release()
