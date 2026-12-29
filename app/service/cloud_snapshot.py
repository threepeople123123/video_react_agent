import os
import time
from math import isfinite
from typing import BinaryIO
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from app.service.style_model import AgentError, identifier, payload, required, settings

MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_GALLERY_BYTES = 32 * 1024 * 1024


def https_url(value: str) -> str:
    try:
        url = urlsplit(value)
        if url.scheme == "https" and url.hostname and not url.username and not url.password:
            return value
    except (ValueError, TypeError):
        pass
    raise AgentError("请使用有效的 HTTPS 视频或媒体地址。")


class MediaKit:
    def __init__(self, client: httpx.Client):
        config = settings("mediakit.yml", "mediakit", "DOUFU_MEDIAKIT_CONFIG")
        self.base = str(config.get("endpoint") or "https://mediakit.cn-beijing.volces.com").rstrip("/")
        key = required(os.getenv("DOUFU_MEDIAKIT_API_KEY") or config.get("api-key"), "火山 MediaKit API Key")
        self.headers = {"Authorization": f"Bearer {key}"}
        self.client = client

    def api(self, path: str, field: str, body: dict | None = None) -> dict:
        address = self.base + "/api/v1/" + path
        response = (self.client.get(address, headers=self.headers) if body is None else
                    self.client.post(address, headers=self.headers, json=body))
        data = payload(response, "火山媒体服务")
        for obj in (data, data.get("data"), data.get("result")):
            if isinstance(obj, dict) and field in obj:
                return obj
        raise AgentError("火山媒体服务返回的数据不完整。", 502)

    def upload(self, stream: BinaryIO) -> str:
        ticket = self.api("tools-sync/request-media-upload-url", "upload_url", {})
        address = https_url(ticket["upload_url"])
        file_id = ticket.get("file_id")
        host = urlsplit(address).hostname
        if (not file_id or ticket.get("method", "PUT").upper() != "PUT" or
                not host.endswith((".volcvod.com", ".volces.com", ".bytecdn.cn", ".volccdn.com"))):
            raise AgentError("火山返回的上传凭证无效。", 502)
        size = stream.seek(0, 2)
        stream.seek(0)
        headers = {k: v for k, v in (ticket.get("upload_headers") or {}).items()
                   if k.lower() not in {"host", "authorization", "content-length", "transfer-encoding"}}
        headers["Content-Length"] = str(size)
        chunks = iter(lambda: stream.read(1024 * 1024), b"")
        if not self.client.put(address, headers=headers, content=chunks).is_success:
            raise AgentError("向火山传输原始视频失败。", 502)
        return "mediakit://" + file_id.removeprefix("mediakit://")

    def snapshot(self, source: str | BinaryIO, seconds: float) -> bytes:
        return self.snapshots(source, [seconds])[0]

    def snapshots(self, source: str | BinaryIO, seconds: list[float]) -> list[bytes]:
        """按指定时间批量请求原片图，用同一次云端任务和同一份素材。"""
        if not 1 <= len(seconds) <= 1000 or not all(isfinite(s) and s >= 0 for s in seconds):
            raise AgentError("参考图时间点无效。")
        times = [round(s, 3) for s in seconds]
        if len(set(times)) != len(times):
            raise AgentError("参考图时间点重复。")
        ordered = sorted(times)
        video_url = source if isinstance(source, str) else self.upload(source)
        task = self.api("tools/extract-frames", "task_id", {
            "video_url": video_url, "snapshot_type": "SpecifiedTime",
            "specified_time": ordered, "client_token": uuid4().hex,
        })
        task_id = identifier(task["task_id"])
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            state = self.api("tasks/" + task_id, "status")
            status = str(state["status"]).lower()
            if status in {"completed", "succeeded", "success", "done"}:
                return self.download_gallery(state.get("result"), ordered, times)
            if status in {"failed", "cancelled", "canceled", "expired", "error"}:
                raise AgentError(f"火山未能取得所选原片画面（任务 {task_id}）。", 502)
            time.sleep(3)
        raise AgentError(f"等待云端参考图超时（任务 {task_id}）。", 504)

    def download_gallery(self, result: dict, ordered: list[float], times: list[float]) -> list[bytes]:
        rows = result.get("snapshots") if isinstance(result, dict) else None
        if (not isinstance(rows, list) or len(rows) != len(ordered) or
                result.get("snapshot_count", len(rows)) != len(ordered)):
            raise AgentError("火山返回的参考图数量和请求时间点不一致。", 502)
        urls = [row.get("image_url") for row in rows if isinstance(row, dict)]
        if (len(urls) != len(ordered) or not all(isinstance(url, str) for url in urls)
                or len(set(urls)) != len(ordered)):
            raise AgentError("火山返回了重复或无效的参考图地址。", 502)
        # MediaKit 返回图列表，未提供逐图时间字段。提交升序时间，完整取回后再恢复调用方顺序。
        frames = {}
        remaining = MAX_GALLERY_BYTES
        for second, url in zip(ordered, urls, strict=True):
            image = self.download_image(https_url(url), min(MAX_IMAGE_BYTES, remaining))
            frames[second] = image
            remaining -= len(image)
        return [frames[second] for second in times]

    def download_image(self, address: str, byte_limit: int = MAX_IMAGE_BYTES) -> bytes:
        # 签名地址已经包含下载凭证，不携带后端的密钥。
        with self.client.stream("GET", address) as response:
            if not response.is_success:
                raise AgentError("火山参考图下载失败。", 502)
            image = bytearray()
            for chunk in response.iter_bytes(64 * 1024):
                image.extend(chunk)
                if len(image) > byte_limit:
                    raise AgentError("火山返回的参考图超出图片或图集大小限制。", 502)
        if not image.startswith(b"\xff\xd8\xff") and not image.startswith(b"\x89PNG\r\n\x1a\n"):
            raise AgentError("火山返回的文件并非 JPEG 或 PNG 参考图。", 502)
        return bytes(image)
