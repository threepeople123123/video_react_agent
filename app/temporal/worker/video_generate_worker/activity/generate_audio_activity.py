import random
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import httpx
from temporalio import activity
from temporalio.exceptions import ApplicationError

from app.common.config import settings
from app.http_client.http_client import AsyncHttpClient
from app.langfuse.langfuse_tool import send_langfuse_trace
from app.log.get_logger import get_logger
from app.volcengine.volcengine_build_message import build_seedance_audio_message
from app.volcengine.volcengine_result_execute import parse_audio_result
from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import AudioTypeEnum
from app.temporal.worker.video_generate_worker.schema.generate_audio_schema import GenerateAudioParam
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerResult

logger = get_logger(__name__)


def _retry_delay(response: httpx.Response, attempt: int) -> timedelta:
    """优先遵守服务端等待时间，否则指数退避并错开并发重试。"""
    value = response.headers.get("Retry-After")
    if value:
        try:
            if value.isdigit():
                return timedelta(seconds=int(value))
            return max(timedelta(), parsedate_to_datetime(value) - datetime.now(timezone.utc))
        except (ValueError, TypeError, OverflowError):
            pass
    config = settings.media
    delay = config.retry_delay * 2 ** (attempt - 1) + random.random()
    return timedelta(seconds=min(config.retry_max_delay, delay))


@activity.defn
async def generate_audio_activity(param: GenerateAudioParam) -> GenerateVideoWorkerResult:
    audio = param.storyboard_audio
    name = f"generate_audio_activity_{audio.audio_type.value}"
    context = f"trace={param.trace_id} audio={audio.index} shot={audio.video_index} type={audio.audio_type.value}"
    # 默认使用文本。只有明确选定的声线或场景参考才进入音频请求，避免全片共用第一张人物图。
    dialogue = audio.audio_type == AudioTypeEnum.DIALOGUE
    include = ["subtitles.srt", "subtitles.jsonl"] if dialogue and param.enable_subtitles else []
    message = build_seedance_audio_message(
        human=audio.text, model=settings.volcengine_audio_model
        ,include=include
        ,audio=param.voice_urls if dialogue else None
        ,video=param.video_url_list[:1] if audio.audio_type == AudioTypeEnum.AMBIENT_SOUND else None,
    )
    client = AsyncHttpClient()
    try:
        response = await client.post(
            url=settings.volcengine_audio_generate_url
            ,data=message.model_dump(mode="json", exclude_none=True)
            ,headers={"Authorization": f"Bearer {settings.volcengine_api_key}"},
        )
        if response.is_error:
            try:
                detail = response.json().get("error") or {}
                message_text = f"{detail.get('code')} {detail.get('param')} {detail.get('message')}"
            except (ValueError, AttributeError):
                message_text = response.reason_phrase
            request_id = response.headers.get("x-request-id", "")
            error = f"{context} HTTP {response.status_code} request_id={request_id} {message_text[:600]}"
            logger.warning("%s", error)
            # 交给 Temporal 重新排队，退避期间释放 Worker 槽位，重试同样受队列限速。
            if response.status_code == 429:
                delay = _retry_delay(response, param.attempt).total_seconds()
                raise ApplicationError(error, delay, type="AudioRateLimit")
            raise ValueError(error)
        parsed = parse_audio_result(response)
        urls = [item.url for item in parsed.content.audios if item.url] if parsed.content else []
        if not urls:
            raise ValueError("音频响应缺少可下载地址")
        send_langfuse_trace(trace_id=param.trace_id, name=name, input=audio, output=parsed)
        return GenerateVideoWorkerResult(
            audio_urls=urls
            ,video_index=audio.video_index
            ,audio_index=audio.index
            ,audio_format=parsed.output_format or "wav"
            ,audio_type=audio.audio_type
            ,subtitles=parsed.content.subtitles if include else None,
        )
    except ApplicationError:
        raise
    except Exception as exc:
        # 超时可能已经生成成功，避免自动重发付费请求。
        raise ApplicationError(f"音频生成失败 {context}: {exc}", non_retryable=True) from exc
    finally:
        await client.close()
