# TECH

AI Service의 기술 스택, 개발 환경, 설정, 기술 규약을 정리한다. 시스템 구조는 [ARCHITECTURE.md](ARCHITECTURE.md), 요청·응답 필드는 [docs/api-contract.md](docs/api-contract.md)를 본다.

## 1. 기술 스택

| 영역 | 구성 | 상태 |
|---|---|---|
| 언어·런타임 | Python 3.12 | 확정 (이 저장소) |
| 패키지 관리 | uv (`pyproject.toml`, `uv.lock`) | 확정 (이 저장소) |
| 웹 프레임워크 | FastAPI, Uvicorn | 기본 제안 (Backend TECH.md와 같음) |
| 스키마·검증 | Pydantic v2, pydantic-settings | 기본 제안 (Backend TECH.md와 같음) |
| LLM | OpenAI (`openai` SDK 3.x, Responses API), 모델 `gpt-6.2-sol` | 확정 |
| HTTP 클라이언트 | httpx (사진 다운로드, OpenAI SDK와 같은 라이브러리) | 확정 (이 저장소) |
| 이미지 처리 | Pillow (회전 보정, 리사이즈) | 확정 (이 저장소) |
| 테스트·린트 | pytest, FastAPI TestClient, ruff | 확정 (이 저장소) |

"기본 제안"과 "미정" 항목을 정하면 이 표를 갱신하고 [open-decisions.md](.claude/rules/open-decisions.md)에서 지운다.

### 쓰지 않는 것

- DB와 상태 저장 (저장은 Backend 몫)
- 별도 Agent 서버, 멀티에이전트 프레임워크, 도구 호출 루프
- LangGraph (핵심 흐름이 연결된 뒤에만 선택 적용)
- RAG, 벡터 DB, 모델 학습

## 2. 개발 환경

uv가 필요하다. Python 3.12는 uv가 `.python-version` 을 보고 맞춘다.

```bash
uv sync                                  # 의존성 설치
cp .env.example .env                     # 로컬 설정
uv run uvicorn app.main:app --reload     # 서버 실행 (app/main.py 추가 후)
uv run pytest                            # 테스트
uv run python -m scripts.review_live_check [CLOSE_UP=a.jpg ...] [--retake]  # review 실제 호출·시간 측정 (과금)
uv run python -m scripts.fruit_count_live_check FRONT=a.jpg BACK=b.jpg GROUND=c.jpg  # 낙과·착과 카운트 실제 호출 (과금)
uv run python -m scripts.document_live_check         # 조사대장 실제 호출 확인 (과금)
uv run python -m scripts.plan_live_check             # 조사 계획 실제 호출 확인 (과금)
uv run python -m scripts.flow_live_check             # review → plan → 조사대장 연속 실제 호출 (과금)
uv run ruff check . && uv run ruff format .   # 린트·포맷
```

기본 포트는 8000이다. Backend는 `JAEHAE_AI_BASE_URL`(기본 `http://localhost:8000`)로 AI Service를 부른다. 배포 위치는 미결이다.

## 3. 설정과 비밀값

| 이름 | 기본값 | 설명 |
|---|---|---|
| `OPENAI_API_KEY` | (없음) | OpenAI API 키 |
| `OPENAI_MODEL` | (비움) | `gpt-6.2-sol` 을 쓴다. `.env.example` 에는 넣지 않고 각자 `.env` 에 적는다. 이미지 입력과 구조화 출력을 지원한다 |
| `OPENAI_REASONING_EFFORT` | (비움) | `low` / `medium` / `high`. `gpt-6.2-sol` 은 `medium` 으로 시작한다. 비우면 보내지 않는다 |
| `LLM_MAX_OUTPUT_TOKENS` | `16000` | |
| `LLM_TIMEOUT_SECONDS` | `60` | LLM 요청 1회 제한 |
| `LLM_MAX_RETRIES` | `2` | SDK 자동 재시도 횟수 |
| `AGENT_TIMEOUT_SECONDS` | `90` | Agent 1회 전체 제한. 넘으면 `LLM_TIMEOUT` |
| `PHOTO_ANALYSIS_CONCURRENCY` | `4` | review 1단계·fruit-count에서 동시에 분석하는 사진 수 |
| `IMAGE_MAX_EDGE_PX` | `2048` | 사진 긴 변 최대 픽셀 |
| `IMAGE_FETCH_TIMEOUT_SECONDS` | `10` | 사진 다운로드 제한 |
| `LLM_LOG_DIR` | (비움) | 지정하면 LLM 호출 기록을 이 폴더에 JSONL로 저장한다. 비우면 저장하지 않는다 |
| `COMPLEXITY_MINUTES_LOW/MEDIUM/HIGH` | `30/60/90` | 조사 복잡도별 예상 시간 (구현보고서 가정값) |

- 이름과 기본값은 [.env.example](.env.example)과 같게 유지한다.
- API 키는 환경 변수로만 넣는다. `.env` 는 커밋하지 않는다.
- 로컬은 `.env` 의 `OPENAI_API_KEY`, 서버는 배포 환경의 비밀값으로 `OPENAI_API_KEY` 를 넣는다.
- AI 응답의 `mode` 는 `live` 다. 모델 설정이나 호출에 문제가 생기면 공통 실패 응답을 반환한다.

## 4. 기술 규약

### LLM 호출

- Agent 1회 실행은 단계마다 LLM 호출 1회와 코드 검증으로 끝낸다. 사진 단위 단계(review 1단계, fruit-count)는 사진마다 1회씩 동시에 부른다.
- 구조화 출력: Responses API의 `client.responses.parse(text_format=<Pydantic 모델>)` 로 스키마가 검증된 객체(`output_parsed`)를 받는다. 응답 텍스트를 직접 파싱하지 않는다.
- 모델이 거절(refusal)했거나 출력 토큰 한도로 응답이 잘렸는지(`status`, `incomplete_details`) 확인한다.
- `reasoning.effort` 는 추론 모델일 때만 보낸다. 신고인이 버튼을 누르고 기다리는 응답이라 속도를 우선한다.
- 시간 초과, API 오류, 거절, 스키마 불일치는 모두 `success=false`, `next_action=MANUAL_INPUT` 으로 바꾼다. 오류 코드는 [docs/api-contract.md](docs/api-contract.md)에 있다.
- 프롬프트는 `app/prompts/<agent>.py` 의 상수로 두고 [domain-rules.md](.claude/rules/domain-rules.md)를 반영한다.
- LLM 입력에 이름·주소 같은 개인정보를 넣지 않는다. 계약에서도 받지 않는다.

### 사진 처리

- MVP에서 Backend는 사진을 `image_url` 에 JPEG/PNG data URL로 담아 보낸다. Object Storage가 정해지면 서명 URL로 바꿀 수 있으므로 http(s) URL도 내려받을 수 있게 둔다.
- EXIF 회전을 보정하고 긴 변 2048px JPEG로 줄여 base64 data URL(`input_image`)로 보낸다.
- 사진마다 앞에 `[evidence_id: ...] 촬영 대상, 촬영 시각` 텍스트를 붙여 모델이 근거를 ID로 인용하게 한다.
- Backend가 업로드를 JPEG/PNG로 제한하므로 HEIC는 처리하지 않는다.

### 로그와 프롬프트 버전

**호출 로그**

- LLM 호출마다 `llm_call` 로그를 한 줄 남긴다: Agent 이름, `report_id`, 프롬프트 버전과 해시, 모델, reasoning effort, LLM 호출 지연시간(ms), 입력·캐시·출력·추론 토큰 수, 예상 비용(USD), 결과(성공 또는 오류 코드), OpenAI 응답 ID.
- 공통 실행기는 Agent 1회 실행마다 `agent_run` 로그를 남긴다: Agent 이름, `report_id`, `mode`, 전체 실행 시간(사진 변환 포함), 결과.
- 예상 비용은 `app/llm/pricing.py` 의 모델별 100만 토큰당 단가로 계산한다. 단가는 OpenAI 가격표를 옮긴 값이고, 표에 없는 모델은 비용을 비운다. 실제 청구 금액은 OpenAI 사용량 화면이 기준이다.
- 로그에 API 키, 사진 데이터(data URL), 개인정보를 남기지 않는다.

**호출 기록 저장 (JSONL)**

- `LLM_LOG_DIR` 을 지정하면 호출마다 `<LLM_LOG_DIR>/<YYYY-MM-DD>.jsonl` 에 한 줄을 추가한다. 내용은 `llm_call` 로그 항목, 입력 텍스트(사진은 `evidence_id` 만), 응답 결과(`output_parsed`)다.
- 답변 확인과 프롬프트 버전 비교에 쓴다. 기본값은 저장하지 않음이다.
- 저장 폴더는 커밋하지 않는다. 기본 위치로 쓰는 `logs/` 는 `.gitignore` 에 있다.

**프롬프트 버전**

- 프롬프트 파일(`app/prompts/<agent>.py`)마다 `VERSION = "<agent>-v<n>"` 상수를 둔다. 프롬프트 문구를 바꾸면 n을 올린다.
- 이전 버전 원문은 git 이력으로 관리한다. 파일 안에 이전 버전을 남겨 두지 않는다.
- 로그에는 버전과 함께 프롬프트 문구의 SHA-256 앞 8자리를 남긴다. 문구를 바꾸고 버전을 올리지 않은 경우를 찾기 위해서다.
- 버전별 결과는 JSONL 기록을 `prompt_version` 으로 묶어 비교한다.
- 프롬프트 버전은 AI 응답 계약에 넣지 않는다.

### 코드

- 식별자(변수·함수·클래스·필드·enum 값)는 영어, 주석·docstring·사용자에게 보이는 문자열·문서는 한국어로 쓴다.
- API enum 값은 `UPPER_SNAKE` 영어다. 화면 표시용 한글은 별도 매핑으로 둔다.
- JSON 필드 이름은 snake_case다.
- Python 3.12 문법(`X | None`, `StrEnum`, `list[str]`)을 쓴다. ruff 줄 길이 100. 공개 함수에는 타입 힌트를 단다.
- 모듈 사이에는 Pydantic 모델로 주고받는다. dict를 그대로 넘기지 않는다.
- 엔드포인트와 LLM 호출은 `async` 로 쓴다.

| 위치 | 책임 | 하지 않는 것 |
|---|---|---|
| `app/schemas/` | 요청·응답 모델 (계약) | 로직 |
| `app/agents/<agent>.py` | `run(req, settings)`. 코드 계산·보정 + 분석 호출 | LLM SDK 직접 호출 |
| `app/agents/base.py` | 공통 실행기(제한 시간, 실패 → 공통 응답), `evidence_id` 필터 | |
| `app/llm/` | LLM 클라이언트, 사진 로드·리사이즈 | 도메인 판단 |
| `app/prompts/<agent>.py` | 시스템 프롬프트 상수 | |
| `app/api/routes.py` | 라우팅, 의존성 주입 | 분석 로직 |

### 테스트

- pytest와 FastAPI TestClient를 쓰며 단위 테스트의 분석 응답은 테스트 환경에서만 대체한다. 시연 사례 데이터(`app/demo_data.py`)를 재사용한다.
- 실제 LLM을 부르는 확인은 기본 테스트에 넣지 않는다(비용·시간). `scripts/` 에서 손으로 실행한다.

### API 계약 예시

- `docs/examples/` 의 요청·응답 JSON을 Backend와의 계약 확인에 사용한다. 계약을 바꾸면 같은 PR에서 예시도 다시 만든다.
