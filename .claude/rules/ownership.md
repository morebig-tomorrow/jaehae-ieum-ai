# 담당 영역

이 저장소는 AI 엔지니어가 담당한다. 팀 전체 담당과 Backend A/B의 책임은 Backend 저장소 `.claude/rules/ownership.md` 가 기준이다. 구조와 계약은 [ARCHITECTURE.md](../../ARCHITECTURE.md), [docs/api-contract.md](../../docs/api-contract.md)에 있다.

## 팀 구성

| 담당 | 범위 | 이 저장소와의 접점 |
|---|---|---|
| Backend A | 피해 신고·추적, 신고인 화면, 날짜 진행 UI | `/ai/review`, `/ai/temporal` 호출. P0 재관찰 일정(규칙 기반) |
| Backend B | 행정·현장조사, 관리자·현장조사 화면, 배포 | `/ai/plan`, `/ai/document` 호출. 배치 규칙, 조사대장 템플릿·버전 |
| AI 엔지니어 (이 저장소) | 공통 AI 계약과 Mock, Agent 구현 | |
| 기획·디자인 | 화면 설계, 발표 시각화 | AI 결과 표시 화면 |

## AI 엔지니어 범위

**한다**
- Report Review, Temporal Evidence, Inspection/Planning, Document (P0), Monitoring (P1)
- AI 계약(요청·응답 스키마)과 `docs/examples/` Mock 예시
- LLM 호출, 프롬프트, 응답 검증, 사진 로드·리사이즈

**하지 않는다 (Backend 몫)**
- 사건·관찰·사진 저장, 상태 전이, 필수 입력 검증
- P0 재관찰 일정, 조사팀 배치
- 문서 템플릿 고정 필드 매핑, 문서 버전 관리
- UI, 배포

## 구현 규칙

- 결정적으로 할 수 있는 일은 코드로 한다: 피해물량 변화 계산, 공통 체크리스트, 복잡도→예상 시간 환산, 미확인 항목 정리. LLM은 판단이 필요한 부분만 맡는다.
- LLM이 채우는 모델(`<Agent>Analysis`)과 최종 응답 모델(`<Agent>Result`)을 나눈다.
- LLM 결과의 `evidence_ids` 는 요청에 있던 ID로 걸러낸다.
- 실패는 `AgentError(code, message)` 로 올리고 공통 실행기가 공통 응답으로 바꾼다. 사용자에게 보이는 메시지에 내부 예외 내용을 담지 않는다.
- **Review**: 피해 인정 확률 대신 갖춰진 증거와 부족한 증거를 준다. 필수 입력 누락은 검증하지 않는다.
- **Temporal**: 신고인 추정 피해물량이 하나라도 늘면 항상 보완을 권장한다. 비교가 불가능하면 `comparability` 를 `DIFFERENT` 또는 `UNKNOWN` 으로 두고 피해 증가율을 추정하지 않는다. 비교한 관찰 ID를 결과에 남긴다. 유의미한 변화가 없으면 `RECORD_ONLY` 다.
- **Plan**: 피해 규모와 조사 복잡도를 구분한다. 예상 시간은 LOW 30 / MEDIUM 60 / HIGH 90분 가정값(설정값)이며 Backend에서 관리자가 조정할 수 있다.
- **Document**: 의견 문장만 만들고 문장마다 근거 종류(`basis`)와 `evidence_ids` 를 붙인다. 신고 정보·피해물량·체크 결과 같은 고정 필드는 Backend가 템플릿에 매핑한다. 확인되지 않은 수치를 문장에 넣지 않는다.
- Agent 하나를 끝까지(스키마 → Mock → 테스트 → 실제 LLM) 마친 뒤 다음으로 넘어간다.

## 완료 조건

- 모든 P0 엔드포인트가 Mock 모드에서 `docs/examples/` 예시대로 응답한다.
- 응답의 `evidence_ids` 가 모두 요청에 있던 ID다.
- LLM 시간 초과·오류·거절·스키마 불일치 때 `success=false`, `MANUAL_INPUT` 으로 응답한다.
- 응답의 `mode` 로 Mock 결과와 실제 결과를 구분할 수 있다.
- 신고인 추정값, AI 관찰, 현장 실측값이 서로 다른 필드에 있다.
- 이름·주소 같은 개인정보를 입력으로 받지 않는다.
- 시연 사례(`JEJU-2026-0001`)로 review → temporal → document(보완 요청서) → plan → document(조사대장)가 실제 LLM으로 한 번 이상 통과한다.

## 당일 시간 계획 (9~10시간 목표)

Backend 저장소 계획의 AI 엔지니어 열을 기준으로 한다.

| 시간 | AI 엔지니어 | 백엔드·디자인 (참고) |
|---|---|---|
| 0~1h | 공통 스키마, Mock, LLM API 테스트. 계약·미결 사항 합의 | DB 및 API 계약, 화면 흐름 |
| 1~3h | 신고 검토 및 증거 보강 (`/ai/review`) | 신고 및 업로드 UI, 사건 저장 |
| 3~5h | 시점별 증거 비교, 보완 초안 (`/ai/temporal`, `/ai/document`) | 추가 관찰, 타임라인, 배치 도구 |
| 5~7h | 계획·체크리스트·보고서 생성 (`/ai/plan`, `/ai/document`) | 배치 승인 및 조사 화면 |
| 7~8h | 이벤트 연결, 오류·UNKNOWN 처리 | 전체 시연 연동 |
| 8~10h | 통합 테스트, 시연 리허설 | 배포, 버그 수정, 발표 |
