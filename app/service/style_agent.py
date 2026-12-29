from pathlib import Path
from typing import BinaryIO

import httpx

from app.api.schema.style_template import ReferenceImage, StyleResult
from app.service.cloud_snapshot import MediaKit, https_url
from app.service.style_model import AgentError, Ark


def analyze_gallery(source: str | BinaryIO, prompt: str, filename: str = "video.mp4") -> tuple[StyleResult, dict[str, bytes]]:
    """把原片和用户要求交给方舟，再向火山媒体服务取得模型选中的主要原片画面。"""
    prompt = prompt.strip()
    if not 1 <= len(prompt) <= 4000:
        raise AgentError("请提供 1～4000 字的提取要求。")
    if isinstance(source, str):
        https_url(source)
    else:
        size = source.seek(0, 2)
        source.seek(0)
        if not size:
            raise AgentError("上传的视频是空文件。")
        if size > 512 * 1024 * 1024:
            raise AgentError("上传的视频超过 512 MiB。", 413)
    try:
        with httpx.Client(timeout=httpx.Timeout(180, connect=10)) as client:
            ark, media = Ark(client), MediaKit(client)
            with ark.video(source, Path(filename).name or "video.mp4") as file_id:
                analysis = ark.analyze(file_id, prompt)
            moments = analysis.reference_moments
            images = media.snapshots(source, [round(m.source_time_seconds, 3) for m in moments])
            reviewed = ark.review(analysis, images, prompt)
            files = {}
            gallery = []
            for frame in reviewed.references:
                index = frame.frame_number - 1
                image = images[index]
                suffix = ".jpg" if image.startswith(b"\xff\xd8\xff") else ".png"
                ref_id = f"ref-{frame.frame_number:02d}"
                filename = ("reference" if not gallery else ref_id) + suffix
                files[filename] = image
                gallery.append(ReferenceImage(id=ref_id, image=filename, label=frame.label,
                                              category=frame.category, description=frame.description,
                                              reason=frame.reason,
                                              source_time_seconds=round(moments[index].source_time_seconds, 3)))
            result = StyleResult(source_summary=analysis.source_summary, visual_evidence=analysis.visual_evidence,
                                 style_template=reviewed.style_template, reference_image=gallery[0], reference_images=gallery)
            return result, files
    except httpx.TimeoutException:
        raise AgentError("火山服务请求超时。", 504) from None
    except httpx.HTTPError:
        raise AgentError("无法连接火山服务。", 502) from None


def analyze_video(source: str | BinaryIO, prompt: str, filename: str = "video.mp4") -> tuple[StyleResult, bytes]:
    """供旧版调用方使用，仅取回图库的封面文件。"""
    result, files = analyze_gallery(source, prompt, filename)
    return result, files[result.reference_image.image]
