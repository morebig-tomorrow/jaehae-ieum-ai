# API 계약 (Backend ↔ AI Service)

> **v0.8 (2026-12-19, 구현 완료·Backend 확인 전)**: `/ai/review` 출력을 줄였다(응답 시간 단축). `guidance[].target` 을 자유 문장에서 `missing_evidence[].type` 과 같은 코드 값으로 바꿨다. 웹·Backend가 이미 두 값을 비교해 안내를 붙이고 있었는데 자유 문장이라 맞지 않던 문제도 함께 고친다. `evidence_quality[].overall` 은 코드가 계산하고, `note` 는 문제가 있는 사진에만 담긴다. 필드 구성은 그대로다.
>
> v0.7 (2026-12-19, 구현 완료·Backend 합의 전): 사진 한 장의 촬영 적합성만 확인하는 `POST /ai/photo-check` 를 추가한다. 지금은 Backend `checkPhoto` 가 `/ai/review` 전체(출력 약 1,300토큰, 약 17초)를 불러 품질 항목 하나만 쓰고 있어서, 출력을 줄인 전용 엔드포인트로 나눈다. 다른 엔드포인트는 바뀌지 않는다.
>
> v0.6 (2026-12-19): 추가 피해 기록을 없앴다. 행정 절차에 없는 단계라서다. `/ai/temporal`, 보완 요청서(`SUPPLEMENT_REQUEST`), `/ai/monitor`(P1, 재관찰 항목), `ObservationType.FOLLOW_UP`, `ObservationInput.item_estimates`, review의 `recheck_recommended`, plan의 `temporal_results`·`DAMAGE_EXPANSION`, `next_action` 의 `RECORD_ONLY`·`CREATE_SUPPLEMENT_DRAFT`·`SCHEDULE_MONITORING`·`NONE` 을 뺐다. **Backend에 알려야 한다.**
>
> v0.5 (2026-12-19, Backend 연동 전): 피해신고서 피해내용 ①~⑩을 `damage_items`(최대 10건)로 받고, 피해물량을 신고서처럼 값과 단위(`DamageQuantity`)로 받는다. 단일 작물·면적 필드는 없앴다.
>
> v0.4: `disaster_type` 을 문자열로 바꾸고 `disaster_name` 을 추가했다. 그 밖은 **v0.3, Backend A·B와 합의 (2026-12-19, PR #1 코멘트).** 바꾸면 이 문서와 `docs/examples/` 를 같은 PR에서 갱신하고 Backend에 알린다. 남은 미결 사항은 [open-decisions.md](../.claude/rules/open-decisions.md)에 있다.
>
> Backend 저장소 [ARCHITECTURE.md](https://github.com/morebig-tomorrow/jaehae-ieum/blob/main/ARCHITECTURE.md) §7(AI Service 계약)의 요약을 필드 단위로 풀어 쓴 문서다.

## 공통 규칙

- 모든 분석 엔드포인트는 `POST /ai/*`, JSON(UTF-8)이다. 필드 이름은 snake_case다.
- 시각은 ISO 8601 + 타임존(`2026-12-07T10:30:00+09:00`), 날짜는 `YYYY-MM-DD` 다.
- 면적은 ㎡ 단위 숫자이고 필드 이름이 `_m2` 로 끝난다.
- 피해물량은 `DamageQuantity` `{value, unit}` 이다. 단위는 피해신고서에 적은 그대로(예: `㎡`, `주`, `동`) 받고, AI는 단위를 바꾸거나 환산하지 않는다. 단위가 다른 값끼리 비교하지 않는다.
- 피해 항목은 피해신고서 피해내용 번호 ①~⑩(`item_no` 1~10)로 구분한다. 응답의 `damage_item_no` 는 요청에 있던 번호이거나 `null`(신고 전체 또는 항목 미지정)이다.
- `report_id`, `observation_id`, `evidence_id` 는 Backend가 부여한다.
- AI Service는 상태를 저장하지 않는다. 분석에 필요한 데이터는 매 요청에 모두 담는다.
- 이름·주소 같은 개인정보는 받지 않는다. 위치는 권역(읍면동)까지만 받는다.
- 필수 입력 검증은 Backend가 한다. AI Service는 비어 있는 값을 UNKNOWN으로 다룬다.
- 신고인은 피해자 본인이 아닐 수 있다(가족, 이장·통장, 이웃: 「자연재난 피해신고서」의 '피해자와의 관계'). AI 출력 문장은 "신고인"으로 쓴다. 필드·값 이름의 `farmer`·`FARMER`(`farmer_message`, `FARMER_REPORT`, `FARMER_REPORTED`, `FARMER_ESTIMATE`, `EvidenceSource.FARMER`)는 호환을 위해 그대로 두며 신고인을 뜻한다.
- 같은 요청이라도 LLM 결과는 매번 조금 다를 수 있다. 결과 저장과 이력 관리는 Backend(AIAnalysis)가 한다.
- Backend의 호출 제한 시간은 `AGENT_TIMEOUT_SECONDS`(기본 90초)보다 길게 잡는다. Backend는 100초로 둔다.

## 공통 응답

```json
{
  "success": true,
  "report_id": "JEJU-2026-0001",
  "result": { },
  "next_action": "READY_TO_SUBMIT",
  "errors": [],
  "mode": "live"
}
```

| 필드 | 타입 | 설명 |
|---|---|---|
| `success` | bool | 분석 성공 여부 |
| `report_id` | string \| null | 요청의 `report.report_id` |
| `result` | object \| null | 엔드포인트별 결과. 실패하면 `null` |
| `next_action` | enum | Backend가 다음에 할 일. **항상 값이 있다 (null 아님)** |
| `errors` | `{code, message, field}[]` | 실패 사유 |
| `mode` | `live` | 모델 호출을 사용하는 서비스 응답 |

**HTTP 상태**

| 상태 | 경우 | 내용 |
|---|---|---|
| 200 | 분석 성공 | `success=true` |
| 200 | AI 실패 (시간 초과, LLM 오류·거절, 스키마 불일치, 사진 로드 실패) | `success=false`, `result=null`, `next_action=MANUAL_INPUT` |
| 422 | 요청 형식 오류 | 같은 형식. `errors[].code=INVALID_REQUEST`, `errors[].field` 에 위치 |

Backend는 `success=false` 를 받으면 AIAnalysis를 `FAILED` 로 기록하고 수동 입력이나 재시도로 넘어간다. **신고 접수·제출을 막지 않는다.**

### `next_action`

| 값 | 의미 | 나오는 곳 |
|---|---|---|
| `REQUEST_MORE_EVIDENCE` | 추가 촬영 권장. 보완 불가 사유를 적고 그대로 제출해도 된다. photo-check에서는 다시 찍기 권장 | review, photo-check |
| `READY_TO_SUBMIT` | 제출 가능. photo-check에서는 이 사진을 써도 됨 | review, photo-check |
| `READY_FOR_ALLOCATION` | 조사 계획 완료, 배치 가능 | plan |
| `AWAIT_OFFICER_REVIEW` | 담당자 검토 대기 | document |
| `MANUAL_INPUT` | AI 실패, 수동 입력 | 모든 엔드포인트 |

### `errors[].code`

`INVALID_REQUEST`, `LLM_TIMEOUT`, `LLM_ERROR`, `LLM_REFUSAL`, `SCHEMA_VALIDATION_FAILED`, `IMAGE_LOAD_FAILED`, `NOT_IMPLEMENTED`, `INTERNAL_ERROR`

`message` 는 화면에 보여줘도 되는 한국어 문장이다. 내부 예외 내용은 담지 않는다.

## 공통 입력 모델

### `ReportInput` (신고서)

| 필드 | 타입 | 설명 |
|---|---|---|
| `report_id` | string | 필수. 업무 번호 문자열 (예: `JEJU-2026-0001`) |
| `disaster_event_id` | string? | |
| `disaster_type` | string? | 신고 때 고른 재해 사건(`DisasterEvent.disasterType`)의 코드 그대로 (예: `HAIL`). AI는 값을 검사하거나 바꾸지 않는다. 아래 `DisasterType` 의 코드는 한글 이름으로 보여 주고, 목록 밖 코드는 받은 그대로 쓴다 |
| `disaster_name` | string? | 신고 때 고른 재해 사건 이름 (`DisasterEvent.name`, 예: `2026-12-06 제주 우박`) |
| `disaster_occurred_at` | date? | 재해 발생일 |
| `reported_at` | datetime? | 최초 신고 시각 |
| `region` | string? | 권역·읍면동 (예: `남원읍`) |
| `damage_items` | `DamageItemInput[]` | 피해신고서 피해내용 ①~⑩. **최대 10건**, `item_no` 중복 불가 (어기면 422) |

### `DamageItemInput` (피해내용 한 칸)

| 필드 | 타입 | 설명 |
|---|---|---|
| `item_no` | int | 1~10. 신고서의 ①~⑩. Backend가 붙인다 |
| `facility_name` | string? | 피해시설명 (예: `노지감귤`, `비가림 하우스`) |
| `total_area_m2` | number? | 총면적(소유 + 임차), ㎡ |
| `reported_quantity` | `DamageQuantity`? | 신고 피해물량. 신고인 추정값이며 확정 후 바뀌지 않는다 |

신고서의 다음 칸은 **받지 않는다**: 피해 발생 위치(주소), 면허·허가·등록 번호(식별 정보), 확정 피해물량·피해 구분·피해 원인(담당 공무원 기재), 간접지원 여부(행정 항목). Backend가 신고서·조사대장 템플릿에 직접 매핑한다.

### `DamageQuantity` (피해물량)

| 필드 | 타입 | 설명 |
|---|---|---|
| `value` | number? | 수량. 모르면 null |
| `unit` | string? | 신고서에 적은 단위 그대로 (예: `㎡`, `주`, `동`) |

피해 내용 서술은 신고서가 아니라 최초 Observation의 `description` 으로 받는다 (Backend 데이터 계약과 같음).

### `ObservationInput` (최초 신고 관찰 1회)

| 필드 | 타입 | 설명 |
|---|---|---|
| `observation_id` | string | |
| `observation_type` | `INITIAL` \| `INSPECTION` | 추가 피해 기록(`FOLLOW_UP`)은 받지 않는다 (보내면 422) |
| `observed_at` | datetime? | 관찰 날짜 |
| `submitted_at` | datetime? | 제출 시각 |
| `description` | string? | 신고인이 쓴 피해 내용 |
| `symptoms` | string[] | 신고인이 고른 증상 (예: `낙과`). 선택 |
| `evidences` | `EvidenceInput[]` | |

### `EvidenceInput` (사진 1장)

| 필드 | 타입 | 설명 |
|---|---|---|
| `evidence_id` | string | |
| `image_url` | string | MVP는 data URL(`data:image/jpeg;base64,...` 또는 `data:image/png;base64,...`). Backend가 업로드를 JPEG/PNG로 제한한다. Object Storage가 정해지면 서명 URL(http(s))로 바꿀 수 있다 |
| `captured_at` | datetime? | 촬영 시각 (EXIF). 제출 시각과 별개 |
| `subject` | `PhotoSubject` | 촬영 대상. 기본 `UNKNOWN` |
| `source` | `FARMER` \| `INSPECTOR` | |
| `note` | string? | |
| `damage_item_no` | int? | 사진이 속한 피해 항목 번호. 항목이 하나면 비워도 그 항목 사진으로 본다 |

### 열거형

| 이름 | 값 |
|---|---|
| `DisasterType` (한글 이름을 아는 코드, 입력 검사 안 함) | `HAIL`(우박), `FLOODING`(침수), `COLD_DAMAGE`(냉해), `STRONG_WIND`(강풍), `HEAVY_RAIN`(집중호우), `OTHER` |
| `PhotoSubject` | `CLOSE_UP`(피해 부위 근접), `WHOLE_TREE`(나무 전체), `FIELD_OVERVIEW`(농지 전경), `DAMAGE_ZONE`(피해 구역), `OTHER`, `UNKNOWN` |
| `Quality` | `GOOD`, `POOR`, `UNKNOWN` |

### 공통 출력 조각

- `Finding` (관찰 현상): `phenomenon`, `description`, `certainty`(`OBSERVED` \| `SUSPECTED`), `source`(`AI_PHOTO` \| `FARMER_REPORT` \| `INSPECTOR`), `evidence_ids[]`, `damage_item_no`
- `ReviewItem` (확인할 사항): `item`, `reason`, `evidence_ids[]`, `damage_item_no`
- `Opinion` (의견 문장): `text`, `basis`(`FIELD_CONFIRMED` 현장 확인 \| `PHOTO_OBSERVED` 사진 관찰 \| `FARMER_REPORTED` 신고인 신고), `evidence_ids[]`, `damage_item_no`

응답의 모든 `evidence_ids` 에는 **요청에 있던 ID만** 담긴다.

## 엔드포인트

### `POST /ai/review`: 신고서 AI 사전검토 (P0)

**요청**: `report`(`ReportInput`), `observation`(최초 관찰, 사진 포함)

**result**

| 필드 | 설명 |
|---|---|
| `observed_damage[]` | `Finding`. 사진에서 관찰되는 현상 |
| `evidence_quality[]` | `{evidence_id, crop_identifiable, focus, brightness, coverage, note, overall}`. 값은 `Quality`. 요청 사진마다 하나씩, 요청 순서대로. `overall` 은 코드가 계산한다: `crop_identifiable`·`focus`·`brightness` 중 `POOR` 가 있으면 `POOR`, 모두 `GOOD` 이면 `GOOD`, 그 밖은 `UNKNOWN`(`coverage` 는 촬영 대상마다 달라 넣지 않는다). `note` 는 사진에 문제가 있을 때만 한 문장, 없으면 `null` |
| `consistency` | `{status, explanation, evidence_ids}`. status: `CONSISTENT` / `PARTIAL` / `INCONSISTENT` / `UNCLEAR` |
| `satisfied_evidence[]` | `{type, label, evidence_ids, damage_item_no}`. 갖춰진 증거. 피해 항목마다 따로 본다 |
| `missing_evidence[]` | `{type, label, reason, damage_item_no}`. 부족한 증거. 피해 항목마다 따로 본다. type: `CLOSE_UP` / `WHOLE_TREE` / `FIELD_OVERVIEW` / `MULTIPLE_ZONES` / `OTHER` |
| `guidance[]` | `{target, instruction, damage_item_no}`. `missing_evidence` 마다 하나. `target` 은 그 `missing_evidence.type` 과 같은 값이라 `(target, damage_item_no)` 로 짝을 찾는다. `instruction` 은 촬영 방법 한 문장 |
| `farmer_message` | 신고인 화면에 보여줄 안내문 (2문장 이내) |
| `review_items[]` | `ReviewItem`. 현장에서 확인할 사항 (최대 3개, 중요한 것부터) |

**next_action**: 부족한 증거가 있으면 `REQUEST_MORE_EVIDENCE`, 없으면 `READY_TO_SUBMIT`

필수 입력 누락(`missing_fields`)은 Backend가 검증하므로 이 결과에 없다.

### `POST /ai/photo-check`: 사진 한 장 촬영 적합성 확인 (P0)

신고인이 촬영 가이드 화면에서 사진을 한 장 찍을 때마다 부른다. 신고서가 만들어지기 전이므로 `report` 를 받지 않는다. 피해 현상 분석, 신고와의 일치, 부족한 증거는 다루지 않는다(그건 `/ai/review` 몫). **이 사진이 고른 촬영 대상을 또렷하게 담았는지만 본다.**

**요청**

| 필드 | 타입 | 설명 |
|---|---|---|
| `check_id` | string? | Backend가 붙이는 확인 ID (로그 추적용). 응답의 `report_id` 로 돌려준다 |
| `disaster_type` | string? | 신고하려는 재해 사건의 유형 코드 (`ReportInput.disaster_type` 과 같음) |
| `disaster_name` | string? | 재해 사건 이름 |
| `facility_name` | string? | 피해시설명 (예: `노지감귤`). 모르면 생략 |
| `subject` | `CLOSE_UP` \| `WHOLE_TREE` \| `FIELD_OVERVIEW` \| `DAMAGE_ZONE` | 신고인이 고른 촬영 대상. `OTHER`·`UNKNOWN` 은 422 |
| `image_url` | string | `EvidenceInput.image_url` 과 같은 형식 (JPEG/PNG data URL) |

**result**

| 필드 | 설명 |
|---|---|
| `status` | `SUITABLE`(이 사진을 써도 됨) / `RETAKE`(다시 찍기 권장). **코드가 아래 값으로 정한다** |
| `subject_match` | `MATCH` / `MISMATCH` / `UNKNOWN`. 사진이 고른 촬영 대상을 담았는지 |
| `focus`, `brightness`, `coverage`, `crop_identifiable` | `Quality`. `/ai/review` 의 `evidence_quality` 와 같은 뜻 |
| `issues[]` | 다시 찍어야 하는 이유. `FOCUS` / `BRIGHTNESS` / `SUBJECT_MISMATCH` / `COVERAGE`. `SUITABLE` 이면 빈 목록. **코드가 정한다** |
| `message` | 신고인 화면에 보여줄 한 문장 (60자 안팎, '~요'체). `RETAKE` 면 어떻게 다시 찍을지 안내한다 |

- `issues` 규칙: `focus` 가 `GOOD` 이 아니면 `FOCUS`, `brightness` 가 `GOOD` 이 아니면 `BRIGHTNESS`, `subject_match` 가 `MATCH` 가 아니면 `SUBJECT_MISMATCH`, `coverage` 가 `POOR` 이면 `COVERAGE`. 이 순서대로 담는다.
- `status` 규칙: `issues` 가 비어 있으면 `SUITABLE`, 아니면 `RETAKE`. 지금 Backend `photoCheckResult` 의 판단과 같다.
- Backend는 `issues` 첫 번째 값에 맞춘 고정 문구를 써도 되고 `message` 를 그대로 써도 된다.
- 예시: `docs/examples/07_photo_check.*.json`
- AI 실패는 다른 엔드포인트처럼 `success=false`, `MANUAL_INPUT` 이다. Backend는 지금처럼 `UNAVAILABLE` 로 보여 준다.
- 결과를 저장하지 않으며 신고·분석 이력에 남기지 않는다(지금 Backend 동작과 같음).

**next_action**: `SUITABLE` 이면 `READY_TO_SUBMIT`, `RETAKE` 면 `REQUEST_MORE_EVIDENCE`

### `POST /ai/plan`: 현장조사 계획 (P0)

최초 신고를 확정할 때 Backend B가 호출한다.

**요청**: `report`, `observations[]`(최초 신고 관찰), `review_result`(선택), `waiting_days`(선택, Backend 계산), `admin_urgent`(관리자가 인정한 시급성), `admin_urgency_note`(선택)

**result**

| 필드 | 설명 |
|---|---|
| `history_summary` | 신고 내용과 사진 검토 결과 요약 |
| `checklist[]` | `{item_id, category, label, input_type, reason, evidence_ids, damage_item_no}` |
| `complexity` | `LOW` / `MEDIUM` / `HIGH` (확인 항목 수·방문 난이도 기준) |
| `complexity_reason` | |
| `estimated_minutes` | 복잡도별 가정값 30/60/90분 (설정값) |
| `priority_reasons[]` | `{type, description, evidence_ids}`. type: `WAITING_DAYS` / `NEEDS_CONFIRMATION` / `ADMIN_URGENT` |

- `checklist`: 공통 항목 `C-01`~`C-04`(농지·작물 일치, 재해 관련성, 실제 피해물량 측정, 현장 사진)는 고정이고, 사례별 항목은 `S-01` 부터다. 피해물량 측정은 피해 항목마다 `C-03-01`, `C-03-02` … 로 만든다(`damage_item_no` 표시). 피해 항목이 없으면 `C-03` 하나다.
- `input_type`: `MATCH`(일치/불일치/확인 불가), `PHENOMENON`(확인/미확인/해당 없음), `MEASUREMENT`(값 + 단위), `TEXT`, `PHOTO`
- `estimated_minutes` 는 Backend Allocation Tool의 입력이다. 관리자가 Backend에서 조정할 수 있다.
- `priority_reasons` 는 관리자가 긴급 승인을 판단할 때 보는 참고 자료다. 배치 규칙에 바로 들어가지 않는다.

**next_action**: `READY_FOR_ALLOCATION`

### `POST /ai/document`: 조사대장 의견 초안 (P0)

`document_type` 은 `INSPECTION_REGISTER` 하나다(생략하면 기본값). 보완 요청서(`SUPPLEMENT_REQUEST`)는 만들지 않는다(보내면 422). AI Service는 **의견 문장, 미확인 항목, 근거 ID만** 돌려준다. 신고 정보(신고 번호, 신고인, 주소, 피해시설명, 재해 유형·발생일, 총면적), 신고인 추정 피해물량, 현장 실측 피해물량, 체크리스트 결과, 조사자·조사일은 Backend가 템플릿에 직접 매핑한다.

**요청: `INSPECTION_REGISTER` (조사대장)**: `report`, `observations[]`, `inspection`

| `inspection` 필드 | 설명 |
|---|---|
| `inspection_id`, `inspected_at` | |
| `checklist_results[]` | `{item_id, label, value, measured_value, measured_unit, memo, evidence_ids, damage_item_no}`. value: `MATCH` / `MISMATCH` / `CONFIRMED` / `NOT_CONFIRMED` / `NOT_APPLICABLE` / `UNABLE_TO_CONFIRM` / `null`(미입력) |
| `item_results[]` | 항목별 `{damage_item_no, inspected_quantity, evidence_ids}`. `inspected_quantity` 는 현장 실측 피해물량(`DamageQuantity`)이며 확정 피해물량(공무원 기재)과 다른 값이다 |
| `damage_scope_note`, `relevance_note`, `notes` | 조사자 메모 |
| `needs_revision_of_previous` | 기존 조사 수정 필요 여부 |
| `evidence_ids[]` | 현장 사진 ID |

**result: 조사대장** (보고요령 별지 제4호 참고 축약형의 의견 부분)

| 필드 | 설명 |
|---|---|
| `document_type` | `INSPECTION_REGISTER` |
| `opinion[]` | `Opinion`. 현장 확인, 사진 관찰, 신고인 신고를 구분한다 |
| `unconfirmed_items[]` | `{item_id, label, reason, damage_item_no}`. 미입력·확인 불가 항목, 실측값이 없는 피해 항목 (`item_id` 는 체크리스트 밖 항목이면 null) |
| `evidence_ids[]` | 근거 사진 |
| `disclaimer` | |

문서 버전 관리와 담당자 수정·확정은 Backend가 한다.

**next_action**: `AWAIT_OFFICER_REVIEW`
