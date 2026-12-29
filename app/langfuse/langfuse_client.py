from threading import Lock

from langfuse import Langfuse

from app.common.config import settings

_client: Langfuse | None = None
_client_lock = Lock()
_client_closed = False


def get_langfuse_client() -> Langfuse:
    """首次调用时创建客户端，后续调用复用当前进程的客户端。"""
    global _client

    with _client_lock:
        if _client_closed:
            raise RuntimeError("Langfuse 客户端已关闭")

        if _client is None:
            public_key = settings.langfuse_public_key.strip()
            secret_key = settings.langfuse_secret_key.strip()
            if not public_key or not secret_key:
                raise ValueError("请配置 LANGFUSE_PUBLIC_KEY 和 LANGFUSE_SECRET_KEY")

            _client = Langfuse(
                public_key=public_key,
                secret_key=secret_key,
                base_url=settings.langfuse_base_url.strip() or None,
            )

        return _client


def shutdown_langfuse_client() -> None:
    """在进程停止处理请求后，提交待发送记录并关闭 SDK 客户端。"""
    global _client, _client_closed

    with _client_lock:
        if _client is None:
            return

        _client_closed = True
        try:
            _client.shutdown()
        finally:
            _client = None
