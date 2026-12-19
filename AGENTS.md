# AGENTS.md: 재해이음 AI Service (jaehae-ieum-ai)

재해이음(AI 기반 농업재해 피해 추적 및 현장조사 업무 지원 플랫폼)의 **AI Service** 저장소다. 공통 Backend([jaehae-ieum](https://github.com/morebig-tomorrow/jaehae-ieum))가 사건 데이터를 보내면 AI 분석 결과를 구조화된 JSON으로 돌려준다. 팀 More Big Tomorrow의 해커톤 MVP다.

- 우선순위: 종단 간 시연 완성도 > 검증 가능성 > 추가 기능.
- 개발 기간: 잔여 1일, 9~10시간 목표.
- AI는 분석과 업무를 돕는다. 공식 접수, 재해 인정, 피해율 확정, 지원금 결정은 대신하지 않는다.
- 기준 문서: 「제주 농업재해 피해 추적 및 현장조사 AX 구현 보고서」(2026년 12월). 팀 공통 결정(데이터 모델, 상태, Backend API, 담당)은 Backend 저장소 문서를 따른다. 어긋나면 팀에 알리고 저장소 문서를 갱신한다.

## 문서 지도

작업과 관련된 문서를 먼저 읽는다.

| 문서 | 내용 |
|---|---|
| [README.md](README.md) | 서비스 개요, 엔드포인트, 실행 방법 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Backend와의 경계, Agent 구성, 처리 흐름, 저장소 구조 |
| [docs/api-contract.md](docs/api-contract.md) | `/ai/*` 요청·응답 필드, 공통 응답, 오류 규칙 (Backend와의 계약) |
| [TECH.md](TECH.md) | 기술 스택과 확정 여부, LLM 사용 방식, 환경 변수, 실행·테스트 명령, 기술 규약 |
| [.claude/rules/ownership.md](.claude/rules/ownership.md) | AI 담당 범위, Agent 구현 규칙, 완료 조건, 당일 시간 계획 |
| [.claude/rules/domain-rules.md](.claude/rules/domain-rules.md) | 데이터 보존, AI 판단의 경계 |
| [.claude/rules/mvp-scope.md](.claude/rules/mvp-scope.md) | AI 쪽 P0/P1/P2, 시연 시나리오, 필수 검증 |
| [.claude/rules/open-decisions.md](.claude/rules/open-decisions.md) | 아직 정하지 않은 항목, Backend와 합의할 항목 |
| [.claude/rules/branch-strategy.md](.claude/rules/branch-strategy.md) | GitHub Flow 브랜치 규칙 |
| [.claude/rules/commit-convention.md](.claude/rules/commit-convention.md) | 한국어 Conventional Commits 규칙 |
| [.claude/rules/docs-maintenance.md](.claude/rules/docs-maintenance.md) | 변경 시 어떤 문서를 확인하고 고칠지, 새 문서를 언제 만들지 |

## 반드시 지킬 것

- 작업 전 현재 브랜치, 코드 구조, AI 계약([docs/api-contract.md](docs/api-contract.md)), 담당 범위를 확인한다.
- AI Service는 FastAPI 애플리케이션 하나로 유지하고 상태를 저장하지 않는다. 별도 Agent 서버, 멀티에이전트 프레임워크, 과도한 추상화를 넣지 않는다.
- 사건 저장, 상태 전이, 필수 입력 검증, 재관찰 일정(P0), 조사팀 배치, 문서 템플릿 매핑과 버전 관리는 Backend 몫이다. 이 저장소에서 구현하지 않는다.
- AI 계약(요청·응답 필드, `next_action`, 오류 코드)을 바꿀 때는 먼저 팀에 알리고 합의한다. 바꾸면 `docs/api-contract.md` 와 `docs/examples/` 를 같은 PR에서 갱신한다.
- 모르는 값은 `UNKNOWN` 또는 `null` 로 둔다. 요청에 없는 `evidence_id` 나 확인되지 않은 수치를 만들지 않는다.
- AI가 실패하면 `success=false`, `next_action=MANUAL_INPUT` 으로 응답한다. Backend의 신고·저장 흐름을 막지 않는다.
- 미결 사항에 닿는 코드는 짐작으로 정하지 말고 팀에 확인한다.
- 문서 → 합의 → 작은 단위 구현 순서로 진행한다. 여러 Agent를 한 번에 만들지 않는다. 커밋·푸시는 사람이 요청했을 때만 한다.
- 변경이 생기면 기존 문서를 먼저 확인해 그 문서를 고친다. 맞는 문서가 없을 때만 새로 만들고 문서 지도에 등록한다. 문서 변경은 코드와 같은 커밋이나 PR에 넣는다.
- 명령, 테스트, 구현 상태는 실제 저장소 기준으로 보고한다. 실행하지 않은 테스트를 통과했다고 하지 않는다. Mock으로 확인했는지 실제 LLM으로 확인했는지 구분한다.

## 작업 완료 보고

변경 파일, 추가·수정된 엔드포인트와 계약 필드, 고치거나 새로 만든 문서, 실제로 실행한 테스트(Mock/실제 LLM 구분), 미완료 사항, Backend에 알려야 할 내용을 요약한다.
