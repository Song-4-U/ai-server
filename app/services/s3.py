"""
S3 GetObject 서비스.

- 단일 boto3 client 를 lazy-init 후 재사용
- 객체 크기는 settings.HTTP_DOWNLOAD_MAX_BYTES 로 상한 적용
"""

from __future__ import annotations

from functools import lru_cache

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings, get_settings
from app.core.errors import AudioDownloadError


@lru_cache(maxsize=1)
def _client():  # noqa: ANN202 (boto3 client 타입은 동적)
    settings = get_settings()
    kwargs: dict[str, object] = {
        "region_name": settings.AWS_REGION,
        "config": BotoConfig(
            connect_timeout=5,
            read_timeout=settings.HTTP_DOWNLOAD_TIMEOUT_SEC,
            retries={"max_attempts": 2, "mode": "standard"},
        ),
    }
    if settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
        kwargs["aws_access_key_id"] = settings.AWS_ACCESS_KEY_ID
        kwargs["aws_secret_access_key"] = settings.AWS_SECRET_ACCESS_KEY
    return boto3.client("s3", **kwargs)


def fetch_object_bytes(bucket: str, key: str, settings: Settings | None = None) -> bytes:
    settings = settings or get_settings()
    try:
        obj = _client().get_object(Bucket=bucket, Key=key)
    except (BotoCoreError, ClientError) as exc:
        raise AudioDownloadError(f"S3 GetObject failed: {exc}") from exc

    size = obj.get("ContentLength")
    if isinstance(size, int) and size > settings.HTTP_DOWNLOAD_MAX_BYTES:
        raise AudioDownloadError(
            f"audio too large: {size} bytes > limit {settings.HTTP_DOWNLOAD_MAX_BYTES}"
        )

    body = obj["Body"].read(settings.HTTP_DOWNLOAD_MAX_BYTES + 1)
    if len(body) > settings.HTTP_DOWNLOAD_MAX_BYTES:
        raise AudioDownloadError("audio body exceeded max bytes during read")
    return body
