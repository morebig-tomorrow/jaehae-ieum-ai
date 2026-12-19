# 미결 사항

아직 정하지 않은 항목이다. 이 항목에 닿는 코드를 짜기 전에 여기부터 확인한다. 정해지면 이 목록에서 지우고 [ARCHITECTURE.md](../../ARCHITECTURE.md), [TECH.md](../../TECH.md), [docs/api-contract.md](../../docs/api-contract.md) 중 해당 문서에 반영한다. 팀 공통 미결 사항은 Backend 저장소 `open-decisions.md` 를 본다.

2026-12-19 Backend A·B와 합의한 항목(필수 입력 검증, 문서 필드 매핑, 사진 전달, 촬영 대상·증상, snake_case, `next_action`·`priority_reasons`, HEIC)은 계약과 기술 문서에 옮기고 이 목록에서 지웠다.

## Backend와 정할 것

1. **`/ai/plan` 재호출 시점**: 최초 신고를 확정할 때 Backend B가 호출한다. 추가 관찰 등 자료가 갱신될 때 다시 부를지 Backend B와 정한다.
2. **체크리스트 `item_id` 체계**: 공통 `C-01`~`C-04`(피해물량 측정은 피해 항목마다 `C-03-01`, `C-03-02` …), 사례별 `S-01` 부터. 현장조사 입력 화면 값과 매핑한다.
3. **서비스 간 호출 인증**: 내부망만 허용할지, 공유 토큰을 쓸지.
4. **재관찰 일차 기준 (P1)**: Backend는 임시로 신고 확정일을 1일 차로 센다. `/ai/monitor` 를 만들 때 확정한다 (Backend 미결 사항 #2).

## 팀 내부

5. **OpenAI 공용 키**: 모델은 `gpt-6.2-sol` 로 정했다([TECH.md](../../TECH.md)). 팀 공용 API 키를 정한다. Backend `TECH.md` 의 "LLM 미정"도 갱신을 요청한다.
6. **배포 위치**: Backend와 같은 서버에 둘지. 주소는 Backend의 `JAEHAE_AI_BASE_URL`(기본 `http://localhost:8000`)로 넘긴다.
7. **Object Storage 도입 후 사진 전달**: Object Storage가 정해지면 data URL 대신 서명 URL로 바꿀지 다시 논의한다.
