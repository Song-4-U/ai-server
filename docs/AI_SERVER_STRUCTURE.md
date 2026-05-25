# AI Server Folder Structure Guide

`ai-server/` (inference-api) 의 폴더 구조와 역할 가이드입니다.
백엔드(`backend/`) 의 `BACKEND_STRUCTURE.md` 와 동일한 레이어 분리 원칙을 따릅니다.

## 디렉토리 트리

```
ai-server/
├── app/
│   ├── main.py              FastAPI 빌더 + lifespan (모델 로드) + 엔트리포인트
│   ├── config.py            pydantic-settings 환경변수 검증 (단일 진실)
│   ├── core/
│   │   ├── errors.py        ApiError 계열 + 표준 에러 응답 핸들러
│   │   ├── logger.py        structlog 기반 JSON 로깅
│   │   └── middleware.py    request_id 전파 + x-api-key 검증
│   ├── schemas/
│   │   └── api.py           요청/응답 pydantic 모델 (snake_case)
│   ├── routers/             HTTP 라우트 (zod 대신 pydantic 검증)
│   │   ├── health.py
│   │   ├── embed.py
│   │   └── classify.py      (옵션) 분류기 head 노출용
│   ├── services/            도메인 유스케이스 (audio 다운로드 → inference)
│   │   ├── s3.py            boto3 GetObject
│   │   ├── audio_source.py  EmbedRequest → bytes 어댑터
│   │   └── inference.py     /embed, /classify 흐름 조립
│   └── ml/                  모델 코드
│       ├── timbre_encoder.py  ResNet18 (1-channel) + embed() 헬퍼
│       ├── preprocessing.py   bytes → log-mel spectrogram tensor
│       └── loader.py          체크포인트 로드 + 디바이스 + warm-up
├── scripts/
│   ├── smoke_test.py        /health, /ready, /embed, /classify 단발 호출
│   └── ingest_songs.py      (작성 예정) Spotify API 후보 곡 수집, 보컬 분리, 임베딩 추출 및 DB 적재 파이프라인
├── docs/                    ai-server 전용 문서
├── best_model_Exp2_Low_LR.pth  학습 체크포인트 (Git LFS 또는 외부 storage 권장)
├── .env.example
├── pyproject.toml
└── requirements.txt
```

## 레이어 책임 분리

```mermaid
flowchart TD
  A["routers/* (HTTP)"] --> B["services/* (use case)"]
  B --> C["services/s3, audio_source (외부 I/O)"]
  B --> D["ml/* (model + preprocessing)"]
  A --> E["core/errors (응답 shape)"]
  F["config (env)"] --> A
  F --> B
  F --> D
```

| 레이어 | 책임 | 금지 사항 |
|--------|------|-----------|
| `routers/` | HTTP 어댑팅, pydantic 검증, service 호출 | torch / boto3 직접 호출 |
| `services/` | 유스케이스 조립, 도메인 규칙 | FastAPI Request/Response 의존 |
| `ml/` | 모델 정의, 전처리, 체크포인트 로딩 | HTTP / S3 / env 직접 접근 (settings 주입) |
| `core/` | errors, logger, middleware 등 공용 | 비즈니스 로직 |
| `config` | 환경변수 로드/검증 단일 진실 | 다른 모듈 import (순환 금지) |
| `schemas/` | 외부 노출 타입 only | 런타임 로직 |

## 모델 / 체크포인트 호환성

체크포인트 `best_model_Exp2_Low_LR.pth` 는 다음 구조를 가진다:

| 항목 | 값 |
|------|----|
| Backbone | torchvision `ResNet18` |
| `conv1` | `Conv2d(1, 64, k=7, s=2, p=3, bias=False)` — 1채널 입력 |
| `fc` | `Linear(512, 3)` — 3클래스 분류 head |
| Embedding | `avgpool` 직후의 `flatten` 결과, 512-D |

`app/ml/timbre_encoder.py` 와 `app/ml/loader.py` 가 이 가정에 맞춰 작성되어 있으며,
- backbone state_dict 가 `backbone.` 접두사 없이 그대로 저장된 형태도 자동 보정
- `state_dict` / `model_state_dict` 래퍼 두 경우 모두 허용

다른 backbone (ResNet50 등) 으로 재학습 시:
1. `EMBEDDING_DIM` env 갱신 (DB `VECTOR(N)` 도 동시 마이그레이션)
2. `TimbreEncoder` 의 backbone 교체
3. `frontend/docs/DB_SCHEMA.md`, `API_CONTRACTS.md` 의 `embedding` 길이 명시 갱신

## 외부 노출 응답 규칙

- 필드명은 `snake_case` 직렬화 (frontend / core-api 와 1:1 일치)
- 모든 에러 응답: `{ "error": { "code", "message", "request_id"? } }`
- 응답 헤더에 항상 `x-request-id` 포함 (요청 헤더로 들어온 값이 있으면 echo)

## Path / Import 컨벤션

- 모든 import 는 `from app.xxx import ...` 절대경로 (Python 패키지 root = `app/`)
- 순환 import 방지를 위해 `config` 는 다른 app 모듈을 import 하지 않는다
- 모델 객체 (`ModelBundle`) 는 lifespan 에서 `app.state.model_bundle` 에 보관

## 파일명 컨벤션

| 종류 | 규칙 | 예시 |
|------|------|------|
| 모듈 | snake_case | `timbre_encoder.py`, `audio_source.py` |
| 라우터 | snake_case + 도메인명 | `embed.py`, `classify.py` |
| 클래스 | PascalCase | `TimbreEncoder`, `ModelBundle`, `ApiError` |
| 함수/변수 | snake_case | `compute_embedding`, `fetch_audio_bytes` |

## Update Log

- 2026-05-25: 3클래스 음색 라벨 확정 관련 호환성 가이드 업데이트
- 2026-05-23: 초기 폴더 구조 가이드 작성 (Phase 1 skeleton)
