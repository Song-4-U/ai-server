"""
inference-api 의 요청/응답 스키마.

단일 진실의 원천:
- Song-4-U/backend → docs/API_CONTRACTS.md - inference-api

작성 규칙:
- 외부로 노출되는 필드는 snake_case (core-api / frontend 와 일치)
- 검증은 pydantic 으로 일관, route 함수에서 추가 변환 금지
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class EmbedByS3Key(BaseModel):
    bucket: str = Field(min_length=1)
    key: str = Field(min_length=1)


class EmbedByPresignedUrl(BaseModel):
    presigned_get_url: str = Field(min_length=1)


class EmbedRequest(BaseModel):
    """
    `bucket + key` 또는 `presigned_get_url` 중 하나를 전달.

    동시에 둘 다 오거나 둘 다 없으면 400.
    """

    bucket: str | None = None
    key: str | None = None
    presigned_get_url: str | None = None

    @model_validator(mode="after")
    def _exclusive(self) -> "EmbedRequest":
        has_kv = self.bucket is not None and self.key is not None
        has_url = self.presigned_get_url is not None
        if has_kv == has_url:
            raise ValueError(
                "exactly one of (bucket, key) or presigned_get_url must be provided"
            )
        return self


class EmbedResponse(BaseModel):
    """API_CONTRACTS.md 의 inference-api `/embed` 응답."""

    embedding: list[float]


class ClassificationItem(BaseModel):
    label: str
    score: float


class ClassifyResponse(BaseModel):
    """
    선택 엔드포인트 (`/classify`).

    학습된 체크포인트가 분류기 head 를 포함하고 있어 함께 노출.
    `predicted_label` 은 score 가 가장 높은 클래스.
    """

    predicted_label: str
    scores: list[ClassificationItem]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    model_loaded: bool
    device: str
