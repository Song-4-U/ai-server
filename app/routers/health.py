"""
Health check.

- GET /health  : liveness (의존성 검사 X)
- GET /ready   : readiness (모델 로드 여부 포함)
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.ml.loader import ModelBundle
from app.schemas.api import HealthResponse, ReadyResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadyResponse)
async def ready(request: Request, response: Response) -> ReadyResponse:
    bundle: ModelBundle | None = getattr(request.app.state, "model_bundle", None)
    model_loaded = bundle is not None
    device = str(bundle.device) if bundle else "unknown"
    if not model_loaded:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(status="not_ready", model_loaded=False, device=device)
    return ReadyResponse(status="ready", model_loaded=True, device=device)
