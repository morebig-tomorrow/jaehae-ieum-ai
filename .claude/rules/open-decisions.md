# 미결 사항

아직 정하지 않은 항목이다. 이 항목에 닿는 코드를 짜기 전에 여기부터 확인한다. 정해지면 이 목록에서 지우고 [ARCHITECTURE.md](../../ARCHITECTURE.md), [TECH.md](../../TECH.md), [docs/api-contract.md](../../docs/api-contract.md) 중 해당 문서에 반영한다. 팀 공통 미결 사항은 Backend 저장소 `open-decisions.md` 를 본다.

## Backend와 합의할 것

1. **필수 입력 검증 위치**: Backend `ownership.md` 는 "필수 입력 누락은 백엔드 코드로 검증"인데, Backend `ARCHITECTURE.md` §7의 `/ai/review` 결과에는 아직 `missing_fields` 가 있다. AI 계약에서는 뺐다. §7에서도 빼 달라고 요청한다.
2. **문서 필드 매핑 주체**: Backend 규칙 두 가지("AI 입력에서 이름 등 불필요한 개인정보를 뺀다", "조사대장은 신고 정보와 조사자 확인 수치를 템플릿에 직접 매핑하고 AI는 조사 의견 문장만 만든다")에 맞춰 `/ai/document` 는 의견, 미확인 항목, 근거 ID만 돌려준다. Backend §7의 "문서 필드"를 이렇게 이해해도 되는지 확인한다.
3. **사진 전달 방식**: Backend는 Evidence에 `storageKey` 만 저장한다. AI Service가 내려받을 수 있는 `image_url` 을 어떻게 줄지 정한다. 제안은 짧게 만료되는 서명 URL이고, 어려우면 data URL(base64)로 보낸다.
4. **촬영 대상·증상 필드**: Backend 데이터 계약에 Evidence의 촬영 대상과 Observation의 증상이 없다. AI 계약에서는 둘 다 선택 필드(`subject`, `symptoms`)다. 같은 대상·구역끼리 비교하려면 촬영 대상이 필요하므로 추가를 요청한다.
5. **JSON 필드 표기**: AI 계약은 snake_case다(구현보고서, Backend §7과 같음). Backend 공통 미결 사항 #7에서 camelCase로 정해지면, Backend AI Client DTO에 snake_case 매핑(`@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)`)을 붙이거나 AI 쪽에서 camelCase로 바꾼다.
6. **응답 세부 표기**: AI 응답의 `next_action` 은 항상 값이 있다(null 아님). 우선 사유는 배열 `priority_reasons` 다. Backend §7 예시의 `next_action: null` 과 `priority_reason`(단수)을 이것에 맞출지 확인한다.
7. **`/ai/plan` 호출 시점과 저장**: 신고 접수, 자료 갱신, 현장조사 준비 중 언제 부르는지, Backend가 최신 결과만 쓰는지.
8. **체크리스트 `item_id` 체계**: 공통 `C-01`~`C-04`, 사례별 `S-01` 부터. 현장조사 입력 화면 값과 매핑한다.
9. **서비스 간 호출 인증**: 내부망만 허용할지, 공유 토큰을 쓸지.

## 팀 내부

10. **OpenAI 모델과 공용 키**: 공급자는 OpenAI로 정했다. 사용할 모델 이름(이미지 입력·구조화 출력 지원)과 팀 공용 API 키를 정한다. Backend `TECH.md` 의 "LLM 미정"도 갱신을 요청한다.
11. **배포 위치와 포트**: Backend와 같은 서버에 둘지, Backend가 쓸 AI Service URL 환경 변수 이름.
12. **HEIC 사진 처리**: 아이폰 기본 형식이다. Backend에서 JPEG로 바꿀지 AI Service에서 처리할지.
13. **재관찰 일차 기준 (P1)**: Backend 미결 사항 #2와 같다. `/ai/monitor` 를 만들 때 따른다.
