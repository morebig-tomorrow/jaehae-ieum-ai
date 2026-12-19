"""모든 /ai/* 엔드포인트가 공유하는 열거형, 입력 모델, 출력 조각, 공통 응답.

계약 문서: docs/api-contract.md

- 최초 신고와 신고인 추정값은 받은 그대로 두고 AI가 바꾸지 않는다.
- 모르는 값은 UNKNOWN 또는 null 로 둔다.
- AI가 말하는 관찰·의견은 요청으로 받은 evidence_id 에 연결한다.
- 이름·주소 같은 개인정보는 받지 않는다. 위치는 권역(region)까지만 받는다.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# 열거형
# ---------------------------------------------------------------------------


class DisasterType(StrEnum):
    HAIL = "HAIL"
    FLOODING = "FLOODING"
    COLD_DAMAGE = "COLD_DAMAGE"
    STRONG_WIND = "STRONG_WIND"
    HEAVY_RAIN = "HEAVY_RAIN"
    OTHER = "OTHER"


# 화면·LLM 입력용 한글 이름. Backend가 보내는 재해 유형 코드는 이 목록 밖일 수도 있다.
DISASTER_LABELS: dict[DisasterType, str] = {
    DisasterType.HAIL: "우박",
    DisasterType.FLOODING: "침수",
    DisasterType.COLD_DAMAGE: "냉해",
    DisasterType.STRONG_WIND: "강풍",
    DisasterType.HEAVY_RAIN: "집중호우",
    DisasterType.OTHER: "기타",
}


def disaster_label(code: str | None) -> str:
    """재해 유형 코드의 한글 이름. 모르는 코드는 받은 그대로, 없으면 '미상'."""
    if not code:
        return "미상"
    return DISASTER_LABELS.get(code, code)


class PhotoSubject(StrEnum):
    """사진마다 고르는 촬영 대상."""

    CLOSE_UP = "CLOSE_UP"
    WHOLE_TREE = "WHOLE_TREE"
    FIELD_OVERVIEW = "FIELD_OVERVIEW"
    DAMAGE_ZONE = "DAMAGE_ZONE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


PHOTO_SUBJECT_LABELS: dict[PhotoSubject, str] = {
    PhotoSubject.CLOSE_UP: "피해 부위 근접",
    PhotoSubject.WHOLE_TREE: "나무 전체",
    PhotoSubject.FIELD_OVERVIEW: "농지 전경",
    PhotoSubject.DAMAGE_ZONE: "피해 구역",
    PhotoSubject.OTHER: "기타",
    PhotoSubject.UNKNOWN: "미지정",
}


class EvidenceSource(StrEnum):
    FARMER = "FARMER"
    INSPECTOR = "INSPECTOR"


class ObservationType(StrEnum):
    INITIAL = "INITIAL"  # 최초 신고
    FOLLOW_UP = "FOLLOW_UP"  # 추가 피해 기록
    INSPECTION = "INSPECTION"  # 현장조사


class Quality(StrEnum):
    GOOD = "GOOD"
    POOR = "POOR"
    UNKNOWN = "UNKNOWN"


class Certainty(StrEnum):
    OBSERVED = "OBSERVED"  # 사진에서 직접 보임
    SUSPECTED = "SUSPECTED"  # 의심, 추가 확인 필요


class FindingSource(StrEnum):
    AI_PHOTO = "AI_PHOTO"  # AI가 사진에서 관찰
    FARMER_REPORT = "FARMER_REPORT"  # 신고인 신고에만 있음
    INSPECTOR = "INSPECTOR"  # 현장조사자가 확인


class OpinionBasis(StrEnum):
    FIELD_CONFIRMED = "FIELD_CONFIRMED"  # 현장 확인
    PHOTO_OBSERVED = "PHOTO_OBSERVED"  # 사진 관찰
    FARMER_REPORTED = "FARMER_REPORTED"  # 신고인 신고


class NextAction(StrEnum):
    """Backend가 다음에 할 일. 항상 값이 있다 (null 아님)."""

    REQUEST_MORE_EVIDENCE = "REQUEST_MORE_EVIDENCE"
    READY_TO_SUBMIT = "READY_TO_SUBMIT"
    RECORD_ONLY = "RECORD_ONLY"
    CREATE_SUPPLEMENT_DRAFT = "CREATE_SUPPLEMENT_DRAFT"
    READY_FOR_ALLOCATION = "READY_FOR_ALLOCATION"
    AWAIT_OFFICER_REVIEW = "AWAIT_OFFICER_REVIEW"
    SCHEDULE_MONITORING = "SCHEDULE_MONITORING"
    NONE = "NONE"
    MANUAL_INPUT = "MANUAL_INPUT"


class ErrorCode(StrEnum):
    INVALID_REQUEST = "INVALID_REQUEST"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_ERROR = "LLM_ERROR"
    LLM_REFUSAL = "LLM_REFUSAL"
    SCHEMA_VALIDATION_FAILED = "SCHEMA_VALIDATION_FAILED"
    IMAGE_LOAD_FAILED = "IMAGE_LOAD_FAILED"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AIMode(StrEnum):
    MOCK = "mock"
    LIVE = "live"


# ---------------------------------------------------------------------------
# 입력 모델 (Backend → AI)
# ---------------------------------------------------------------------------

MAX_DAMAGE_ITEMS = 10  # 피해신고서 피해내용 ①~⑩

DamageItemNo = Annotated[int, Field(ge=1, le=MAX_DAMAGE_ITEMS)]


class DamageQuantity(BaseModel):
    """피해신고서의 피해물량. 단위는 신고서에 적은 그대로 받고 AI가 바꾸거나 환산하지 않는다."""

    value: float | None = Field(None, description="수량. 모르면 null")
    unit: str | None = Field(None, description="신고서에 적은 단위 그대로, 예: ㎡, 주, 동")


class DamageItemInput(BaseModel):
    """피해신고서 피해내용 한 칸(①~⑩).

    피해 발생 위치(주소), 면허·허가·등록 번호, 확정 피해물량, 피해 구분, 피해 원인,
    간접지원 여부는 받지 않는다. 앞의 둘은 개인정보·식별 정보이고 나머지는 담당 공무원이나
    행정 절차가 정하는 값이다.
    """

    item_no: DamageItemNo = Field(description="신고서의 ①~⑩ 번호. Backend가 붙인다")
    facility_name: str | None = Field(None, description="피해시설명, 예: 노지감귤, 비가림 하우스")
    total_area_m2: float | None = Field(None, description="총면적(소유 + 임차), ㎡")
    reported_quantity: DamageQuantity | None = Field(
        None, description="신고 피해물량. 신고인 추정값이며 확정 후 바뀌지 않는다"
    )


class ItemEstimate(BaseModel):
    """추가 관찰 때 신고인이 다시 적은 항목별 피해물량."""

    item_no: DamageItemNo
    reported_quantity: DamageQuantity = Field(description="신고인 추정값")


class EvidenceInput(BaseModel):
    """사진 1장."""

    evidence_id: str
    image_url: str = Field(
        description="MVP는 JPEG/PNG data URL (data:image/jpeg;base64,...). 서명 URL(http(s))도 허용"
    )
    captured_at: datetime | None = Field(None, description="촬영 시각 (EXIF). 제출 시각과 별개")
    subject: PhotoSubject = Field(PhotoSubject.UNKNOWN, description="촬영 대상")
    source: EvidenceSource = EvidenceSource.FARMER
    note: str | None = None
    damage_item_no: DamageItemNo | None = Field(
        None, description="이 사진이 속한 피해 항목 번호. 모르면 null"
    )


class ObservationInput(BaseModel):
    """최초 신고 또는 추가 관찰 1회."""

    observation_id: str
    observation_type: ObservationType
    observed_at: datetime | None = Field(None, description="관찰 날짜")
    submitted_at: datetime | None = Field(None, description="제출 시각")
    description: str | None = Field(None, description="신고인이 쓴 피해 내용")
    symptoms: list[str] = Field(default_factory=list, description="신고인이 고른 증상")
    item_estimates: list[ItemEstimate] = Field(
        default_factory=list, description="항목별 신고인 추정 피해물량"
    )
    evidences: list[EvidenceInput] = Field(default_factory=list)


class ReportInput(BaseModel):
    """신고서. 필수 입력 검증은 Backend가 하므로 report_id 외에는 비어 있어도 된다."""

    report_id: str = Field(description="업무 번호, 예: JEJU-2026-0001")
    disaster_event_id: str | None = None
    disaster_type: str | None = Field(
        None,
        description="신고 때 고른 재해 사건의 유형 코드 (예: HAIL). Backend 값을 그대로 받는다",
    )
    disaster_name: str | None = Field(
        None, description="신고 때 고른 재해 사건 이름, 예: 2026-12-06 제주 우박"
    )
    disaster_occurred_at: date | None = Field(None, description="재해 발생일")
    reported_at: datetime | None = Field(None, description="최초 신고 시각")
    region: str | None = Field(None, description="권역·읍면동, 예: 남원읍")
    damage_items: list[DamageItemInput] = Field(
        default_factory=list,
        max_length=MAX_DAMAGE_ITEMS,
        description="피해신고서 피해내용 ①~⑩. 최대 10건",
    )

    @field_validator("damage_items")
    @classmethod
    def _unique_item_no(cls, items: list[DamageItemInput]) -> list[DamageItemInput]:
        numbers = [i.item_no for i in items]
        if len(numbers) != len(set(numbers)):
            raise ValueError("damage_items 의 item_no 가 중복되었습니다")
        return items


# ---------------------------------------------------------------------------
# 공통 출력 조각 (AI → Backend)
# ---------------------------------------------------------------------------


class Finding(BaseModel):
    """관찰 현상 1건과 근거."""

    phenomenon: str = Field(description="현상 이름, 예: 과피 상처")
    description: str
    certainty: Certainty
    source: FindingSource
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class ReviewItem(BaseModel):
    """담당자나 현장에서 확인할 사항."""

    item: str
    reason: str
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class Opinion(BaseModel):
    """문서에 들어갈 의견 문장 1개와 근거."""

    text: str
    basis: OpinionBasis
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


# ---------------------------------------------------------------------------
# 공통 응답
# ---------------------------------------------------------------------------


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str = Field(description="화면에 보여줘도 되는 한국어 문장")
    field: str | None = None


class AIResponse[T](BaseModel):
    """모든 /ai/* 응답의 공통 형식.

    AI 실패도 HTTP 200 으로 돌려주고 success=false, next_action=MANUAL_INPUT 으로 표시한다.
    """

    success: bool
    report_id: str | None
    result: T | None = None
    next_action: NextAction
    errors: list[ErrorDetail] = Field(default_factory=list)
    mode: AIMode
