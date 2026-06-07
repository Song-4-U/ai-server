# AI Server 개발 To-Do List

> 구현 완료 시 해당 항목을 `- [x]`로 변경하고, 하단 Update Log 에 날짜와 요약을 추가합니다.

---

## Phase 1 – 프로젝트 초기 세팅

- [x] Python + FastAPI + pydantic-settings 프로젝트 초기화 (`requirements.txt`, `pyproject.toml`)
- [x] FastAPI 앱 빌더 + lifespan (`app/main.py`)
- [x] `.env.example` 작성 + backend `docs/ENVIRONMENT.md` (Song-4-U/backend) 와 일치
- [x] 환경변수 검증 (`app/config.py`) - fail fast
- [x] 공통 에러 클래스 + 응답 shape (`app/core/errors.py`)
- [x] structlog 기반 로깅 + request_id 헤더 propagation (`app/core/middleware.py`)
- [x] CORS 미들웨어 + (선택) x-api-key 인증 미들웨어
- [x] 공통 스키마 정의 (`app/schemas/api.py`) - core-api 와 snake_case 일치
- [x] 폴더 구조 가이드 (`docs/AI_SERVER_STRUCTURE.md`)

---

## Phase 2 – 모델 / 추론 구현

### 모델 로딩
- [x] ResNet18(1-ch) TimbreEncoder 정의 (`app/ml/timbre_encoder.py`)
- [x] 체크포인트 로더 + device auto-detect + warm-up (`app/ml/loader.py`)
- [x] 클래스 라벨 매핑 확정 (["Normal", "Husky", "Clear"] 로 loader.py 반영)
- [ ] 학습 코드와 동일한 표준화/정규화 (mean/std) 적용 여부 확인 후 반영

### 오디오 입력
- [x] S3 GetObject + presigned GET URL 양쪽 지원 (`app/services/audio_source.py`)
- [x] HTTP_DOWNLOAD_MAX_BYTES 상한
- [ ] webm/ogg 디코딩 위해 ffmpeg 의존성 명시 (Docker 빌드 시 apt-get install)
- [ ] (선택) Range-GET 으로 큰 파일 일부만 추론

### 전처리
- [x] log-mel spectrogram 파이프라인 (`app/ml/preprocessing.py`)
- [ ] 학습 시 사용한 정확한 hop_length / n_mels / fmin / fmax 합의
- [ ] 짧은 오디오 zero-pad / 긴 오디오 crop 정책 확정
- [ ] (선택) 침묵 구간 trim (torchaudio.functional.vad 등)

### 엔드포인트
- [x] `POST /embed` - 512D embedding 반환 (`app/routers/embed.py`)
- [x] `POST /classify` - 분류 결과 보조 엔드포인트 (`app/routers/classify.py`)
- [x] `GET /health`, `GET /ready`
- [ ] (옵션) 다중 파일 배치 추론

---

## Phase 3 – 관측성 / 운영

- [ ] 요청별 latency 메트릭 (download / preprocess / forward / total)
- [ ] OpenTelemetry 또는 Datadog APM 연동
- [ ] 모델 로드 실패 시 alert
- [ ] `/metrics` Prometheus exporter (옵션)
- [ ] 구조화 access log → CloudWatch / Datadog

---

## Phase 4 – 배포

- [ ] Dockerfile (멀티스테이지, ffmpeg 포함)
- [ ] CI 파이프라인 (lint + typecheck + pytest + 모델 smoke test)
- [ ] 모델 산출물 저장소 결정 (S3 / Hugging Face Hub / Git LFS)
- [ ] GPU 인스턴스 vs CPU 인스턴스 선택 + 비용/지연 SLA 검토
- [ ] AWS 배포 결정 (Fargate / SageMaker / Lambda + Inferentia 등)
- [ ] Secrets Manager / SSM 으로 비밀값 이관

---

## core-api 와 합의 필요한 항목

| 항목 | 내용 | 상태 |
|------|------|------|
| 인증 방식 | `x-api-key` (현재 적용) vs SigV4 vs JWT | 1차 적용, 합의 필요 |
| `EmbedRequest` 호출 방식 | `(bucket, key)` vs `presigned_get_url` 우선순위 | 양쪽 지원 중 |
| timeout 정책 | core-api 의 `INFERENCE_TIMEOUT_MS=20000` 와 ai-server 의 download/inference 분리 | 확인 필요 |
| 에러 코드 | `EMBEDDING_TIMEOUT`, `AUDIO_DECODE_FAILED`, `AUDIO_DOWNLOAD_FAILED` 등 | 1차 정의 |
| 클래스 라벨 | 분류기 출력 3개 라벨의 이름/의미 | 합의 완료 (Normal, Husky, Clear) |

---

## 참고 문서

- [AI_SERVER_STRUCTURE.md](./AI_SERVER_STRUCTURE.md) — 폴더 구조 / 레이어 책임
- [API_CONTRACTS.md](https://github.com/Song-4-U/backend/blob/master/docs/API_CONTRACTS.md) — API 계약 (inference-api `/embed`, backend SSOT)
- [PIPELINE.md](https://github.com/Song-4-U/backend/blob/master/docs/PIPELINE.md) — E2E 파이프라인 (backend SSOT)
- [ENVIRONMENT.md](https://github.com/Song-4-U/backend/blob/master/docs/ENVIRONMENT.md) — 환경변수 (backend SSOT)
- [BACKEND_STRUCTURE.md](https://github.com/Song-4-U/backend/blob/master/docs/BACKEND_STRUCTURE.md) — 상위 호출자(core-api) 구조

---

## Update Log

- 2026-06-06: 프로젝트 방향 전환(노래 추천 → 음색 트윈/듀엣 매칭). inference-api 의 책임(/embed, /classify)은 변경 없음. 곡 카탈로그 적재(ETL) 파이프라인 계획 폐기 — 매칭 풀(`voice_profiles`)은 사용자 동의 기반 등록으로 자연 적재되며 별도 배치 작업 불필요.
- 2026-05-25: 3개 음색 라벨("Normal", "Husky", "Clear") 확정 및 loader.py 반영 완료.
- 2026-05-23: Phase 1 skeleton 완료 (FastAPI + structlog + pydantic-settings, ResNet18 TimbreEncoder, S3/presigned-URL 양쪽 audio source, /embed /classify /health /ready, 문서 초안)
