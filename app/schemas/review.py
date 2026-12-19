"""Report Review (POST /ai/review) 요청·응답 모델. 계약: docs/api-contract.md

사진 분석(사진 단위)과 신고 단위 검토를 한 번의 호출로 돌려준다.
"""

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import (
    Finding,
    GuidedSubject,
    ObservationInput,
    PhotoAnalysis,
    PhotoSubject,
    ReportInput,
    ReviewItem,
)

DEFAULT_REQUIRED_SUBJECTS: list[PhotoSubject] = [
    PhotoSubject.CLOSE_UP,
    PhotoSubject.WHOLE_TREE,
    PhotoSubject.FIELD_OVERVIEW,
]


class ReviewRequest(BaseModel):
    report: ReportInput
    observation: ObservationInput = Field(description="최초 신고 관찰 (지금 붙은 사진 전부)")
    required_subjects: list[GuidedSubject] | None = Field(
        None,
        description="피해 항목마다 필요한 촬영 대상. 생략하면 CLOSE_UP, WHOLE_TREE, FIELD_OVERVIEW",
    )

    @model_validator(mode="after")
    def _image_needed_for_new_photos(self) -> "ReviewRequest":
        for i, e in enumerate(self.observation.evidences):
            if e.reusable_analysis() is None and not e.image_url:
                raise ValueError(
                    f"observation.evidences[{i}]: photo_analysis 가 없거나 촬영 대상이 바뀐 "
                    "사진은 image_url 이 필요합니다"
                )
        return self

    def subjects_required(self) -> list[PhotoSubject]:
        return list(dict.fromkeys(self.required_subjects or DEFAULT_REQUIRED_SUBJECTS))


class ConsistencyStatus(StrEnum):
    CONSISTENT = "CONSISTENT"
    PARTIAL = "PARTIAL"
    INCONSISTENT = "INCONSISTENT"
    UNCLEAR = "UNCLEAR"  # 판단 불가, 추가 확인 필요


class Consistency(BaseModel):
    status: ConsistencyStatus
    explanation: str = Field(description="한 문장")
    evidence_ids: list[str] = Field(default_factory=list)


class SatisfiedEvidence(BaseModel):
    type: GuidedSubject
    label: str
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class MissingEvidence(BaseModel):
    type: GuidedSubject
    label: str
    reason: str
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class Guidance(BaseModel):
    target: GuidedSubject = Field(description="찍을 사진 종류. missing_evidence.type 과 같은 값")
    instruction: str = Field(description="촬영 방법")
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class ReviewSummaryAnalysis(BaseModel):
    """신고 단위 검토에서 LLM이 채우는 부분. 사진 없이 글만 보고 쓴다."""

    consistency: Consistency
    farmer_message: str = Field(description="신고인 화면에 보여줄 안내 문장, 2문장 이내")
    review_items: list[ReviewItem] = Field(description="현장에서 확인할 사항, 최대 3개")


class ReviewResult(BaseModel):
    """/ai/review 의 result. 필수 입력 누락은 Backend가 검증하므로 담지 않는다."""

    photos: list[PhotoAnalysis] = Field(description="요청 사진마다 하나씩, 요청 순서대로")
    observed_damage: list[Finding]
    consistency: Consistency
    satisfied_evidence: list[SatisfiedEvidence]
    missing_evidence: list[MissingEvidence]
    guidance: list[Guidance]
    farmer_message: str
    review_items: list[ReviewItem]
