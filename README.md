# Song-4-U inference-api

> "음색 기반 노래 추천 서비스" 의 추론 서버 (`inference-api` / `ai-server`).
> S3 에 업로드된 오디오를 입력받아 **512-D 음색 임베딩** 을 생성합니다.

`frontend` ↔ `core-api` ↔ **`inference-api`** 의 가장 안쪽 레이어이며, frontend 는 직접 호출하지 않습니다 (core-api 가 호출).

전체 서비스 설계 문서는 [`../frontend/docs/`](../frontend/docs) 를 참고하세요.

---

## 기술 스택

| 영역 | 사용 기술 |
|------|-----------|
| 런타임 | Python ≥ 3.11 |
| 웹 프레임워크 | [FastAPI](https://fastapi.tiangolo.com) + [Uvicorn](https://www.uvicorn.org) |
| 검증 | [pydantic v2](https://docs.pydantic.dev) + [pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/) |
| 모델 / 추론 | [PyTorch](https://pytorch.org) + [torchvision](https://pytorch.org/vision/) + [torchaudio](https://pytorch.org/audio/) |
| AWS | [boto3](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html) |
| HTTP 다운로드 | [httpx](https://www.python-httpx.org) |
| 로깅 | [structlog](https://www.structlog.org) |

---

## 폴더 구조 요약

```
ai-server/
├── app/
│   ├── main.py              FastAPI 빌더 + lifespan (모델 로드)
│   ├── config.py            pydantic-settings 환경변수 검증
│   ├── core/                errors, logger, middleware
│   ├── schemas/api.py       요청/응답 모델 (snake_case)
│   ├── routers/             /health, /ready, /embed, /classify
│   ├── services/            s3, audio_source, inference
│   └── ml/                  TimbreEncoder, preprocessing, loader
├── scripts/smoke_test.py    /embed 호출 스모크 테스트
├── docs/                    ai-server 전용 문서
├── best_model_Exp2_Low_LR.pth   학습 체크포인트
├── .env.example
├── pyproject.toml
└── requirements.txt
```

레이어 책임 분리, import 컨벤션 등은 [`docs/AI_SERVER_STRUCTURE.md`](./docs/AI_SERVER_STRUCTURE.md) 를 참고하세요.

---

## 시작하기

### 1. Python 환경

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1   # bash: source .venv/bin/activate
python -m pip install --upgrade pip
```

### 2. 의존성 설치

```powershell
pip install -r requirements.txt
```

> GPU 사용 시 `torch`/`torchaudio`/`torchvision` 은 [PyTorch 공식 설치 가이드](https://pytorch.org/get-started/locally/) 의 명령으로 교체 설치하세요.
> `webm`/`mp3`/`m4a` 등 비-wav 포맷을 디코딩하려면 시스템에 **FFmpeg** 가 설치되어 있어야 합니다.

### 3. 환경변수 설정

```powershell
copy .env.example .env
```

| 변수 | 설명 |
|------|------|
| `PORT` | inference-api 리슨 포트 (기본 `8000`) |
| `API_KEY` | core-api 와 공유하는 `x-api-key`. 비우면 인증 비활성화 |
| `AWS_REGION` / `S3_BUCKET` / `AWS_*` | S3 GetObject 자격증명 |
| `MODEL_PATH` | 학습 체크포인트 경로 (기본 `./best_model_Exp2_Low_LR.pth`) |
| `MODEL_DEVICE` | `auto` / `cpu` / `cuda` / `mps` |
| `EMBEDDING_DIM` / `NUM_CLASSES` | 모델 출력 차원 (기본 512 / 3) |
| `AUDIO_SAMPLE_RATE` 외 | 전처리 하이퍼파라미터. **학습 시 값과 일치 필수** |

전체 변수는 [`.env.example`](./.env.example) 참고.

### 4. 개발 서버 실행

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

또는:

```powershell
python -m app.main
```

[http://localhost:8000/health](http://localhost:8000/health) 에서 `{ "status": "ok" }`, [/ready](http://localhost:8000/ready) 에서 모델 로드 상태를 확인할 수 있습니다.

OpenAPI 문서는 [http://localhost:8000/docs](http://localhost:8000/docs) 에서 자동 노출됩니다.

### 5. 스모크 테스트

```powershell
$env:AI_SERVER_URL = "http://localhost:8000"
py scripts/smoke_test.py --bucket song4u-audio-dev --key uploads/2026/01/01/sample.wav
```

---

## API 요약

`inference-api` 가 제공하는 엔드포인트 (자세한 계약은 [`../frontend/docs/API_CONTRACTS.md`](../frontend/docs/API_CONTRACTS.md)).

| 메서드 | 경로 | 설명 |
|--------|------|------|
| `GET`  | `/health`   | liveness |
| `GET`  | `/ready`    | readiness (모델 로드 여부) |
| `POST` | `/embed`    | 오디오 → 512-D 음색 임베딩 |
| `POST` | `/classify` | (옵션) 학습 분류기 head 출력 |

`POST /embed` 요청은 다음 두 형태 중 하나입니다:

```json
{ "bucket": "song4u-audio-dev", "key": "uploads/2026/01/01/x.wav" }
```

```json
{ "presigned_get_url": "https://..." }
```

응답:

```json
{ "embedding": [0.0021, -0.113, 0.0042, "...", "총 512개"] }
```

표준 에러 응답 shape:

```json
{
  "error": {
    "code": "AUDIO_DOWNLOAD_FAILED",
    "message": "...",
    "request_id": "req_..."
  }
}
```

응답 헤더에 항상 `x-request-id` 가 포함됩니다 (요청 헤더의 값이 있으면 그대로 echo).

---

## 모델 정보

- 체크포인트: `best_model_Exp2_Low_LR.pth`
- 구조: `torchvision.models.resnet18` 변형
  - `conv1.in_channels = 1` (mel-spectrogram 단일 채널 입력)
  - `fc = Linear(512, 3)` (3-class timbre classifier)
- 임베딩: `avgpool` 직후 flatten 결과 (512-D), `/embed` 에서 반환
- 분류: 학습 시 사용한 3개 클래스. 라벨명은 `["Normal", "Husky", "Clear"]`로 확정되어 `app/ml/loader.py::_default_class_labels`에 반영되었습니다.

⚠ `app/ml/preprocessing.py` 의 sample rate / n_mels / hop_length 는 **학습 시 사용한 값과 반드시 일치** 시켜야 합니다. 환경변수로 노출되어 있습니다.

---

## 노래 DB 적재 파이프라인 (ETL) 구축 (예정)

현재 core-api가 구동 중인 DB에는 추천할 곡 데이터가 부재한 상태입니다. 향후 다음과 같은 단계를 수행하는 곡 적재 스크립트가 추가될 예정입니다:
1. 곡 후보 수집 (Spotify API 등)
2. 보컬 음원 분리 (Demucs / Spleeter 라이브러리)
3. 5초 구간 샘플링 및 클립 선택
4. `inference-api` 호출을 통해 각 클립의 `embedding_vector`(512-D) 및 `timbre_label`("Normal", "Husky", "Clear") 생성
5. 추가적인 메타데이터(장르, 음역대, 성별) 정보와 함께 데이터베이스 `songs` 테이블에 적재 (INSERT)


---

## 문서 인덱스

- [`docs/AI_SERVER_STRUCTURE.md`](./docs/AI_SERVER_STRUCTURE.md) — 폴더 구조 / 레이어 책임 / 모델 호환성
- [`docs/AI_SERVER_TODO.md`](./docs/AI_SERVER_TODO.md) — Phase 별 To-Do
- [`../frontend/docs/API_CONTRACTS.md`](../frontend/docs/API_CONTRACTS.md) — inference-api `/embed` 계약
- [`../frontend/docs/PIPELINE.md`](../frontend/docs/PIPELINE.md) — E2E 파이프라인
- [`../frontend/docs/ENVIRONMENT.md`](../frontend/docs/ENVIRONMENT.md) — 환경변수 운영 원칙
- [`../backend/docs/BACKEND_STRUCTURE.md`](../backend/docs/BACKEND_STRUCTURE.md) — 호출자(core-api) 구조
