"""
환경변수 로딩 및 검증.

단일 진실의 원천:
- ./.env.example
- ./docs/AI_SERVER_STRUCTURE.md
- Song-4-U/backend → docs/ENVIRONMENT.md

원칙:
- 모듈 import 시점에 1회만 검증 (fail fast)
- 다른 모듈은 `get_settings()` 만 사용 (os.environ 직접 참조 금지)
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_ENV: Literal["development", "test", "production"] = "development"
    PORT: int = 8000
    LOG_LEVEL: Literal["debug", "info", "warning", "error", "critical"] = "info"

    CORS_ALLOWED_ORIGINS: str = "http://localhost:8080"

    API_KEY: str | None = None

    AWS_REGION: str = "ap-northeast-2"
    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: str | None = None
    S3_BUCKET: str = Field(min_length=1)

    MODEL_PATH: str = Field(min_length=1)
    MODEL_DEVICE: Literal["auto", "cpu", "cuda", "mps"] = "auto"
    EMBEDDING_DIM: int = 512
    NUM_CLASSES: int = 3

    AUDIO_SAMPLE_RATE: int = 22050
    AUDIO_N_FFT: int = 1024
    AUDIO_HOP_LENGTH: int = 256
    AUDIO_N_MELS: int = 128
    AUDIO_MAX_DURATION_SEC: float = 5.0

    HTTP_DOWNLOAD_TIMEOUT_SEC: int = 20
    HTTP_DOWNLOAD_MAX_BYTES: int = 50 * 1024 * 1024

    @field_validator("EMBEDDING_DIM", "NUM_CLASSES", "AUDIO_SAMPLE_RATE",
                     "AUDIO_N_FFT", "AUDIO_HOP_LENGTH", "AUDIO_N_MELS")
    @classmethod
    def _positive_int(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("must be positive")
        return v

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
