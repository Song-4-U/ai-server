"""
오디오 입력 소스 어댑터.

EmbedRequest 형태 (bucket+key 또는 presigned_get_url) 를 받아
실제 raw bytes 로 변환한다.
"""

from __future__ import annotations

import httpx

from app.config import Settings, get_settings
from app.core.errors import AudioDownloadError
from app.schemas.api import EmbedRequest
from app.services.s3 import fetch_object_bytes


async def _fetch_via_presigned_url(url: str, settings: Settings) -> bytes:
    timeout = httpx.Timeout(settings.HTTP_DOWNLOAD_TIMEOUT_SEC)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            async with client.stream("GET", url) as resp:
                resp.raise_for_status()
                buf = bytearray()
                async for chunk in resp.aiter_bytes():
                    buf.extend(chunk)
                    if len(buf) > settings.HTTP_DOWNLOAD_MAX_BYTES:
                        raise AudioDownloadError(
                            "audio exceeds HTTP_DOWNLOAD_MAX_BYTES while downloading"
                        )
                return bytes(buf)
    except httpx.HTTPError as exc:
        raise AudioDownloadError(f"presigned GET failed: {exc}") from exc


async def fetch_audio_bytes(req: EmbedRequest, settings: Settings | None = None) -> bytes:
    settings = settings or get_settings()
    if req.presigned_get_url:
        return await _fetch_via_presigned_url(req.presigned_get_url, settings)

    assert req.bucket and req.key
    return fetch_object_bytes(req.bucket, req.key, settings)
