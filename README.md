# jaehae-ieum-ai

제주 농업재해 피해 추적 및 현장조사 AX 시스템의 **AI Service** (FastAPI).

공통 Backend가 사건 데이터(신고서·관찰·사진)를 보내면, 구조화된 분석 결과(JSON)를 돌려줍니다.
사건 저장, 상태 관리, 조사팀 배치(Allocation Tool)는 Backend가 담당합니다.

> 재해 인정 여부와 지원금 지급은 AI가 결정하지 않습니다.

## 엔드포인트

| 경로 | Agent | 입력 → 출력 |
|---|---|---|
| `POST /ai/review` | Report Review | 신고서·사진 → 관찰 현상, 증거 품질, 보강 가이드 |
| `POST /ai/monitor` | Monitoring | 신고·분석 → 재관찰 항목·일정 |
| `POST /ai/temporal` | Temporal Evidence | 이전·현재 관찰 → 변화, 비교 가능성, 확인 항목 |
| `POST /ai/plan` | Inspection / Planning | 전체 타임라인 → 체크리스트, 난이도, 우선 사유 |
| `POST /ai/document` | Document | 보완 요청서 / 피해조사대장 초안 |

## 구조

```
app/
  api/       # FastAPI 라우터
  schemas/   # 요청·응답 Pydantic 스키마 (Backend와의 계약)
  agents/    # Agent별 로직
  mocks/     # 병렬 개발용 Mock 응답
  llm/       # LLM 클라이언트, 이미지 처리
scripts/     # 보조 스크립트
tests/
docs/examples/  # Backend 공유용 요청·응답 예시 JSON
```

## 실행

```bash
uv sync
cp .env.example .env
```
