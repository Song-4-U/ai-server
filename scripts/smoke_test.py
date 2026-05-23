"""
로컬 inference-api 에 대해 /health, /ready, /embed 를 한 번씩 호출한다.

사용법:
  py scripts/smoke_test.py --audio path/to/sample.wav
  py scripts/smoke_test.py --bucket my-bucket --key uploads/2026/01/01/x.wav

env:
  AI_SERVER_URL (기본 http://localhost:8000)
  AI_SERVER_API_KEY (선택, x-api-key 헤더)
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import httpx


def _client(base_url: str, api_key: str | None) -> httpx.Client:
    headers = {"x-request-id": "req_smoke_test"}
    if api_key:
        headers["x-api-key"] = api_key
    return httpx.Client(base_url=base_url, headers=headers, timeout=30.0)


def _check(name: str, resp: httpx.Response) -> None:
    print(f"[{name}] HTTP {resp.status_code}")
    try:
        print(resp.json())
    except ValueError:
        print(resp.text)
    print()
    if resp.status_code >= 400:
        sys.exit(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", help="로컬 오디오 파일 경로 (multipart 직접 업로드는 X, 임의 presigned URL 시뮬레이션)")
    ap.add_argument("--bucket", help="S3 bucket name")
    ap.add_argument("--key", help="S3 object key")
    ap.add_argument("--presigned", help="presigned GET URL")
    args = ap.parse_args()

    base_url = os.environ.get("AI_SERVER_URL", "http://localhost:8000")
    api_key = os.environ.get("AI_SERVER_API_KEY")

    with _client(base_url, api_key) as client:
        _check("GET /health", client.get("/health"))
        _check("GET /ready", client.get("/ready"))

        if args.presigned:
            payload = {"presigned_get_url": args.presigned}
        elif args.bucket and args.key:
            payload = {"bucket": args.bucket, "key": args.key}
        elif args.audio:
            audio_path = Path(args.audio).resolve()
            payload = {"presigned_get_url": audio_path.as_uri()}
            print(f"[note] file:// URI 는 inference-api 가 차단하므로,")
            print(f"       presigned URL 또는 (bucket,key) 로 호출하세요. ({audio_path})\n")
        else:
            print("--bucket/--key 또는 --presigned 를 지정해야 /embed 를 호출합니다.")
            return

        _check("POST /embed", client.post("/embed", json=payload))
        _check("POST /classify", client.post("/classify", json=payload))


if __name__ == "__main__":
    main()
