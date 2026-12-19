# jaehae-ieum-ai

재해이음(AI 기반 농업재해 피해 추적 및 현장조사 업무 지원 플랫폼)의 **AI Service** (FastAPI). 팀 More Big Tomorrow의 해커톤 MVP다.

공통 Backend([jaehae-ieum](https://github.com/morebig-tomorrow/jaehae-ieum))가 사건 데이터(신고서·관찰·사진)를 보내면 구조화된 분석 결과(JSON)를 돌려준다. 사건 저장, 상태 관리, 필수 입력 검증, 조사팀 배치는 Backend가 담당한다.

> AI는 증거 분석과 업무를 돕는다. 공식 접수, 재해 인정, 피해율 확정, 지원금 결정은 담당 기관의 권한이며 이 서비스는 그것을 대신하지 않는다.

## 엔드포인트

| 경로 | Agent | 입력 → 출력 | 우선순위 |
|---|---|---|---|
| `POST /ai/review` | Report Review | 신고서·사진 → 관찰 현상, 증거 품질, 부족한 증거, 촬영 가이드 | P0 |
| `POST /ai/temporal` | Temporal Evidence | 이전·현재 관찰 → 신규·지속 현상, 비교 가능성, 불확실성, 보완 권장 | P0 |
| `POST /ai/plan` | Inspection / Planning | 전체 타임라인 → 체크리스트, 복잡도, 예상 시간, 우선 사유 | P0 |
| `POST /ai/document` | Document | 보완 요청서·조사대장의 의견 초안, 미확인 항목, 근거 ID | P0 |
| `POST /ai/monitor` | Monitoring | 신고·관찰 → 사례 맞춤 재관찰 항목 | P1 |

필드 단위 계약은 [docs/api-contract.md](docs/api-contract.md), 구조는 [ARCHITECTURE.md](ARCHITECTURE.md), 기술 스택은 [TECH.md](TECH.md), 작업 규칙은 [AGENTS.md](AGENTS.md)를 본다.

## 구조 (계획)

```text
app/
├── api/        # FastAPI 라우터
├── schemas/    # 요청·응답 Pydantic 모델 (Backend와의 계약)
├── agents/     # review, temporal, plan, document + 공통 실행기
├── mocks/      # 병렬 개발용 Mock 분석
├── llm/        # LLM 클라이언트, 사진 처리, 호출 로그
└── prompts/    # Agent별 시스템 프롬프트와 버전
scripts/        # 보조 스크립트
tests/
docs/examples/  # 요청·응답 예시 JSON (Backend AI Client의 Mock으로 공유)
```

## 실행

```bash
uv sync
```

```bash
cp .env.example .env
```

```bash
uv run uvicorn app.main:app --reload
```

`app/main.py` 가 추가된 뒤에 실행할 수 있다. 기본값 `AI_MODE=mock` 에서는 LLM을 부르지 않는다.

## 협업 규칙

- 브랜치: GitHub Flow. `main` 에서 `feat/...`, `fix/...`, `docs/...` 브랜치를 만들고 Pull Request로 merge한다. [.claude/rules/branch-strategy.md](.claude/rules/branch-strategy.md)
- 커밋 메시지: 한국어 Conventional Commits. [.claude/rules/commit-convention.md](.claude/rules/commit-convention.md)
- AI 계약(요청·응답 필드)을 바꿀 때는 먼저 팀에 공유한다.
