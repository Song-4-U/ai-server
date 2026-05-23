"""
POST /classify

체크포인트가 분류기 head 를 포함하고 있어 보조 엔드포인트로 노출.
core-api 에서는 사용하지 않으며, 내부 디버깅/검증용.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.api import ClassifyResponse, EmbedRequest
from app.services.inference import compute_classification

router = APIRouter(tags=["classify"])


@router.post("/classify", response_model=ClassifyResponse)
async def classify(req: EmbedRequest, request: Request) -> ClassifyResponse:
    bundle = getattr(request.app.state, "model_bundle", None)
    return await compute_classification(req, bundle)
