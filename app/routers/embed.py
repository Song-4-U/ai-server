"""
POST /embed

Song-4-U/backend → docs/API_CONTRACTS.md - inference-api 의 단일 엔드포인트.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.api import EmbedRequest, EmbedResponse
from app.services.inference import compute_embedding

router = APIRouter(tags=["embed"])


@router.post("/embed", response_model=EmbedResponse)
async def embed(req: EmbedRequest, request: Request) -> EmbedResponse:
    bundle = getattr(request.app.state, "model_bundle", None)
    return await compute_embedding(req, bundle)
