import re
from typing import Any

from app.langfuse.langfuse_client import get_langfuse_client
from app.log.get_logger import get_logger

logger = get_logger(__name__)

def send_langfuse_trace(
    *,
    trace_id: str,
    name: str,
    input: Any = None,
    output: Any = None,
    metadata: dict[str, Any] | None = None,
) -> None:

    try:
        """在指定 Trace 下记录一条事件，由 SDK 在后台发送。"""
        if re.fullmatch(r"[0-9a-f]{32}", trace_id) is None or trace_id == "0" * 32:
            raise ValueError("trace_id 必须是 32 位小写十六进制字符且不能全为 0")

        if not name.strip():
            raise ValueError("name 不能为空")

        get_langfuse_client().create_event(
            trace_context={"trace_id": trace_id},
            name=name,
            input=input,
            output=output,
            metadata=metadata,
        )
    except Exception as exc:
        logger.warning("Langfuse 记录失败，Trace ID %s， 错误消息：{},错误节点：{}", trace_id, exc, name)

