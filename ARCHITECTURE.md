# ARCHITECTURE

AI Service의 위치, Backend와의 경계, Agent 구성, 처리 흐름을 정리한다. 요청·응답 필드는 [docs/api-contract.md](docs/api-contract.md), 기술 선택은 [TECH.md](TECH.md), 미결 사항은 [.claude/rules/open-decisions.md](.claude/rules/open-decisions.md)를 본다.

시스템 전체(모듈 구조, 데이터 계약, 상태 전이, Backend API 목록)는 Backend 저장소 [ARCHITECTURE.md](https://github.com/morebig-tomorrow/jaehae-ieum/blob/main/ARCHITECTURE.md)가 기준이다.

## 1. 전체 구성

```mermaid
flowchart LR
    subgraph Clients["Web clients"]
        Farmer["신고인 모바일 웹<br/>신고·사진 보강"]
        Admin["관리자 대시보드<br/>배치 승인"]
        Inspector["현장조사 모바일 웹<br/>체크리스트·측정값"]
    end
    subgraph Backend["Spring Boot 모듈형 모놀리스 (jaehae-ieum)"]
        A["피해 신고·추적<br/>Backend A"]
        B1["조사 계획·배치<br/>Backend B"]
        B2["현장조사·조사대장<br/>Backend B"]
        Client["AI Client<br/>공통 HTTP 클라이언트"]
    end
    subgraph AIS["AI Service (이 저장소)"]
        API["FastAPI<br/>/ai/*"]
    end
    LLM["멀티모달 LLM"]
    DB[("PostgreSQL<br/>업무 DB")]
    Storage[("Object Storage<br/>증거·현장 사진")]

    Farmer --> A
    Admin --> B1
    Inspector --> B2
    A -- "photo-check · review" --> Client
    B1 -- "plan" --> Client
    B2 -- "document" --> Client
    Client -- "HTTP" --> API
    API -- "vision" --> LLM
    Backend --> DB
    Backend --> Storage
```

- Backend의 모든 AI 호출은 `ai/` 모듈의 공통 AI Client를 거친다. AI Client는 AI Service를 HTTP로 호출한다.
- AI Service는 요청을 받아 분석 결과만 돌려준다. DB가 없고 Backend를 거꾸로 호출하지 않는다.

## 2. Backend와의 경계

| 관심사 | Backend | AI Service (이 저장소) |
|---|---|---|
| 데이터 | 사건·관찰·사진·AI 분석 결과(AIAnalysis) 저장 | 저장하지 않는다. 필요한 데이터는 매 요청에 모두 받는다 |
| 호출과 결과 | 이벤트가 생기면 AI Client로 호출하고 결과를 AIAnalysis로 저장. 실패하면 `FAILED` 기록 후 수동 입력 | 분석 결과 반환. 실패도 공통 응답(`MANUAL_INPUT`)으로 반환 |
| ID | `report_id`, `observation_id`, `evidence_id` 부여 | ID를 만들지 않는다 (체크리스트 `item_id` 만 예외) |
| 필수 입력 검증 | 백엔드 코드로 검증 | 하지 않는다. 비어 있는 값은 UNKNOWN으로 다룬다 |
| 원본 보존 | 최초 신고 확정 후 원본 보존. 신고인의 추가 피해 기록은 받지 않는다 | 원본 값을 바꾸는 출력을 내지 않는다 |
| 상태 전이 | `DRAFT → SUBMITTED → ASSIGNED → IN_PROGRESS → INSPECTED → CONFIRMED` | `next_action` 제안만 |

| 조사팀 배치 | Allocation Tool(결정적 규칙), 관리자 승인 | 건별 `estimated_minutes`, `priority_reasons` 제공 |
| 문서 | 템플릿 고정 필드 매핑(신고 정보, 면적, 체크 결과), 버전 관리, 담당자 수정 | 의견 문장, 미확인 항목, 근거 ID |
| 개인정보 | 보관. AI 입력에서 이름 등 불필요한 개인정보를 뺀다 | 이름·주소를 받지 않는다. 권역(읍면동)까지만 받는다 |
| 사진 | 저장하고, AI 호출 때 JPEG/PNG data URL로 담아 보낸다 (MVP) | 요청에 담긴 사진을 분석한다. 저장하지 않는다 |

## 3. Agent 구성

4개 Agent는 논리 역할이다. 공통 LLM 클라이언트와 공통 응답 형식을 쓰는 함수 4개로 구현한다. 결정적으로 할 수 있는 일은 코드가 하고, 판단이 필요한 일만 LLM이 맡는다.

| Agent | 엔드포인트 | 실행 시점 | 우선순위 | 코드가 하는 일 | LLM이 하는 일 |
|---|---|---|---|---|---|
| Photo Check | `/ai/photo-check` | 촬영 가이드 화면에서 사진 한 장 촬영 | P0 | `status`·`issues`·`next_action` 결정 | 촬영 대상 일치, 초점·밝기·범위, 안내 한 문장 |
| Report Review | `/ai/review` | 신고서 AI 검토, 재검토 | P0 | `next_action` 결정 | 사진 관찰 현상, 사진 품질, 신고와 사진 일치 여부, 부족한 증거, 촬영 가이드, 신고인 안내문 |
| Inspection/Planning | `/ai/plan` | 신고 확정, 현장조사 준비 | P0 | 공통 체크리스트, 복잡도→예상 시간 환산, 대기일·긴급 사유 | 신고 요약, 사례별 확인 항목, 조사 복잡도 |
| Document | `/ai/document` | 현장조사 완료 | P0 | 미확인 항목 정리, 근거 ID 필터 | 근거가 연결된 조사대장 의견 문장 |

- 추가 피해 기록, 시점별 증거 비교(Temporal), 보완 요청서, 재관찰(Monitoring)은 행정 절차에 없는 단계라서 두지 않는다 (2026-12-19 결정).
- Planning과 Document는 프롬프트 조립, 근거 ID 필터 같은 코드를 같이 쓴다.

## 4. 처리 흐름

Backend ARCHITECTURE.md의 주요 흐름에서 AI Service가 불리는 지점이다.

| 단계 | 화면 동작 | Backend API | AI Service |
|---|---|---|---|
| 1 | 신고인 신고 작성, 사진 촬영·업로드 | `POST /reports`, `POST /evidences` (촬영 가이드의 사진 확인은 `checkPhoto`) | `/ai/photo-check` (사진 한 장마다) |
| 2 | AI 검토 (필수 입력은 Backend가 검증) | `POST /reports/{id}/review` | `/ai/review` |
| 3 | 증거 보강 후 재검토, 최초 신고 확정 | `POST /reports/{id}/submit` | 재검토 때 `/ai/review` |
| 4 | 조사 계획, 배치안 생성·승인 | `GET /reports/{id}/inspection-plan`, `POST /allocations`, `POST /allocations/{id}/confirm` | `/ai/plan` (최초 신고 확정 때 호출, 결과가 배치 규칙의 입력) |
| 5 | 현장조사 체크·측정·사진 | `POST /reports/{id}/inspections` | |
| 6 | 조사대장 초안 생성, 담당자 검토 | `POST /reports/{id}/documents` | `/ai/document` (조사대장) |


## 5. Agent 내부 처리 순서

```text
요청 검증 (Pydantic, 형식 오류는 422)
  → 코드 계산 (공통 체크리스트 등)
  → 분석: LLM 1회 호출
  → evidence_id 필터 (요청에 없던 ID 제거)
  → 코드 보정 (예상 시간 환산, 미확인 항목 정리)
  → 공통 응답으로 감싸기 (mode 표시, 전체 제한 시간 적용, 실패 시 MANUAL_INPUT)
```

## 6. 저장소 구조 (계획)

```text
app/
├── main.py         # FastAPI 앱, 오류 핸들러, /health
├── config.py       # 환경 변수 설정
├── api/routes.py   # /ai/* 라우터
├── schemas/        # 요청·응답 모델 (Backend와의 계약)
├── agents/         # base.py(공통 실행기) + photo_check, review, plan, document
├── llm/            # LLM 클라이언트, 사진 로드·리사이즈, 호출 로그·단가
├── prompts/        # Agent별 시스템 프롬프트와 버전
└── demo_data.py    # 시연 사례 JEJU-2026-0001 (가상)
tests/
scripts/            # 예시 JSON 생성, LLM 연결 확인
docs/examples/      # 요청·응답 예시. 계약 확인에 사용한다
```
