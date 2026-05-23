# AI Server Docs

`ai-server/` (inference-api) 의 전용 설계 문서입니다.

서비스 전체 (API 계약, DB 스키마, 파이프라인, 환경변수) 설계는 [`../../frontend/docs/`](../../frontend/docs) 가 단일 진실의 원천이며, 이 폴더는 그 위에서 ai-server 구현 관점의 부가 문서를 둡니다.

## 문서 목록

- [`AI_SERVER_STRUCTURE.md`](./AI_SERVER_STRUCTURE.md) — 폴더 구조 / 레이어 책임 / 모델 호환성
- [`AI_SERVER_TODO.md`](./AI_SERVER_TODO.md) — Phase 별 To-Do 및 합의 항목

## 업데이트 원칙

- API 계약 / 환경변수 변경 시 `../../frontend/docs/` 를 먼저 수정한 뒤 ai-server 구현/문서를 갱신합니다.
- 모델 구조 / 전처리 파이프라인 변경 시 `AI_SERVER_STRUCTURE.md` 의 "모델 / 체크포인트 호환성" 섹션을 갱신합니다.
- 모든 문서 하단 "Update Log" 에 변경 이력을 남깁니다.
