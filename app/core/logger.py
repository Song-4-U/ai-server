"""
공용 구조화 로거 (structlog).

- request_id, service, env 등 공통 context 를 JSON 으로 직렬화
- Uvicorn / FastAPI 로깅과 별개로 직접 사용할 때만 import
"""

from __future__ import annotations

import logging
import sys
from typing import Any

import structlog

from app.config import get_settings


def configure_logging() -> structlog.stdlib.BoundLogger:
    settings = get_settings()
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
        force=True,
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logger = structlog.get_logger("inference-api").bind(
        service="inference-api",
        env=settings.APP_ENV,
    )
    return logger


def bind_request_context(**kwargs: Any) -> None:
    """현재 request 처리 컨텍스트에 key-value 를 묶는다."""
    structlog.contextvars.bind_contextvars(**kwargs)


def clear_request_context() -> None:
    structlog.contextvars.clear_contextvars()
