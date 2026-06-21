"""
도메인 에러 클래스 및 표준 에러 응답 shape.

응답 shape (Song-4-U/backend → docs/API_CONTRACTS.md 참고):
{
  "error": {
    "code": "EMBEDDING_TIMEOUT",
    "message": "...",
    "request_id": "req_..."
  }
}
"""

from __future__ import annotations

from typing import Any

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """모든 도메인 에러의 베이스. status_code + code + message 를 가진다."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, *, status_code: int | None = None, code: str | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code


class ValidationError(ApiError):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "VALIDATION_ERROR"


class UnauthorizedError(ApiError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "UNAUTHORIZED"


class NotFoundError(ApiError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "NOT_FOUND"


class AudioDownloadError(ApiError):
    """S3/presigned URL 에서 오디오를 받지 못한 경우."""

    status_code = status.HTTP_502_BAD_GATEWAY
    code = "AUDIO_DOWNLOAD_FAILED"


class AudioDecodeError(ApiError):
    """오디오 디코딩/포맷 변환 실패."""

    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "AUDIO_DECODE_FAILED"


class ModelNotReadyError(ApiError):
    """모델이 로드되지 않았거나 워밍업 전인 경우."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "MODEL_NOT_READY"


class InferenceError(ApiError):
    """추론 실행 중 발생한 일반 에러."""

    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    code = "INFERENCE_ERROR"


def _error_body(code: str, message: str, request_id: str | None) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code, "message": message}
    if request_id:
        body["request_id"] = request_id
    return {"error": body}


def register_exception_handlers(app) -> None:  # noqa: ANN001 (FastAPI import 순환 방지)
    """FastAPI 앱에 표준 에러 응답 핸들러를 등록한다."""

    @app.exception_handler(ApiError)
    async def _handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message, request_id),
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        first = exc.errors()[0] if exc.errors() else {"msg": "validation error"}
        loc = ".".join(str(p) for p in first.get("loc", []) if p not in ("body",))
        message = f"{loc}: {first.get('msg')}" if loc else str(first.get("msg"))
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content=_error_body("VALIDATION_ERROR", message, request_id),
        )

    @app.exception_handler(Exception)
    async def _handle_unhandled(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        request.app.state.logger.exception("unhandled_error", error=str(exc))
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body("INTERNAL_ERROR", "Internal server error", request_id),
        )
