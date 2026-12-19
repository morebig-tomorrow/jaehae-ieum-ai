"""Report Review (POST /ai/review) 요청·응답 모델. 계약: docs/api-contract.md"""

from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.common import (
    Finding,
    ObservationInput,
    Quality,
    ReportInput,
    ReviewItem,
)


class ReviewRequest(BaseModel):
    report: ReportInput
    observation: ObservationInput = Field(description="최초 신고 관찰 (첨부 사진 포함)")


class EvidenceQualityItem(BaseModel):
    evidence_id: str
    crop_identifiable: Quality = Field(description="작물 식별 가능 여부")
    focus: Quality
    brightness: Quality
    coverage: Quality = Field(description="피해 범위가 담겼는지")
    overall: Quality
    note: str | None = None


class ConsistencyStatus(StrEnum):
    CONSISTENT = "CONSISTENT"
    PARTIAL = "PARTIAL"
    INCONSISTENT = "INCONSISTENT"
    UNCLEAR = "UNCLEAR"  # 판단 불가, 추가 확인 필요


class Consistency(BaseModel):
    status: ConsistencyStatus
    explanation: str
    evidence_ids: list[str] = Field(default_factory=list)


class EvidenceType(StrEnum):
    CLOSE_UP = "CLOSE_UP"  # 피해 부위 근접
    WHOLE_TREE = "WHOLE_TREE"  # 나무 전체
    FIELD_OVERVIEW = "FIELD_OVERVIEW"  # 농지 전경
    MULTIPLE_ZONES = "MULTIPLE_ZONES"  # 여러 구역
    OTHER = "OTHER"


class SatisfiedEvidence(BaseModel):
    type: EvidenceType
    label: str
    evidence_ids: list[str] = Field(default_factory=list)
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class MissingEvidence(BaseModel):
    type: EvidenceType
    label: str
    reason: str
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class Guidance(BaseModel):
    target: str = Field(description="촬영 대상, 예: 나무 전체")
    instruction: str = Field(description="촬영 방법")
    damage_item_no: int | None = Field(None, description="해당 피해 항목 번호. 신고 전체면 null")


class ReviewAnalysis(BaseModel):
    """LLM(또는 Mock)이 채우는 부분."""

    observed_damage: list[Finding]
    evidence_quality: list[EvidenceQualityItem]
    consistency: Consistency
    satisfied_evidence: list[SatisfiedEvidence]
    missing_evidence: list[MissingEvidence]
    guidance: list[Guidance]
    farmer_message: str = Field(description="신고인 화면에 보여줄 안내 문장")
    review_items: list[ReviewItem]
    recheck_recommended: bool = Field(description="재관찰 권장 여부")


class ReviewResult(ReviewAnalysis):
    """/ai/review 의 result. 필수 입력 누락은 Backend가 검증하므로 담지 않는다."""
