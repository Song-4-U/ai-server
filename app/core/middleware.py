"""
공용 미들웨어.

- RequestContextMiddleware: x-request-id 를 항상 read/echo + 로그 context 에 bind
- ApiKeyAuthMiddleware: settings.API_KEY 가 설정된 경우 x-api-key 검증
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings
from app.core.logger import bind_request_context, clear_request_context

REQUEST_ID_HEADER = "x-request-id"
API_KEY_HEADER = "x-api-key"

# 인증을 강제하지 않는 경로 (health check 등)
_PUBLIC_PATHS = {"/health", "/ready", "/", "/docs", "/openapi.json", "/redoc"}


def _new_request_id() -> str:
    return f"req_{uuid.uuid4().hex[:16]}"


class RequestContextMiddleware(BaseHTTPMiddleware):
    """요청별로 request_id 를 채워 응답 헤더에 echo 하고 로그에 묶는다."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER)
        request_id = incoming if incoming else _new_request_id()
        request.state.request_id = request_id

        bind_request_context(request_id=request_id, path=request.url.path, method=request.method)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            request.app.state.logger.info(
                "request_completed",
                elapsed_ms=elapsed_ms,
            )
            clear_request_context()

        response.headers[REQUEST_ID_HEADER] = request_id
        return response


class ApiKeyAuthMiddleware(BaseHTTPMiddleware):
    """settings.API_KEY 가 설정된 경우에만 x-api-key 헤더 일치 검증."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        settings = get_settings()
        expected = settings.API_KEY

        if not expected or request.url.path in _PUBLIC_PATHS:
            return await call_next(request)

        provided = request.headers.get(API_KEY_HEADER)
        if not provided or provided != expected:
            request_id = getattr(request.state, "request_id", None)
            body: dict[str, object] = {
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "invalid or missing x-api-key",
                }
            }
            if request_id:
                body["error"]["request_id"] = request_id  # type: ignore[index]
            return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content=body)

        return await call_next(request)
