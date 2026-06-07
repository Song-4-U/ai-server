"""
임베딩/분류 유스케이스.

흐름 (Song-4-U/backend → docs/PIPELINE.md 의 4단계):
  EmbedRequest -> audio bytes -> spectrogram tensor -> model -> embedding[512]

CPU bound forward 는 `asyncio.to_thread` 로 offload 하여 이벤트 루프를 막지 않는다.
"""

from __future__ import annotations

import asyncio

import torch
import torch.nn.functional as F

from app.config import Settings, get_settings
from app.core.errors import InferenceError, ModelNotReadyError
from app.ml.loader import ModelBundle
from app.ml.preprocessing import audio_bytes_to_tensor
from app.schemas.api import (
    ClassificationItem,
    ClassifyResponse,
    EmbedRequest,
    EmbedResponse,
)
from app.services.audio_source import fetch_audio_bytes


def _require_bundle(bundle: ModelBundle | None) -> ModelBundle:
    if bundle is None:
        raise ModelNotReadyError("model bundle not initialized")
    return bundle


def _to_input_tensor(audio_bytes: bytes, settings: Settings, device: torch.device) -> torch.Tensor:
    tensor = audio_bytes_to_tensor(audio_bytes, settings)
    return tensor.to(device, non_blocking=True)


async def compute_embedding(
    req: EmbedRequest,
    bundle: ModelBundle | None,
    settings: Settings | None = None,
) -> EmbedResponse:
    settings = settings or get_settings()
    b = _require_bundle(bundle)

    audio = await fetch_audio_bytes(req, settings)

    def _run() -> list[float]:
        x = _to_input_tensor(audio, settings, b.device)
        with torch.inference_mode():
            features = b.model.embed(x)
        vec = features.squeeze(0).detach().cpu().tolist()
        if len(vec) != b.embedding_dim:
            raise InferenceError(
                f"embedding dim mismatch: got {len(vec)}, expected {b.embedding_dim}"
            )
        return vec

    embedding = await asyncio.to_thread(_run)
    return EmbedResponse(embedding=embedding)


async def compute_classification(
    req: EmbedRequest,
    bundle: ModelBundle | None,
    settings: Settings | None = None,
) -> ClassifyResponse:
    settings = settings or get_settings()
    b = _require_bundle(bundle)

    audio = await fetch_audio_bytes(req, settings)

    def _run() -> tuple[str, list[ClassificationItem]]:
        x = _to_input_tensor(audio, settings, b.device)
        with torch.inference_mode():
            logits = b.model(x)
            probs = F.softmax(logits, dim=-1).squeeze(0).detach().cpu().tolist()
        items = [
            ClassificationItem(label=label, score=float(score))
            for label, score in zip(b.class_labels, probs, strict=True)
        ]
        top = max(items, key=lambda it: it.score)
        return top.label, items

    predicted_label, scores = await asyncio.to_thread(_run)
    return ClassifyResponse(predicted_label=predicted_label, scores=scores)
