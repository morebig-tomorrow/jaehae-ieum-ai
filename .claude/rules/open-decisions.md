# 미결 사항

아직 정하지 않은 항목이다. 이 항목에 닿는 코드를 짜기 전에 여기부터 확인한다. 정해지면 이 목록에서 지우고 [ARCHITECTURE.md](../../ARCHITECTURE.md), [TECH.md](../../TECH.md), [docs/api-contract.md](../../docs/api-contract.md) 중 해당 문서에 반영한다. 팀 공통 미결 사항은 Backend 저장소 `open-decisions.md` 를 본다.

2026-12-19 Backend A·B와 합의한 항목(필수 입력 검증, 문서 필드 매핑, 사진 전달, 촬영 대상·증상, snake_case, `next_action`·`priority_reasons`, HEIC)은 계약과 기술 문서에 옮기고 이 목록에서 지웠다.

## Backend와 정할 것

1. **체크리스트 `item_id` 체계**: 공통 `C-01`~`C-04`(피해물량 측정은 피해 항목마다 `C-03-01`, `C-03-02` …), 사례별 `S-01` 부터. 현장조사 입력 화면 값과 매핑한다.
2. **서비스 간 호출 인증**: 내부망만 허용할지, 공유 토큰을 쓸지.
3. **사진 확인을 신고 초안 만들기로 합치기 (계약 v0.9, AI 쪽 구현 완료)**: 사진 등록 때 AI를 부르지 않고, `/ai/review` 가 사진별 적합/부적합과 분석을 함께 돌려준다. `/ai/photo-check` 는 없앤다. Backend A·웹과 정할 것:
   - (a) Backend가 사진별 분석 결과(`photos[]`)를 저장해 다음 review 호출에 `photo_analysis` 로 넘기는 방식. 다시 찍은 사진은 기존 사진을 대체한다.
   - (b) `required_subjects` 를 누가 보낼지. 재해 유형별 촬영 대상은 지금 웹 `disaster-forms.ts` 의 `photoDefaults` 에만 있다. Backend가 같은 값을 갖고 보낼지, AI가 재해 유형별 표를 따로 둘지.
   - (c) 다시 찍기 안내는 `photos[].message`(AI 문장)를 쓸지, `issues` 로 웹 고정 문구를 고를지.
   - (d) 새 `next_action` 값 `RETAKE_PHOTOS` 처리와 화면(사진별 다시 촬영 안내). Figma 갱신 포함.

## 팀 내부

4. **OpenAI 공용 키**: 모델은 `gpt-6.2-sol` 로 정했다([TECH.md](../../TECH.md)). 팀 공용 API 키를 정한다. Backend `TECH.md` 의 "LLM 미정"도 갱신을 요청한다.
5. **배포 위치**: Backend와 같은 서버에 둘지. 주소는 Backend의 `JAEHAE_AI_BASE_URL`(기본 `http://localhost:8000`)로 넘긴다.
6. **Object Storage 도입 후 사진 전달**: Object Storage가 정해지면 data URL 대신 서명 URL로 바꿀지 다시 논의한다.
