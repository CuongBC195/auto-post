import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger
from asgi_correlation_id import correlation_id


SERVICE_NAME = os.getenv("SERVICE_NAME", "dangbaitudong-api")
LOG_LEVEL = os.getenv("APP_LOG_LEVEL", "INFO")
LOG_FILE = os.getenv("APP_LOG_FILE", "logs/app.log")

_configured = False


def _configure_logger() -> None:
    global _configured
    if _configured:
        return

    logger.remove()

    log_path = Path(LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Ghi log dạng 1 dòng JSON / 1 record, thời gian & level nhúng trong JSON
    logger.add(
        log_path,
        level=LOG_LEVEL,
        format="{message}",
        backtrace=False,
        diagnose=False,
    )

    _configured = True


def get_trace_id() -> Optional[str]:
    """Lấy trace id hiện tại từ asgi-correlation-id (nếu có)."""
    try:
        return correlation_id.get()  # type: ignore[no-any-return]
    except LookupError:
        return None


def generate_error_ref_id() -> str:
    """Sinh mã lỗi ngắn, dễ copy (dùng để tra cứu log)."""
    return uuid.uuid4().hex[:8].upper()


def log_error(payload: Dict[str, Any]) -> None:
    """Ghi một bản ghi log lỗi dạng JSON với đầy đủ context.

    payload: dict chứa các field nghiệp vụ, error, request...; hàm sẽ tự bổ sung
    @timestamp, log.level, service.name, trace.id nếu chưa có.
    """
    _configure_logger()

    if "@timestamp" not in payload:
        payload["@timestamp"] = datetime.now(timezone.utc).isoformat()

    if "log.level" not in payload:
        payload["log.level"] = "ERROR"

    payload.setdefault("service.name", SERVICE_NAME)

    trace_id = get_trace_id()
    if trace_id and "trace.id" not in payload:
        payload["trace.id"] = trace_id

    logger.error(json.dumps(payload, ensure_ascii=False))
